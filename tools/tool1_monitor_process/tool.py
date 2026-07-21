"""Implementação da Tool 1 — monitor_process."""

from __future__ import annotations

import json
from pathlib import Path

from tools.base import BaseTool
from tools.tool1_monitor_process.prompt import DESCRIPTION
from tools.tool1_monitor_process.scenario_engine import ScenarioEngine
from tools.tool1_monitor_process.schema import (
    ExpectedSensor,
    FpFieldSpec,
    MonitorProcessInput,
    MonitorProcessOutput,
    ProcessInfo,
)

_MOCK_DATA = Path(__file__).parent / "mock_data.json"


class MonitorProcessTool(BaseTool):
    name = "monitor_process"
    description = DESCRIPTION
    args_schema = MonitorProcessInput

    def run(self, process_id: str | None = None) -> MonitorProcessOutput:
        raw = json.loads(_MOCK_DATA.read_text(encoding="utf-8"))
        engine = ScenarioEngine.get()
        configured = raw.get("processes", [])

        for entry in configured:
            engine.ensure_process(entry["process_id"], entry.get("status", "active"))

        engine.tick_all()

        selected = configured
        if process_id:
            target = process_id.upper().replace("-", "")
            selected = [
                entry
                for entry in configured
                if entry["process_id"].upper().replace("-", "") == target
            ]

        processes: list[ProcessInfo] = []
        for entry in selected:
            pid = entry["process_id"]
            try:
                snapshot = engine.get_step_snapshot(pid)
            except (FileNotFoundError, KeyError, ValueError):
                continue

            processes.append(
                ProcessInfo(
                    process_id=snapshot.process_id,
                    name=snapshot.name,
                    status=snapshot.status,
                    current_stage=snapshot.current_stage,
                    started_at=snapshot.started_at,
                    elapsed_minutes=snapshot.elapsed_minutes,
                    current_step_id=snapshot.current_step_id,
                    current_step_name=snapshot.current_step_name,
                    sequence_id=snapshot.sequence_id,
                    sequence_name=snapshot.sequence_name,
                    elapsed_in_step_minutes=snapshot.elapsed_in_step_minutes,
                    duration_typical_minutes=snapshot.duration_typical_minutes,
                    duration_alert_threshold_minutes=snapshot.duration_alert_threshold_minutes,
                    step_overdue=snapshot.step_overdue,
                    trigger_type=snapshot.trigger_type,
                    expected_sensors=[
                        ExpectedSensor(**sensor) for sensor in snapshot.expected_sensors
                    ],
                    checks_summary=snapshot.checks_summary,
                    fp_fields_current_step=[
                        FpFieldSpec(**spec) for spec in snapshot.fp_fields
                    ],
                    step_advanced=snapshot.step_advanced,
                    previous_step_id=snapshot.previous_step_id,
                )
            )

        return MonitorProcessOutput(processes=processes)
