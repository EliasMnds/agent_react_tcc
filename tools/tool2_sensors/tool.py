"""Implementação da Tool 2 — sensors."""

from __future__ import annotations

import json
from pathlib import Path

from tools.base import BaseTool
from tools.tool2_sensors.prompt import DESCRIPTION
from tools.tool2_sensors.schema import SensorReading, SensorsInput, SensorsOutput

_MOCK_DATA = Path(__file__).parent / "mock_data.json"


class SensorsTool(BaseTool):
    name = "sensors"
    description = DESCRIPTION
    args_schema = SensorsInput

    def run(self, process_id: str) -> SensorsOutput:
        raw = json.loads(_MOCK_DATA.read_text(encoding="utf-8"))
        key = process_id.upper()

        if key not in raw:
            return SensorsOutput(
                process_id=process_id,
                readings=[],
            )

        readings = [SensorReading(**r) for r in raw[key]]
        return SensorsOutput(process_id=process_id, readings=readings)
