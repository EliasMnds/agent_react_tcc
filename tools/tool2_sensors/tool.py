"""Implementação da Tool 2 — sensors."""

from __future__ import annotations

from core.turn_memory import TurnMemory
from simulation.engine import SimulationEngine
from tools.base import BaseTool
from tools.tool2_sensors.prompt import DESCRIPTION
from tools.tool2_sensors.schema import SensorsInput, SensorsOutput


class SensorsTool(BaseTool):
    name = "sensors"
    description = DESCRIPTION
    args_schema = SensorsInput

    def run(self, process_id: str) -> SensorsOutput:
        output = SimulationEngine.get().get_sensor_readings(process_id)
        memory = TurnMemory.get()
        for reading in output.readings:
            if reading.status == "normal":
                memory.clear_alert(process_id, reading.sensor_id)
        return output
