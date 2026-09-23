"""Tool que grava resolve ou bypass de um warning, sem decidir qual."""

from __future__ import annotations

from simulation.engine import SimulationEngine
from tools.acknowledge_warning.prompt import DESCRIPTION
from tools.acknowledge_warning.schema import AcknowledgeWarningInput, AcknowledgeWarningOutput
from tools.base import BaseTool


class AcknowledgeWarningTool(BaseTool):
    name = "acknowledge_warning"
    description = DESCRIPTION
    args_schema = AcknowledgeWarningInput

    def run(
        self,
        process_id: str,
        sensor_id: str,
        action: str,
        note: str = "",
    ) -> AcknowledgeWarningOutput:
        result = SimulationEngine.get().acknowledge_warning(
            process_id,
            sensor_id,
            action,
            note,
        )
        return AcknowledgeWarningOutput(**result)
