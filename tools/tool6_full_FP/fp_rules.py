"""Regras baratas de aplicabilidade da FP — sem eval() do texto IT (E4-T2)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class FpRuleContext:
    has_deviation: bool
    has_sensor_alert: bool
    has_vehicle_event: bool
    step_overdue: bool
    completed_step_id: str
    current_step_id: str
    date_needs_update: bool = False

    @property
    def in_attention_scope(self) -> bool:
        return (
            self.has_deviation
            or self.has_sensor_alert
            or self.has_vehicle_event
            or self.step_overdue
            or bool(self.completed_step_id)
        )


def is_conditional(spec: dict[str, Any]) -> bool:
    fill_type = spec.get("fill_type") or ""
    trigger = spec.get("fill_trigger") or ""
    return fill_type == "conditional" or trigger == "conditional"


def is_actionable(spec: dict[str, Any], ctx: FpRuleContext) -> bool:
    """
    Só o que o operador deve ver agora.

    Manual immediate (Data/Turno) fica em pending_fields, não em actionable —
    senão o 1º tick da banca pergunta cabeçalho em vez de mostrar o alerta.
    """
    fill_type = spec.get("fill_type") or ""
    trigger = spec.get("fill_trigger") or ""
    section = spec.get("section") or ""
    field_name = spec.get("field") or ""
    spec_step = spec.get("_step_id") or ""

    # NOVA REGRA: Campos de Data são acionáveis quando desatualizados ou em atenção
    if field_name == "Data" and fill_type == "manual" and trigger == "immediate":
        return ctx.date_needs_update or ctx.in_attention_scope

    if is_conditional(spec):
        return ctx.has_deviation or ctx.has_sensor_alert or ctx.step_overdue

    if trigger == "on_completion":
        return bool(ctx.completed_step_id) and spec_step == ctx.completed_step_id

    if section == "D" and ctx.has_vehicle_event:
        return True

    if fill_type == "auto_validated":
        return ctx.in_attention_scope or ctx.has_vehicle_event

    return False


def due_reason(spec: dict[str, Any], ctx: FpRuleContext) -> str:
    if not is_actionable(spec, ctx):
        return ""
    
    field_name = spec.get("field") or ""
    if field_name == "Data" and ctx.date_needs_update:
        return "date_outdated"
    if field_name == "Data" and (spec.get("fill_type") == "manual" and spec.get("fill_trigger") == "immediate"):
        return "date_manual"
    
    if is_conditional(spec):
        return "conditional_deviation"
    if (spec.get("fill_trigger") or "") == "on_completion":
        return "on_completion"
    if (spec.get("section") or "") == "D" and ctx.has_vehicle_event:
        return "vehicle_event"
    if (spec.get("fill_type") or "") == "auto_validated":
        return "auto_validated"
    return "actionable"
