"""Implementação da Tool 6 — Folha de Processo (FP)."""

from __future__ import annotations

from core.turn_memory import TurnMemory
from tools.base import BaseTool
from tools.tool1_monitor_process.scenario_engine import ScenarioEngine
from tools.tool6_full_FP.fp_store import FpStore
from tools.tool6_full_FP.prompt import (
    EXPORT_FP_DESCRIPTION,
    FILL_FP_FIELD_DESCRIPTION,
    GET_FP_STATUS_DESCRIPTION,
)
from tools.tool6_full_FP.schema import (
    ExportFpInput,
    ExportFpOutput,
    FillFpFieldInput,
    FillFpFieldOutput,
    FpFieldFilled,
    FpFieldPending,
    GetFpStatusInput,
    GetFpStatusOutput,
)


class GetFpStatusTool(BaseTool):
    name = "get_fp_status"
    description = GET_FP_STATUS_DESCRIPTION
    args_schema = GetFpStatusInput

    def run(self, process_id: str) -> GetFpStatusOutput:
        engine = ScenarioEngine.get()
        engine.ensure_process(process_id, "active")
        snapshot = engine.get_step_snapshot(process_id)
        status = FpStore.get().get_status(
            process_id,
            snapshot.current_step_id,
            snapshot.fp_fields,
        )
        return GetFpStatusOutput(
            process_id=status["process_id"],
            current_step_id=status["current_step_id"],
            filled_count=status["filled_count"],
            pending_count=status["pending_count"],
            filled_fields=[FpFieldFilled(**f) for f in status["filled_fields"]],
            pending_fields=[FpFieldPending(**f) for f in status["pending_fields"]],
            filled_current_step=[FpFieldPending(**f) for f in status["filled_current_step"]],
        )


class FillFpFieldTool(BaseTool):
    name = "fill_fp_field"
    description = FILL_FP_FIELD_DESCRIPTION
    args_schema = FillFpFieldInput

    def run(
        self,
        process_id: str,
        section: str,
        field: str,
        value: str,
        operator_confirmed: bool,
        row_id: int = 0,
    ) -> FillFpFieldOutput:
        engine = ScenarioEngine.get()
        engine.ensure_process(process_id, "active")
        snapshot = engine.get_step_snapshot(process_id)
        fill_type = ""
        for spec in snapshot.fp_fields:
            if spec.get("section") == section and spec.get("field") == field:
                fill_type = spec.get("fill_type", "")
                break

        result = FpStore.get().fill_field(
            process_id,
            section,
            field,
            value,
            operator_confirmed=operator_confirmed,
            row_id=row_id,
            step_id=snapshot.current_step_id,
            fill_type=fill_type,
        )
        TurnMemory.get().record_fp(process_id, section, field)
        return FillFpFieldOutput(**result)


class ExportFpTool(BaseTool):
    name = "export_fp"
    description = EXPORT_FP_DESCRIPTION
    args_schema = ExportFpInput

    def run(self, process_id: str) -> ExportFpOutput:
        store = FpStore.get()
        json_path, pdf_path = store.export(process_id)
        TurnMemory.get().clear_fp(process_id)
        state = store.to_dict(process_id)
        return ExportFpOutput(
            process_id=state["process_id"],
            json_path=str(json_path),
            pdf_path=str(pdf_path),
            field_count=len(state["fields"]),
        )
