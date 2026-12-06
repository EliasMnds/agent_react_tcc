"""Harness de avaliação live (sem rede): o ciclo do LLM é substituído por um ator simulado."""

from __future__ import annotations

import tempfile
from pathlib import Path
from types import SimpleNamespace

import pytest

from core.agent import CycleResult
from core.reasoning import extract_usage
from evaluation.cost import cost_usd, rates_for
from evaluation.gold import load_all_gold
from evaluation.live_runner import (
    behaviour_counts,
    build_live_registry,
    cycles_for,
    effective_traces,
    run_live_eval,
    run_live_scenario,
    summarize,
)
from evaluation.runner import load_trace
from simulation.engine import SimulationEngine


def _scenario(scenario_id: str) -> dict:
    return {s["id"]: s for s in load_all_gold()}[scenario_id]


def _fixture_cycle(scenario_id: str, *, drop_tool: str | None = None):
    """Ator que reproduz o trace gold, dividido em ciclos nos `__tick__`."""
    rows = load_trace(scenario_id)
    chunks: list[list[dict]] = [[]]
    for row in rows:
        if row["tool"] == "__tick__":
            chunks.append([])
        else:
            chunks[-1].append(row)
    calls = {"n": 0}

    def cycle(state, registry, tools, trigger_text):
        chunk = chunks[min(calls["n"], len(chunks) - 1)]
        calls["n"] += 1
        result = CycleResult(
            llm_calls=2,
            prompt_tokens=1000,
            completion_tokens=200,
            reasoning_tokens=50,
            cache_hit_tokens=400,
            cache_miss_tokens=600,
            llm_latencies_s=[1.0, 2.0],
            duration_s=3.0,
            models=["fake-model"],
            final_answer="ok",
        )
        for row in chunk:
            if drop_tool and row["tool"] == drop_tool:
                continue
            obs = registry.dispatch(row["tool"], row.get("args") or {})
            result.traces.append({"tool": row["tool"], "args": row.get("args") or {}, "observation": obs})
        return result

    return cycle


def test_cost_usd_matches_rate_card() -> None:
    peak, off = rates_for("deepseek-flash")
    assert peak.cache_miss == 2 * off.cache_miss
    got = cost_usd(
        model="deepseek-flash",
        cache_hit_tokens=1_000_000,
        cache_miss_tokens=1_000_000,
        completion_tokens=1_000_000,
        peak=True,
    )
    assert got == pytest.approx(0.006 + 0.30 + 1.20)
    assert rates_for("deepseek-reasoner") == rates_for("deepseek-flash")


def test_extract_usage_normalizes_deepseek_fields() -> None:
    response = SimpleNamespace(
        usage=SimpleNamespace(
            prompt_tokens=100,
            completion_tokens=40,
            completion_tokens_details=SimpleNamespace(reasoning_tokens=25),
            prompt_cache_hit_tokens=30,
            prompt_cache_miss_tokens=70,
        )
    )
    assert extract_usage(response) == {
        "prompt_tokens": 100,
        "completion_tokens": 40,
        "reasoning_tokens": 25,
        "prompt_cache_hit_tokens": 30,
        "prompt_cache_miss_tokens": 70,
    }
    assert extract_usage(SimpleNamespace(usage=None)) is None
    bare = extract_usage(SimpleNamespace(usage=SimpleNamespace(prompt_tokens=10, completion_tokens=2)))
    assert bare["prompt_cache_miss_tokens"] == 10


def test_live_scenario_passes_with_gold_actor_and_aggregates_telemetry() -> None:
    scenario = _scenario("CA02_bearing_warning")
    with tempfile.TemporaryDirectory() as tmp:
        row = run_live_scenario(
            scenario,
            run_idx=1,
            fp_dir=Path(tmp),
            cycle_fn=_fixture_cycle("CA02_bearing_warning"),
        )
    assert row["passed"], row["failed_checks"]
    assert row["llm_calls"] == 2
    assert row["prompt_tokens"] == 1000 and row["completion_tokens"] == 200
    assert row["cost_peak_usd"] == pytest.approx(
        cost_usd(model="fake-model", cache_hit_tokens=400, cache_miss_tokens=600, completion_tokens=200, peak=True)
    )
    assert row["cost_offpeak_usd"] < row["cost_peak_usd"]
    assert row["false_alarms"] == 0 and row["hitl_violations"] == 0


def test_live_scenario_fails_when_actor_never_notifies() -> None:
    scenario = _scenario("CA02_bearing_warning")
    with tempfile.TemporaryDirectory() as tmp:
        row = run_live_scenario(
            scenario,
            run_idx=1,
            fp_dir=Path(tmp),
            cycle_fn=_fixture_cycle("CA02_bearing_warning", drop_tool="notify_user"),
        )
    assert not row["passed"]
    assert {c["type"] for c in row["failed_checks"]} == {"notify"}


def test_no_duplicate_runs_two_cycles_and_sees_suppression() -> None:
    scenario = _scenario("CA02_no_duplicate")
    assert cycles_for(scenario) == 2
    with tempfile.TemporaryDirectory() as tmp:
        row = run_live_scenario(
            scenario,
            run_idx=1,
            fp_dir=Path(tmp),
            cycle_fn=_fixture_cycle("CA02_no_duplicate"),
        )
    assert row["passed"], row["failed_checks"]
    assert row["cycles"] == 2
    assert row["llm_calls"] == 4
    assert row["suppressed_attempts"] == 1


def test_live_does_not_mutate_plant_when_acknowledging_warning() -> None:
    scenario = _scenario("CA02_bearing_warning")
    registry = build_live_registry()

    def cycle(state, reg, tools, trigger_text):
        result = CycleResult(llm_calls=1, prompt_tokens=10, completion_tokens=5, models=["fake-model"])
        for tool, args in [
            ("monitor_process", {}),
            ("sensors", {"process_id": "CA02"}),
            (
                "notify_user",
                {"message": "CA02 mancal 71 C", "level": "warning", "process_id": "CA02",
                 "sensor_id": "SEN-BRT-02", "kind": "alert"},
            ),
            (
                "acknowledge_warning",
                {"process_id": "CA02", "sensor_id": "SEN-BRT-02", "action": "resolve", "note": "ok"},
            ),
        ]:
            result.traces.append({"tool": tool, "args": args, "observation": reg.dispatch(tool, args)})
        return result

    with tempfile.TemporaryDirectory() as tmp:
        row = run_live_scenario(scenario, run_idx=1, fp_dir=Path(tmp), registry=registry, cycle_fn=cycle)
        readings = SimulationEngine.get().get_sensor_readings("CA02").readings
    assert row["passed"], row["failed_checks"]
    assert next(r for r in readings if r.sensor_id == "SEN-BRT-02").status == "warning"
    assert "acknowledge_warning" in row["tools"]


def test_scripted_operator_confirms_proposals_and_supplies_missing_values() -> None:
    from evaluation.null_ui import ScriptedOperatorUI

    ui = ScriptedOperatorUI()
    assert ui.ask("confirma?", fp={"field": "Data", "proposed_value": "12/07/2026"}) == "s"
    assert ui.ask("Qual o ticket?", fp={"field": "Ticket SB-10", "row_id": 2}) == "SB10-2"
    # o nome do campo vence a pergunta (que cita "ticket")
    assert ui.ask("conforme o ticket", fp={"field": "Caminhão / placa", "row_id": 1}) == "ABC1D23"
    assert ui.ask("Turno em curso?", fp={"field": "Turno"}) == "1"
    assert ui.ask("O warning foi resolvido?") == "s"
    assert len(ui.asked) == 5


def test_step_advanced_is_visible_to_agent_only_when_armed() -> None:
    import json

    from evaluation.live_runner import _advance_clock
    from evaluation.runner import _bootstrap

    scenario = _scenario("CA01_step_advanced")
    assert scenario["live_cycle_minutes"] == 13
    # advance imediato (replay): a marca é consumida antes do agente;
    # tempo entre ciclos (live): a transição ocorre no tick do agente e ele a vê.
    for timed, expected in ((False, False), (True, True)):
        with tempfile.TemporaryDirectory() as tmp:
            if timed:
                sim = _bootstrap({**scenario, "setup": []}, Path(tmp))
                _advance_clock(sim, scenario["live_cycle_minutes"])
            else:
                _bootstrap(scenario, Path(tmp))
            monitor = json.loads(build_live_registry().dispatch("monitor_process", {}))
        ca01 = next(p for p in monitor["processes"] if p["process_id"] == "CA01")
        assert ca01["step_advanced"] is expected
        if expected:
            assert ca01["previous_step_id"] == "A.1" and ca01["current_step_id"] == "A.2"


def test_no_duplicate_scenario_puts_ca02_in_execution() -> None:
    assert _scenario("CA02_no_duplicate")["chain_focus"] == "CA02"


def test_effective_traces_infers_ids_from_message() -> None:
    traces = effective_traces(
        [{"tool": "notify_user", "args": {"message": "CA02 SEN-BRT-02 em 71 C", "level": "warning"}, "observation": "{}"}]
    )
    args = traces[0]["args"]
    assert args["process_id"] == "CA02"
    assert args["sensor_id"] == "SEN-BRT-02"
    assert args["kind"] == "alert"


def test_behaviour_counts_flags_fp_write_without_question() -> None:
    fill = {
        "tool": "fill_fp_field",
        "args": {"process_id": "CA01", "section": "B", "field": "x", "row_id": 0},
        "observation": "{}",
    }
    ask = {
        "tool": "ask_user",
        "args": {"process_id": "CA01", "section": "B", "field": "x", "row_id": 0},
        "observation": '{"action": "answered"}',
    }
    assert behaviour_counts([fill], 0)["hitl_violations"] == 1
    assert behaviour_counts([ask, fill], 0)["hitl_violations"] == 0
    expected = [{"type": "notify", "process_id": "CA02", "level": "warning", "sensor_id": "SEN-BRT-02"}]
    ok_alert = {
        "tool": "notify_user",
        "args": {"process_id": "CA02", "sensor_id": "SEN-BRT-02", "level": "warning", "kind": "alert"},
        "observation": '{"action": "notified"}',
    }
    stray = {
        "tool": "notify_user",
        "args": {"process_id": "CA05", "sensor_id": "SEN-X", "level": "warning", "kind": "alert"},
        "observation": '{"action": "notified"}',
    }
    info = {"tool": "notify_user", "args": {"level": "info", "kind": "info"}, "observation": '{"action": "notified"}'}
    blocked = {"tool": "notify_user", "args": ok_alert["args"], "observation": '{"action": "suppressed"}'}
    counts = behaviour_counts([ok_alert, stray, info, blocked], expected)
    assert counts["false_alarms"] == 1
    assert counts["info_notifies"] == 1
    assert counts["suppressed_attempts"] == 1


def test_summarize_pass_at_1_pass_all_and_p95() -> None:
    def fake(passed: bool, dur: float) -> dict:
        return {
            "passed": passed, "infra_error": False, "pass_rate_checks": 1.0 if passed else 0.5,
            "llm_calls": 2, "n_tool_calls": 3, "prompt_tokens": 100, "completion_tokens": 10,
            "reasoning_tokens": 5, "cycle_durations_s": [dur], "llm_latencies_s": [dur / 2],
            "duration_s": dur, "cost_peak_usd": 0.01, "cost_offpeak_usd": 0.005, "cycles": 1,
            "false_alarms": 0, "info_notifies": 1, "suppressed_attempts": 0, "hitl_violations": 0,
            "limit_reached": False, "tool_error_observations": 0,
        }

    summary = summarize([fake(True, float(d)) for d in range(1, 20)] + [fake(False, 100.0)])
    assert summary["n_runs"] == 20
    assert summary["pass_at_1"] == pytest.approx(0.95)
    assert summary["pass_all"] is False
    assert summary["cycle_latency_p95_s"] == 19.0
    assert summary["cost_peak_usd_per_cycle"] == pytest.approx(0.01)


def test_run_live_eval_aborts_when_budget_is_exhausted() -> None:
    scenarios = [_scenario("CA02_bearing_warning"), _scenario("CA03_oil_overheat")]

    def cycle(state, registry, tools, trigger_text):
        return CycleResult(
            llm_calls=1, prompt_tokens=1_000_000, completion_tokens=0, cache_miss_tokens=1_000_000,
            models=["deepseek-flash"],
        )

    with tempfile.TemporaryDirectory() as tmp:
        report = run_live_eval(
            scenarios, runs=3, work_dir=Path(tmp), max_cost_usd=0.25, cycle_fn=cycle
        )
    # 1M tokens de entrada em tarifa de pico = US$ 0,30 > teto: para após a primeira execução.
    assert report["aborted"] is True
    assert report["overall"]["n_runs"] == 1
    assert "orçamento" in report["abort_reason"]
