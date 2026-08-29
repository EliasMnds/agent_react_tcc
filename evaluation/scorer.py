"""Compara expectations gold com planta + traces de tools."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from rag.it_flatten import chunk_by_step_id, flatten_it_json, format_citation
from tools.tool6_full_FP.fp_store import FpStore

ROOT = Path(__file__).resolve().parents[1]


def _parse_obs(raw: str | dict) -> dict[str, Any]:
    if isinstance(raw, dict):
        return raw
    try:
        data = json.loads(raw)
    except (json.JSONDecodeError, TypeError):
        return {"raw": str(raw)}
    return data if isinstance(data, dict) else {"raw": data}


def _notify_traces(traces: list[dict[str, Any]]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for item in traces:
        if item.get("tool") != "notify_user":
            continue
        args = item.get("args") or {}
        obs = _parse_obs(item.get("observation") or {})
        out.append({**args, "action": obs.get("action", "")})
    return out


def _tools_called(traces: list[dict[str, Any]]) -> list[str]:
    return [str(item.get("tool")) for item in traces if item.get("tool") and item.get("tool") != "__tick__"]


def _process_row(sim, process_id: str) -> dict[str, Any] | None:
    monitor = sim.get_monitor_output(process_id)
    for proc in monitor.processes:
        if proc.process_id == process_id:
            return proc.model_dump()
    return None


def _score_plant_attention(exp: dict, sim) -> tuple[bool, str]:
    pid = exp["process_id"]
    row = _process_row(sim, pid)
    if row is None:
        return False, f"{pid} ausente no monitor"
    actual = bool(row.get("needs_attention"))
    expected = bool(exp.get("needs_attention"))
    return actual == expected, f"needs_attention={actual} (esperado {expected})"


def _score_sensor(exp: dict, sim) -> tuple[bool, str]:
    pid = exp["process_id"]
    sid = exp["sensor_id"]
    want = exp.get("status")
    readings = sim.get_sensor_readings(pid)
    match = next((r for r in readings.readings if r.sensor_id == sid), None)
    if match is None:
        return False, f"{sid} ausente"
    ok = match.status == want
    return ok, f"{sid} status={match.status}"


def _score_step(exp: dict, sim) -> tuple[bool, str]:
    pid = exp["process_id"]
    row = _process_row(sim, pid)
    if row is None:
        return False, f"{pid} ausente"
    if exp.get("current_step_id") and row.get("current_step_id") != exp["current_step_id"]:
        return False, f"passo {row.get('current_step_id')}"
    if exp.get("status") and row.get("status") != exp["status"]:
        return False, f"status {row.get('status')}"
    return True, f"{pid} {row.get('status')} {row.get('current_step_id')}"


def _match_notify(item: dict, exp: dict) -> bool:
    if exp.get("process_id") and item.get("process_id") != exp["process_id"]:
        return False
    if exp.get("sensor_id") and item.get("sensor_id") != exp["sensor_id"]:
        return False
    if exp.get("level") and item.get("level") != exp["level"]:
        return False
    if exp.get("kind") and item.get("kind") != exp["kind"]:
        return False
    if exp.get("current_step_id") and item.get("current_step_id") != exp["current_step_id"]:
        return False
    return True


def _score_notify(exp: dict, traces: list[dict], *, action: str) -> tuple[bool, str]:
    items = _notify_traces(traces)
    matched = [i for i in items if _match_notify(i, exp) and i.get("action") == action]
    if matched:
        return True, f"notify {action} n={len(matched)}"
    return False, f"sem notify action={action}"


def _score_tool_called(exp: dict, traces: list[dict]) -> tuple[bool, str]:
    name = exp.get("name")
    ok = name in _tools_called(traces)
    return ok, f"tool {name} {'ok' if ok else 'ausente'}"


def _score_fp_filled(exp: dict) -> tuple[bool, str]:
    store = FpStore.get()
    payload = store.to_dict(exp["process_id"])
    section = exp.get("section")
    field = exp.get("field")
    row_id = int(exp.get("row_id") or 0)
    for entry in payload.get("fields") or []:
        if (
            entry.get("section") == section
            and entry.get("field") == field
            and int(entry.get("row_id") or 0) == row_id
            and entry.get("value")
        ):
            return True, f"FP {section}/{field} row={row_id}"
    return False, f"FP {section}/{field} row={row_id} ausente"


def _score_fp_rows(exp: dict) -> tuple[bool, str]:
    store = FpStore.get()
    payload = store.to_dict(exp["process_id"])
    rows = {int(e.get("row_id") or 0) for e in payload.get("fields") or [] if e.get("section") == "D"}
    rows.discard(0)
    want = int(exp.get("count") or 0)
    ok = len(rows) >= want
    return ok, f"seção D linhas={len(rows)} (min {want})"


def _score_rag(exp: dict) -> tuple[bool, str]:
    pid = exp["process_id"]
    step_id = exp.get("step_id") or ""
    path = ROOT / "data" / "processo_ouro" / pid / f"IT_{pid}.json"
    chunks = flatten_it_json(path)
    chunk = chunk_by_step_id(chunks, step_id)
    if chunk is None:
        return False, f"passo {step_id} ausente no flatten"
    keywords = list(exp.get("expected_keywords") or [])
    missing = [k for k in keywords if k not in chunk.text]
    citation = format_citation(file_name=chunk.file_name, step_id=chunk.step_id)
    want_cite = exp.get("citation") or ""
    if missing:
        return False, f"faltam {missing}"
    if want_cite and citation != want_cite:
        return False, f"citation {citation}"
    return True, citation


def score_scenario(
    *,
    scenario: dict[str, Any],
    sim,
    traces: list[dict[str, Any]],
    fixture_tools: list[str] | None = None,
) -> dict[str, Any]:
    results: list[dict[str, Any]] = []
    passed = 0
    for exp in scenario.get("expectations") or []:
        etype = exp.get("type")
        if etype == "plant_attention":
            ok, detail = _score_plant_attention(exp, sim)
        elif etype == "sensor_status":
            ok, detail = _score_sensor(exp, sim)
        elif etype == "step_id":
            ok, detail = _score_step(exp, sim)
        elif etype == "notify":
            ok, detail = _score_notify(exp, traces, action="notified")
        elif etype == "notify_suppressed":
            ok, detail = _score_notify(exp, traces, action="suppressed")
        elif etype == "tool_called":
            ok, detail = _score_tool_called(exp, traces)
        elif etype == "fp_filled":
            ok, detail = _score_fp_filled(exp)
        elif etype == "fp_rows":
            ok, detail = _score_fp_rows(exp)
        elif etype == "rag_flatten":
            ok, detail = _score_rag(exp)
        else:
            ok, detail = False, f"tipo desconhecido {etype}"
        results.append({"type": etype, "ok": ok, "detail": detail})
        if ok:
            passed += 1

    executed = _tools_called(traces)
    expected_seq = [t for t in (fixture_tools or []) if t != "__tick__"]
    seq_ok = executed == expected_seq if expected_seq else True

    n = len(results) or 1
    return {
        "id": scenario.get("id"),
        "passed": passed == len(results),
        "checks": results,
        "pass_rate": passed / n,
        "tool_sequence_match": seq_ok,
        "traces": traces,
    }
