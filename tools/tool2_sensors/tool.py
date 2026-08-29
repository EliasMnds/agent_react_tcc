"""Implementação da Tool 2 — sensors."""

from __future__ import annotations

from simulation.engine import SimulationEngine
from tools.base import BaseTool
from tools.tool2_sensors.prompt import DESCRIPTION
from tools.tool2_sensors.schema import SensorsInput, SensorsOutput


class SensorsTool(BaseTool):
    name = "sensors"
    description = DESCRIPTION
    args_schema = SensorsInput

    def run(self, process_id: str) -> SensorsOutput:
        return SimulationEngine.get().get_sensor_readings(process_id)
