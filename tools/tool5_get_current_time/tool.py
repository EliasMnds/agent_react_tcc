"""Implementação da Tool 5 — get_current_time."""

from __future__ import annotations

from tools.base import BaseTool
from tools.tool1_monitor_process.scenario_engine import ScenarioEngine
from tools.tool5_get_current_time.prompt import DESCRIPTION
from tools.tool5_get_current_time.schema import GetCurrentTimeInput, GetCurrentTimeOutput

_WEEKDAYS_PT = (
    "segunda-feira",
    "terça-feira",
    "quarta-feira",
    "quinta-feira",
    "sexta-feira",
    "sábado",
    "domingo",
)


class GetCurrentTimeTool(BaseTool):
    name = "get_current_time"
    description = DESCRIPTION
    args_schema = GetCurrentTimeInput

    def run(self) -> GetCurrentTimeOutput:
        now = ScenarioEngine.get().now()
        return GetCurrentTimeOutput(
            iso_datetime=now.isoformat(timespec="seconds"),
            date=now.strftime("%Y-%m-%d"),
            time=now.strftime("%H:%M:%S"),
            weekday=_WEEKDAYS_PT[now.weekday()],
        )
