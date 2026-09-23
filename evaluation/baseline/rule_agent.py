"""Baseline if/else — sem LLM, sem TurnMemory, sem FP, sem RAG (E6-T3)."""

from __future__ import annotations

import json
from typing import Any


def _parse(raw: str) -> dict[str, Any]:
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        return {}
    return data if isinstance(data, dict) else {}


def run_rule_cycle(registry) -> list[dict[str, Any]]:
    """Um ciclo: monitor + sensors; notifica todo warning/critical (sempre 'notified')."""
    traces: list[dict[str, Any]] = []
    raw = registry.dispatch("monitor_process", {})
    traces.append({"tool": "monitor_process", "args": {}, "observation": raw})
    monitor = _parse(raw)
    for proc in monitor.get("processes") or []:
        if proc.get("status") in {"idle", "queued", "finished"}:
            continue
        pid = proc.get("process_id")
        if not pid:
            continue
        sraw = registry.dispatch("sensors", {"process_id": pid})
        traces.append({"tool": "sensors", "args": {"process_id": pid}, "observation": sraw})
        sensors = _parse(sraw)
        for reading in sensors.get("readings") or []:
            status = reading.get("status")
            if status not in {"warning", "critical"}:
                continue
            level = "critical" if status == "critical" else "warning"
            args = {
                "message": f"{pid} {reading.get('sensor_id')} {status}",
                "level": level,
                "process_id": pid,
                "sensor_id": reading.get("sensor_id") or "",
                "kind": "alert",
            }
            traces.append(
                {
                    "tool": "notify_user",
                    "args": args,
                    "observation": json.dumps({"action": "notified"}),
                    "synthetic": True,
                }
            )
    return traces
