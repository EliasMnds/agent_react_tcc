"""Implementação da Tool 6 — Folha de Processo (FP)."""

from __future__ import annotations

from typing import Any

from core.turn_memory import TurnMemory
from tools.base import BaseTool
from tools.tool1_monitor_process.scenario_engine import ScenarioEngine
from tools.tool6_full_FP.fp_assist import propose_value
from tools.tool6_full_FP.fp_rules import FpRuleContext, is_actionable, is_conditional, due_reason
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
    FpSectionDRow,
    GetFpStatusInput,
    GetFpStatusOutput,
)


def _sim():
    from simulation.engine import SimulationEngine

    return SimulationEngine._instance


def _ensure_fp_process(process_id: str) -> ScenarioEngine:
    """Garante o processo sem tirá-lo da fila da cadeia."""
    from simulation.engine import SimulationEngine

    engine = ScenarioEngine.get()
    SimulationEngine.get().ensure_configured(process_id)
    return engine


def _rule_context(process_id: str, snapshot) -> FpRuleContext:
    sim = _sim()
    has_deviation = False
    has_sensor_alert = False
    has_vehicle_event = False
    if sim is not None:
        readings = sim.get_sensor_readings(process_id)
        has_deviation = any(r.status in {"warning", "critical"} for r in readings.readings)
        for event in sim.get_pending_events(process_id):
            if event.event_type == "sensor_alert":
                has_sensor_alert = True
            if event.event_type == "vehicle_event":
                has_vehicle_event = True
    
    # NOVA VERIFICAÇÃO: Data desatualizada
    date_needs_update = FpStore.get().needs_date_update(process_id)
    
    return FpRuleContext(
        has_deviation=has_deviation,
        has_sensor_alert=has_sensor_alert,
        has_vehicle_event=has_vehicle_event,
        step_overdue=bool(snapshot.step_overdue),
        completed_step_id=getattr(snapshot, "completed_step_id", "") or "",
        current_step_id=snapshot.current_step_id,
        date_needs_update=date_needs_update,
    )


def _tagged_specs(process_id: str, snapshot) -> list[dict[str, Any]]:
    engine = ScenarioEngine.get()
    tagged: list[dict[str, Any]] = []
    seen: set[tuple[str, str, str]] = set()
    for spec in snapshot.fp_fields:
        item = {**spec, "_step_id": snapshot.current_step_id}
        key = (item.get("section", ""), item.get("field", ""), snapshot.current_step_id)
        seen.add(key)
        tagged.append(item)
    completed = getattr(snapshot, "completed_step_id", "") or ""
    if completed:
        for spec in engine.get_fp_fields_for_step(process_id, completed):
            key = (spec.get("section", ""), spec.get("field", ""), completed)
            if key in seen:
                continue
            tagged.append({**spec, "_step_id": completed})
            seen.add(key)
    return tagged


def _pending_from_spec(
    spec: dict[str, Any],
    *,
    process_id: str,
    row_id: int,
    ctx: FpRuleContext,
) -> FpFieldPending:
    proposal = propose_value(process_id, spec)
    return FpFieldPending(
        section=spec.get("section", ""),
        field=spec.get("field", ""),
        fill_type=spec.get("fill_type", ""),
        fill_trigger=spec.get("fill_trigger", ""),
        fill_trigger_description=spec.get("fill_trigger_description", ""),
        format=spec.get("format"),
        condition=spec.get("condition"),
        row_id=row_id,
        proposed_value=proposal["value"] if proposal else None,
        proposed_source=proposal["sensor_id"] if proposal else "",
        due_reason=due_reason(spec, ctx),
    )


def _find_spec(
    process_id: str,
    snapshot,
    section: str,
    field: str,
) -> dict[str, Any]:
    for spec in _tagged_specs(process_id, snapshot):
        if spec.get("section") == section and spec.get("field") == field:
            return spec
    return {}


class GetFpStatusTool(BaseTool):
    name = "get_fp_status"
    description = GET_FP_STATUS_DESCRIPTION
    args_schema = GetFpStatusInput

    def run(self, process_id: str) -> GetFpStatusOutput:
        engine = _ensure_fp_process(process_id)
        snapshot = engine.get_step_snapshot(process_id)
        tagged = _tagged_specs(process_id, snapshot)
        status = FpStore.get().get_status(
            process_id,
            snapshot.current_step_id,
            tagged,
        )
        ctx = _rule_context(process_id, snapshot)
        spec_lookup = {(s.get("section", ""), s.get("field", "")): s for s in tagged}
        pending_models: list[FpFieldPending] = []
        for raw in status["pending_fields"]:
            spec = spec_lookup.get((raw.get("section", ""), raw.get("field", "")), raw)
            pending_models.append(
                _pending_from_spec(
                    spec,
                    process_id=process_id,
                    row_id=raw.get("row_id", 0),
                    ctx=ctx,
                )
            )
        actionable: list[FpFieldPending] = []
        pending_by_key = {
            (p.section, p.field, p.row_id): p for p in pending_models
        }
        for spec in tagged:
            section = spec.get("section", "")
            field = spec.get("field", "")
            row_id = status["next_row_id"] if section == "D" else 0
            if not is_actionable(spec, ctx):
                continue
            base = pending_by_key.get((section, field, row_id))
            if base is None:
                continue
            enriched = _pending_from_spec(
                spec,
                process_id=process_id,
                row_id=row_id,
                ctx=ctx,
            )
            actionable.append(enriched)

        return GetFpStatusOutput(
            process_id=status["process_id"],
            current_step_id=status["current_step_id"],
            filled_count=status["filled_count"],
            pending_count=status["pending_count"],
            filled_fields=[FpFieldFilled(**f) for f in status["filled_fields"]],
            pending_fields=pending_models,
            filled_current_step=[FpFieldPending(**f) for f in status["filled_current_step"]],
            actionable_fields=actionable,
            next_row_id=status.get("next_row_id", 1),
            section_d_rows=[FpSectionDRow(**row) for row in status.get("section_d_rows", [])],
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
        value: str = "",
        operator_confirmed: bool = False,
        row_id: int = 0,
    ) -> FillFpFieldOutput:
        engine = _ensure_fp_process(process_id)
        snapshot = engine.get_step_snapshot(process_id)
        spec = _find_spec(process_id, snapshot, section, field)
        fill_type = spec.get("fill_type", "")
        ctx = _rule_context(process_id, snapshot)
        if spec and is_conditional(spec) and _sim() is not None and not is_actionable(spec, ctx):
            raise ValueError("Campo condicional sem desvio neste turno.")

        source = "operator"
        resolved = value
        if not resolved:
            proposal = propose_value(process_id, spec) if spec else None
            if proposal:
                resolved = proposal["value"]
                if proposal.get("sensor_id"):
                    source = f"sensor:{proposal['sensor_id']}"
        elif spec.get("fill_type") == "auto_validated":
            proposal = propose_value(process_id, spec)
            if proposal and resolved == proposal["value"] and proposal.get("sensor_id"):
                source = f"sensor:{proposal['sensor_id']}"

        result = FpStore.get().fill_field(
            process_id,
            section,
            field,
            resolved,
            operator_confirmed=operator_confirmed,
            row_id=row_id,
            step_id=snapshot.current_step_id,
            fill_type=fill_type,
            source=source,
        )
        TurnMemory.get().record_fp(process_id, section, field, row_id)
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
