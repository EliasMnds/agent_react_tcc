"""Regras de campos acionáveis da FP (E4-T2)."""

from __future__ import annotations

from datetime import datetime, timedelta
from unittest.mock import patch

import pytest

from core.turn_memory import TurnMemory
from simulation.engine import SimulationEngine, inject_for_tests
from tools.tool1_monitor_process.scenario_engine import ScenarioEngine
from tools.tool6_full_FP.fp_rules import FpRuleContext, is_actionable
from tools.tool6_full_FP.fp_store import FpStore
from tools.tool6_full_FP.tool import FillFpFieldTool, GetFpStatusTool


class FixedClock:
    def __init__(self, start: datetime) -> None:
        self._current = start

    def now(self) -> datetime:
        return self._current

    def advance(self, minutes: float) -> None:
        self._current += timedelta(minutes=minutes)


@pytest.fixture(autouse=True)
def reset_singletons(tmp_path) -> None:
    TurnMemory.reset()
    SimulationEngine.reset()
    FpStore.reset()
    ScenarioEngine.reset()
    FpStore._instance = FpStore(output_dir=tmp_path)
    yield
    TurnMemory.reset()
    SimulationEngine.reset()
    FpStore.reset()
    ScenarioEngine.reset()


def test_conditional_only_with_deviation() -> None:
    spec = {
        "section": "G",
        "field": "Notas",
        "fill_type": "conditional",
        "fill_trigger": "conditional",
        "_step_id": "A.2",
    }
    quiet = FpRuleContext(
        has_deviation=False,
        has_sensor_alert=False,
        has_vehicle_event=False,
        step_overdue=False,
        completed_step_id="",
        current_step_id="A.2",
    )
    noisy = FpRuleContext(
        has_deviation=True,
        has_sensor_alert=False,
        has_vehicle_event=False,
        step_overdue=False,
        completed_step_id="",
        current_step_id="A.2",
    )
    assert not is_actionable(spec, quiet)
    assert is_actionable(spec, noisy)


def test_on_completion_only_for_completed_step() -> None:
    spec = {
        "section": "B",
        "field": "DDS",
        "fill_type": "checkbox",
        "fill_trigger": "on_completion",
        "_step_id": "A.1",
    }
    ctx = FpRuleContext(
        has_deviation=False,
        has_sensor_alert=False,
        has_vehicle_event=False,
        step_overdue=False,
        completed_step_id="A.1",
        current_step_id="A.2",
    )
    assert is_actionable(spec, ctx)
    still_on_a1 = FpRuleContext(
        has_deviation=False,
        has_sensor_alert=False,
        has_vehicle_event=False,
        step_overdue=False,
        completed_step_id="",
        current_step_id="A.1",
    )
    assert not is_actionable(spec, still_on_a1)


def test_status_after_advance_offers_on_completion() -> None:
    clock = FixedClock(datetime(2026, 7, 12, 6, 0, 0))
    sim = inject_for_tests(now_fn=clock.now)
    sim.ensure_process("CA01")
    sim.get_monitor_output("CA01")
    clock.advance(13)
    sim.tick_all()
    status = GetFpStatusTool().run("CA01")
    assert status.current_step_id == "A.2"
    completions = [f for f in status.actionable_fields if f.fill_trigger == "on_completion"]
    assert completions
    assert any("DDS" in f.field for f in completions)


def test_conditional_refused_without_deviation() -> None:
    clock = FixedClock(datetime(2026, 7, 12, 6, 0, 0))
    sim = inject_for_tests(now_fn=clock.now)
    sim.ensure_process("CA01")
    sim.get_monitor_output("CA01")
    clock.advance(13)
    sim.tick_all()
    quiet = FpRuleContext(
        has_deviation=False,
        has_sensor_alert=False,
        has_vehicle_event=False,
        step_overdue=False,
        completed_step_id="A.1",
        current_step_id="A.2",
    )
    with patch("tools.tool6_full_FP.tool._rule_context", return_value=quiet):
        with pytest.raises(ValueError, match="condicional"):
            FillFpFieldTool().run(
                process_id="CA01",
                section="G",
                field="Notas",
                value="desvio inventado",
                operator_confirmed=True,
            )


def test_conditional_allowed_with_warning() -> None:
    clock = FixedClock(datetime(2026, 7, 12, 6, 0, 0))
    sim = inject_for_tests(now_fn=clock.now)
    sim.ensure_process("CA01")
    sim.get_monitor_output("CA01")
    clock.advance(13)
    sim.tick_all()
    sim.set_sensor("CA01", "SEN-PIL-P1", 1.0, "warning")
    result = FillFpFieldTool().run(
        process_id="CA01",
        section="G",
        field="Notas",
        value="estoque baixo",
        operator_confirmed=True,
    )
    assert result.value == "estoque baixo"
    assert result.source == "operator"


def test_vehicle_makes_section_d_actionable() -> None:
    spec = {
        "section": "D",
        "field": "Ticket SB-10",
        "fill_type": "manual",
        "fill_trigger": "immediate",
        "_step_id": "B.1",
    }
    ctx = FpRuleContext(
        has_deviation=False,
        has_sensor_alert=False,
        has_vehicle_event=True,
        step_overdue=False,
        completed_step_id="",
        current_step_id="B.1",
    )
    assert is_actionable(spec, ctx)


def test_date_field_actionable_when_needs_update() -> None:
    """Testa que campos Data são acionáveis quando precisam ser atualizados."""
    spec = {
        "section": "A",
        "field": "Data",
        "fill_type": "manual",
        "fill_trigger": "immediate",
        "_step_id": "A.1",
    }
    
    # Context com data desatualizada
    ctx_outdated = FpRuleContext(
        has_deviation=False,
        has_sensor_alert=False,
        has_vehicle_event=False,
        step_overdue=False,
        completed_step_id="",
        current_step_id="A.1",
        date_needs_update=True,
    )
    assert is_actionable(spec, ctx_outdated)
    
    # Context com data atualizada
    ctx_updated = FpRuleContext(
        has_deviation=False,
        has_sensor_alert=False,
        has_vehicle_event=False,
        step_overdue=False,
        completed_step_id="",
        current_step_id="A.1",
        date_needs_update=False,
    )
    assert not is_actionable(spec, ctx_updated)


def test_date_field_actionable_in_attention_scope() -> None:
    """Testa que campos Data são acionáveis quando processo está em atenção."""
    spec = {
        "section": "A",
        "field": "Data", 
        "fill_type": "manual",
        "fill_trigger": "immediate",
        "_step_id": "A.1",
    }
    
    # Context com desvio (in_attention_scope)
    ctx_attention = FpRuleContext(
        has_deviation=True,
        has_sensor_alert=False,
        has_vehicle_event=False,
        step_overdue=False,
        completed_step_id="",
        current_step_id="A.1",
        date_needs_update=False,
    )
    assert is_actionable(spec, ctx_attention)


def test_non_date_manual_fields_not_actionable() -> None:
    """Testa que outros campos manuais não ficam acionáveis por engano."""
    spec = {
        "section": "A",
        "field": "Turno",
        "fill_type": "manual", 
        "fill_trigger": "immediate",
        "_step_id": "A.1",
    }
    
    ctx = FpRuleContext(
        has_deviation=False,
        has_sensor_alert=False,
        has_vehicle_event=False,
        step_overdue=False,
        completed_step_id="",
        current_step_id="A.1",
        date_needs_update=True,  # Mesmo com data desatualizada
    )
    assert not is_actionable(spec, ctx)  # Campo "Turno" não deve ser acionável
