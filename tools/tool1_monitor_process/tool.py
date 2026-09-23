"""Implementação da Tool 1 — monitor_process."""

from __future__ import annotations

import config
from core.ui import get_ui
from simulation.engine import SimulationEngine
from tools.base import BaseTool
from tools.tool1_monitor_process.prompt import DESCRIPTION
from tools.tool1_monitor_process.schema import MonitorProcessInput, MonitorProcessOutput


class MonitorProcessTool(BaseTool):
    name = "monitor_process"
    description = DESCRIPTION
    args_schema = MonitorProcessInput

    def run(self, process_id: str | None = None) -> MonitorProcessOutput:
        sim = SimulationEngine.get()
        for entry in sim.plant.processes:
            sim.ensure_process(entry.process_id, entry.status)
        sim.tick_all()
        output = sim.get_monitor_output(process_id, announce_handoff=True)
        if config.UI_MODE == "programador":
            ui = get_ui()
            for proc in output.processes:
                for event in proc.pending_events:
                    ui.debug(
                        f"[SIM] {proc.process_id} · {event.event_type}: {event.payload}"
                    )
        return output
