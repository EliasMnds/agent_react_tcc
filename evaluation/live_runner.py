"""Avaliação com o LLM real (DeepSeek): mesmos cenários gold, N execuções cada.

Diferença para o `replay`: aqui quem escolhe as ferramentas é o modelo. A planta, a FP,
a memória de turno e o avaliador (`score_scenario`) são os mesmos do replay e do baseline.

Decisões de projeto do harness:

* Mesma planta determinística (`EvalClock`) dos outros atores. O operador é simulado por
  `ScriptedOperatorUI`: confirma propostas ("s") e informa um valor plausível quando o campo
  da FP não tem proposta (ticket, placa, turno...). É sempre cooperativo e nunca erra.
* `live_cycle_minutes: N` (opcional no YAML) troca o `setup` por N minutos simulados de tempo
  que passam antes de cada ciclo. A transição de passo acontece então no `tick_all()` do
  primeiro `monitor_process`, como em produção, e a marca `step_advanced` chega ao agente.
  (Com o `advance` imediato do setup, a marca é consumida antes de o agente consultar a planta.)
* `acknowledge_warning` é oferecida ao modelo (as 10 ferramentas de produção), mas a
  versão de avaliação só registra a chamada e NÃO altera a planta. Sem isso, o avaliador
  de estado (`sensor_status`, `plant_attention`) mediria a decisão do operador simulado
  e não a conduta do agente.
* Notificações são comparadas pelos argumentos efetivos: quando o modelo omite
  `process_id`/`sensor_id`, usamos a mesma inferência que `notify_user` aplica à mensagem.
"""

from __future__ import annotations

import json
import math
import os
import statistics
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

import config
from core import agent as agent_mod
from core.agent_log import AgentLog
from core.state import AgentState
from core.turn_memory import TurnMemory, extract_process_id, extract_sensor_id, infer_kind
from evaluation.cost import PRICING_CHECKED_AT, PRICING_SOURCE, cost_usd
from evaluation.null_ui import ScriptedOperatorUI
from evaluation.runner import _bootstrap, build_eval_registry
from evaluation.scorer import _match_notify, score_scenario
from tools.acknowledge_warning.prompt import DESCRIPTION as _ACK_DESCRIPTION
from tools.acknowledge_warning.schema import AcknowledgeWarningInput, AcknowledgeWarningOutput
from tools.base import BaseTool
from tools.registry import ToolRegistry

ROOT = Path(__file__).resolve().parents[1]
PLACEHOLDER_KEY = "sua-chave-aqui"
OBSERVATION_MAX_CHARS = 1500


# ── chave de API ────────────────────────────────────────────────────────────────

def ensure_api_key() -> bool:
    """Garante `config.DEEPSEEK_API_KEY`. Nunca imprime a chave.

    Ordem: variável de ambiente; depois `.env` do projeto. O `.env` do autor usa o nome
    `$env:DEEPSEEK_API_KEY` (sintaxe do PowerShell colada por engano), então esse nome
    também é aceito.
    """
    key = os.getenv("DEEPSEEK_API_KEY") or ""
    if not key:
        try:
            from dotenv import dotenv_values

            values = dotenv_values(ROOT / ".env")
            key = values.get("DEEPSEEK_API_KEY") or values.get("$env:DEEPSEEK_API_KEY") or ""
        except Exception:
            key = ""
    key = key.strip().strip("\"'")
    if key and key != PLACEHOLDER_KEY:
        config.DEEPSEEK_API_KEY = key
        return True
    return False


# ── registry de avaliação ───────────────────────────────────────────────────────

class EvalAcknowledgeWarningTool(BaseTool):
    """Mesmo contrato de `acknowledge_warning`, mas só registra: não muda a planta."""

    name = "acknowledge_warning"
    description = _ACK_DESCRIPTION
    args_schema = AcknowledgeWarningInput

    def run(self, process_id: str, sensor_id: str, action: str, note: str = "") -> AcknowledgeWarningOutput:
        return AcknowledgeWarningOutput(
            process_id=process_id, sensor_id=sensor_id, action=action, note=note
        )


def build_live_registry() -> ToolRegistry:
    registry = build_eval_registry()
    registry.register(EvalAcknowledgeWarningTool())
    return registry


def _install_operator_ui() -> None:
    import core.ui as ui_mod

    ui_mod._ui = ScriptedOperatorUI()


def _advance_clock(sim, minutes: float) -> None:
    """Passagem de tempo entre ciclos: avança o relógio determinístico da avaliação."""
    if minutes:
        sim.eval_clock.advance(minutes)


# ── métricas auxiliares ─────────────────────────────────────────────────────────

def _parse(raw: Any) -> dict[str, Any]:
    if isinstance(raw, dict):
        return raw
    try:
        data = json.loads(raw)
    except (TypeError, json.JSONDecodeError):
        return {}
    return data if isinstance(data, dict) else {}


def effective_traces(traces: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Completa args de notify_user com a inferência que a própria tool aplica."""
    out: list[dict[str, Any]] = []
    for item in traces:
        if item.get("tool") != "notify_user":
            out.append(item)
            continue
        args = dict(item.get("args") or {})
        message = str(args.get("message") or "")
        pid = args.get("process_id") or extract_process_id(message)
        sid = args.get("sensor_id") or extract_sensor_id(message)
        kind = infer_kind(
            kind=str(args.get("kind") or ""),
            message=message,
            sensor_id=sid,
            previous_step_id=str(args.get("previous_step_id") or ""),
            current_step_id=str(args.get("current_step_id") or ""),
        )
        args.update({"process_id": pid, "sensor_id": sid, "kind": kind})
        out.append({**item, "args": args})
    return out


def behaviour_counts(
    traces: list[dict[str, Any]],
    notify_expectations: list[dict[str, Any]] | None = None,
) -> dict[str, int]:
    """Contadores de conduta.

    * `false_alarms`: notificações de alerta (kind=alert ou nível warning/critical) entregues
      ao operador que não correspondem a nenhuma expectativa `notify` do cenário.
    * `info_notifies`: notificações informativas entregues (exigidas pelo prompt após gravar a FP
      ou ao mudar de passo; não contam como alarme falso).
    * `suppressed_attempts`: tentativas do modelo barradas pela `TurnMemory`.
    """
    expectations = notify_expectations or []
    notified = suppressed = false_alarms = info_notifies = 0
    for item in traces:
        if item.get("tool") != "notify_user":
            continue
        action = _parse(item.get("observation")).get("action")
        if action == "suppressed":
            suppressed += 1
            continue
        if action != "notified":
            continue
        notified += 1
        args = item.get("args") or {}
        is_alert = args.get("kind") == "alert" or args.get("level") in {"warning", "critical"}
        if not is_alert:
            info_notifies += 1
        elif not any(_match_notify(args, exp) for exp in expectations):
            false_alarms += 1

    asked: set[tuple[str, str, int]] = set()
    hitl_violations = 0
    for item in traces:
        args = item.get("args") or {}
        if item.get("tool") == "ask_user":
            if _parse(item.get("observation")).get("action") == "answered":
                asked.add((str(args.get("section") or ""), str(args.get("field") or ""), int(args.get("row_id") or 0)))
        elif item.get("tool") == "fill_fp_field":
            key = (str(args.get("section") or ""), str(args.get("field") or ""), int(args.get("row_id") or 0))
            if key not in asked:
                hitl_violations += 1

    tool_errors = sum(
        1 for item in traces if "error" in _parse(item.get("observation")) and item.get("tool") != "__tick__"
    )
    return {
        "notified": notified,
        "false_alarms": false_alarms,
        "info_notifies": info_notifies,
        "suppressed_attempts": suppressed,
        "hitl_violations": hitl_violations,
        "tool_error_observations": tool_errors,
    }


def is_peak_utc(moment: datetime) -> bool:
    """Horário de pico da DeepSeek (ignora feriados chineses, que não são tratados aqui)."""
    if moment.weekday() >= 5:
        return False
    return 1 <= moment.hour < 4 or 6 <= moment.hour < 10


def _percentile(values: list[float], pct: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    rank = max(1, math.ceil(pct / 100 * len(ordered)))
    return ordered[rank - 1]


def _mean(values: list[float]) -> float | None:
    return statistics.fmean(values) if values else None


def _stdev(values: list[float]) -> float | None:
    return statistics.stdev(values) if len(values) > 1 else (0.0 if values else None)


def cycles_for(scenario: dict[str, Any]) -> int:
    if scenario.get("live_cycles"):
        return int(scenario["live_cycles"])
    return 2 if any(e.get("type") == "notify_suppressed" for e in scenario.get("expectations") or []) else 1


# ── uma execução ────────────────────────────────────────────────────────────────

def run_live_scenario(
    scenario: dict[str, Any],
    *,
    run_idx: int,
    fp_dir: Path,
    log_dir: Path | None = None,
    registry: ToolRegistry | None = None,
    cycle_fn: Callable[..., Any] | None = None,
) -> dict[str, Any]:
    """Executa UM cenário com o LLM real (ou `cycle_fn` simulado nos testes)."""
    registry = registry or build_live_registry()
    cycle_fn = cycle_fn or agent_mod.run_cycle
    if log_dir is not None:
        log_dir.mkdir(parents=True, exist_ok=True)
        AgentLog.reset(log_dir=log_dir, jsonl=True)
    else:
        AgentLog.reset(jsonl=False)

    cycle_minutes = float(scenario.get("live_cycle_minutes") or 0)
    # Com `live_cycle_minutes`, o tempo passa entre ciclos (como em produção) em vez de ser
    # aplicado no setup: a transição de passo ocorre no tick do próprio agente.
    sim = _bootstrap({**scenario, "setup": []} if cycle_minutes else scenario, fp_dir)
    _install_operator_ui()
    state = AgentState()
    tools = registry.to_openai_tools()
    n_cycles = cycles_for(scenario)

    traces: list[dict[str, Any]] = []
    finals: list[str] = []
    cycle_rows: list[dict[str, Any]] = []
    agg = {
        "llm_calls": 0, "prompt_tokens": 0, "completion_tokens": 0, "reasoning_tokens": 0,
        "cache_hit_tokens": 0, "cache_miss_tokens": 0, "errors": 0, "tool_errors": 0,
    }
    latencies: list[float] = []
    models: list[str] = []
    limit_reached = False
    t0 = time.perf_counter()
    started = datetime.now(timezone.utc)

    for _ in range(n_cycles):
        _advance_clock(sim, cycle_minutes)
        trigger = agent_mod.build_tick_trigger()
        result = cycle_fn(state, registry, tools, trigger)
        traces.extend(result.traces)
        finals.append(result.final_answer)
        latencies.extend(result.llm_latencies_s)
        for name in agg:
            agg[name] += getattr(result, name, 0)
        for model in result.models:
            if model not in models:
                models.append(model)
        limit_reached = limit_reached or result.limit_reached
        cycle_rows.append({
            "duration_s": result.duration_s,
            "llm_calls": result.llm_calls,
            "prompt_tokens": result.prompt_tokens,
            "completion_tokens": result.completion_tokens,
            "tools": [t["tool"] for t in result.traces],
        })

    duration_s = time.perf_counter() - t0
    scored_traces = effective_traces(traces)
    scored = score_scenario(scenario=scenario, sim=sim, traces=scored_traces, fixture_tools=None)
    notify_expectations = [
        e for e in scenario.get("expectations") or [] if e.get("type") in {"notify", "notify_suppressed"}
    ]
    behaviour = behaviour_counts(scored_traces, notify_expectations)

    model_name = models[0] if models else config.DEEPSEEK_MODEL
    peak_cost = cost_usd(
        model=model_name, cache_hit_tokens=agg["cache_hit_tokens"],
        cache_miss_tokens=agg["cache_miss_tokens"], completion_tokens=agg["completion_tokens"], peak=True,
    )
    offpeak_cost = cost_usd(
        model=model_name, cache_hit_tokens=agg["cache_hit_tokens"],
        cache_miss_tokens=agg["cache_miss_tokens"], completion_tokens=agg["completion_tokens"], peak=False,
    )
    infra_error = agg["llm_calls"] == 0 and agg["errors"] > 0

    return {
        "scenario_id": scenario["id"],
        "run": run_idx,
        "passed": bool(scored["passed"]) and not infra_error,
        "infra_error": infra_error,
        "pass_rate_checks": scored["pass_rate"],
        "checks": scored["checks"],
        "failed_checks": [c for c in scored["checks"] if not c["ok"]],
        "cycles": n_cycles,
        "tools": [t["tool"] for t in traces],
        "n_tool_calls": len(traces),
        "limit_reached": limit_reached,
        "duration_s": duration_s,
        "cycle_durations_s": [c["duration_s"] for c in cycle_rows],
        "llm_latencies_s": latencies,
        "models": models,
        "peak_hour": is_peak_utc(started),
        "cost_peak_usd": peak_cost,
        "cost_offpeak_usd": offpeak_cost,
        **agg,
        **behaviour,
        "final_answers": finals,
        "traces": [
            {
                "tool": t["tool"],
                "args": t.get("args"),
                "observation": str(t.get("observation"))[:OBSERVATION_MAX_CHARS],
            }
            for t in traces
        ],
        "log_dir": str(log_dir) if log_dir else None,
    }


# ── agregação ───────────────────────────────────────────────────────────────────

def summarize(runs: list[dict[str, Any]]) -> dict[str, Any]:
    """Estatísticas de um conjunto de execuções (de um cenário ou de todos)."""
    n = len(runs)
    if n == 0:
        return {"n_runs": 0}
    passed = [bool(r["passed"]) for r in runs]
    cycle_durations = [d for r in runs for d in r["cycle_durations_s"]]
    llm_latencies = [d for r in runs for d in r["llm_latencies_s"]]
    return {
        "n_runs": n,
        "pass_at_1": sum(passed) / n,
        "pass_all": all(passed),
        "failures": n - sum(passed),
        "infra_errors": sum(1 for r in runs if r.get("infra_error")),
        "check_pass_rate_mean": _mean([r["pass_rate_checks"] for r in runs]),
        "llm_calls_mean": _mean([r["llm_calls"] for r in runs]),
        "tool_calls_mean": _mean([r["n_tool_calls"] for r in runs]),
        "prompt_tokens_mean": _mean([r["prompt_tokens"] for r in runs]),
        "completion_tokens_mean": _mean([r["completion_tokens"] for r in runs]),
        "reasoning_tokens_mean": _mean([r["reasoning_tokens"] for r in runs]),
        "total_tokens_mean": _mean([r["prompt_tokens"] + r["completion_tokens"] for r in runs]),
        "cycle_latency_mean_s": _mean(cycle_durations),
        "cycle_latency_std_s": _stdev(cycle_durations),
        "cycle_latency_p95_s": _percentile(cycle_durations, 95),
        "llm_call_latency_mean_s": _mean(llm_latencies),
        "llm_call_latency_p95_s": _percentile(llm_latencies, 95),
        "run_duration_mean_s": _mean([r["duration_s"] for r in runs]),
        "cost_peak_usd_total": sum(r["cost_peak_usd"] for r in runs),
        "cost_offpeak_usd_total": sum(r["cost_offpeak_usd"] for r in runs),
        "cost_peak_usd_per_cycle": (
            sum(r["cost_peak_usd"] for r in runs) / max(1, sum(r["cycles"] for r in runs))
        ),
        "cost_offpeak_usd_per_cycle": (
            sum(r["cost_offpeak_usd"] for r in runs) / max(1, sum(r["cycles"] for r in runs))
        ),
        "false_alarms_total": sum(r["false_alarms"] for r in runs),
        "false_alarm_runs": sum(1 for r in runs if r["false_alarms"] > 0),
        "info_notifies_mean": _mean([r["info_notifies"] for r in runs]),
        "suppressed_attempts_mean": _mean([r["suppressed_attempts"] for r in runs]),
        "hitl_violations_total": sum(r["hitl_violations"] for r in runs),
        "limit_reached_runs": sum(1 for r in runs if r["limit_reached"]),
        "tool_error_observations_total": sum(r["tool_error_observations"] for r in runs),
    }


def build_report(
    runs: list[dict[str, Any]],
    *,
    scenarios: list[dict[str, Any]],
    runs_requested: int,
    aborted: bool = False,
    abort_reason: str = "",
) -> dict[str, Any]:
    by_scenario: dict[str, list[dict[str, Any]]] = {}
    for run in runs:
        by_scenario.setdefault(run["scenario_id"], []).append(run)
    models = sorted({m for r in runs for m in r["models"]})
    return {
        "actor": "live",
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "configured_model": config.DEEPSEEK_MODEL,
        "models_reported_by_api": models,
        "temperature": 0.1,
        "max_react_steps": config.MAX_REACT_STEPS,
        "runs_requested": runs_requested,
        "scenario_ids": [s["id"] for s in scenarios],
        "pricing": {"source": PRICING_SOURCE, "checked_at": PRICING_CHECKED_AT},
        "aborted": aborted,
        "abort_reason": abort_reason,
        "overall": summarize(runs),
        "per_scenario": {sid: summarize(rs) for sid, rs in by_scenario.items()},
        "runs": runs,
    }


def run_live_eval(
    scenarios: list[dict[str, Any]],
    *,
    runs: int,
    work_dir: Path,
    log_root: Path | None = None,
    max_cost_usd: float | None = None,
    on_run: Callable[[dict[str, Any], list[dict[str, Any]]], None] | None = None,
    cycle_fn: Callable[..., Any] | None = None,
    run_offset: int = 0,
) -> dict[str, Any]:
    """Roda `runs` execuções de cada cenário. A ordem é por rodada, para que um aborto por
    orçamento deixe todos os cenários com o mesmo número de execuções (±1)."""
    registry = build_live_registry()
    results: list[dict[str, Any]] = []
    spent = 0.0
    aborted = False
    reason = ""
    for run_idx in range(run_offset + 1, run_offset + runs + 1):
        for scenario in scenarios:
            if max_cost_usd is not None and spent >= max_cost_usd:
                aborted = True
                reason = f"orçamento de US$ {max_cost_usd:.2f} atingido (gasto de pico US$ {spent:.4f})"
                break
            sid = str(scenario["id"])
            row = run_live_scenario(
                scenario,
                run_idx=run_idx,
                fp_dir=work_dir / f"{sid}_r{run_idx}",
                log_dir=(log_root / f"{sid}_r{run_idx}") if log_root else None,
                registry=registry,
                cycle_fn=cycle_fn,
            )
            results.append(row)
            spent += row["cost_peak_usd"]
            if on_run:
                on_run(row, results)
        if aborted:
            break
    TurnMemory.reset()
    report = build_report(results, scenarios=scenarios, runs_requested=runs, aborted=aborted, abort_reason=reason)
    report["run_offset"] = run_offset
    return report
