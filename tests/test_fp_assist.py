"""Proposta auto_validated e confirmação FP (E4-T1)."""

from __future__ import annotations

from datetime import datetime, timedelta
from unittest.mock import MagicMock, patch

import pytest

from core.turn_memory import TurnMemory
from simulation.engine import SimulationEngine, inject_for_tests
from tools.tool1_monitor_process.scenario_engine import ScenarioEngine
from tools.tool4_user_io.tool import AskUserTool
from tools.tool6_full_FP.fp_assist import (
    extract_sensor_id_from_spec,
    interpret_fp_reply,
    propose_value,
)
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


def test_extract_sensor_from_note() -> None:
    spec = {
        "fill_type": "auto_validated",
        "note": "Sistema preenche automaticamente a partir do SEN-COR-01; operador confirma",
        "field": "Alimentação (t/h)",
    }
    assert extract_sensor_id_from_spec(spec) == "SEN-COR-01"


def test_propose_value_from_engine_reading() -> None:
    clock = FixedClock(datetime(2026, 7, 12, 6, 0, 0))
    sim = inject_for_tests(now_fn=clock.now)
    sim.ensure_process("CA02")
    sim.set_sensor("CA02", "SEN-COR-01", 142.0, "normal")
    spec = {
        "fill_type": "auto_validated",
        "note": "a partir do SEN-COR-01",
        "field": "Alimentação (t/h)",
    }
    proposal = propose_value("CA02", spec)
    assert proposal is not None
    assert proposal["sensor_id"] == "SEN-COR-01"
    assert "142" in proposal["value"]


def test_interpret_confirm_override_deny() -> None:
    assert interpret_fp_reply("s", "71 C") == ("answered", "71 C")
    assert interpret_fp_reply("sim", "71 C") == ("answered", "71 C")
    assert interpret_fp_reply("80", "71 C") == ("answered", "80")
    assert interpret_fp_reply("n", "71 C") == ("skipped", None)


def test_ask_user_accepts_proposal() -> None:
    ui = MagicMock()
    ui.ask.return_value = "s"
    with patch("tools.tool4_user_io.tool.get_ui", return_value=ui):
        result = AskUserTool().run(
            question="Confirma alimentação?",
            process_id="CA02",
            section="D",
            field="Alimentação (t/h)",
            proposed_value="142 t/h",
            proposed_source="SEN-COR-01",
        )
    assert result.action == "answered"
    assert result.user_response == "142 t/h"


def test_ask_user_deny_does_not_record() -> None:
    ui = MagicMock()
    ui.ask.return_value = "n"
    with patch("tools.tool4_user_io.tool.get_ui", return_value=ui):
        result = AskUserTool().run(
            question="Confirma?",
            process_id="CA02",
            section="D",
            field="Alimentação (t/h)",
            proposed_value="142 t/h",
        )
    assert result.action == "skipped"
    assert not TurnMemory.get().has_fp("CA02", "D", "Alimentação (t/h)")


def test_fill_auto_validated_empty_value_uses_proposal() -> None:
    clock = FixedClock(datetime(2026, 7, 12, 6, 0, 0))
    inject_for_tests(now_fn=clock.now)
    spec = {
        "section": "D",
        "field": "Alimentação (t/h)",
        "fill_type": "auto_validated",
        "note": "SEN-COR-01",
        "_step_id": "C.1",
    }
    with patch("tools.tool6_full_FP.tool._find_spec", return_value=spec), patch(
        "tools.tool6_full_FP.tool.propose_value",
        return_value={"value": "142 t/h", "sensor_id": "SEN-COR-01", "unit": "t/h"},
    ):
        result = FillFpFieldTool().run(
            process_id="CA02",
            section="D",
            field="Alimentação (t/h)",
            value="",
            operator_confirmed=True,
            row_id=1,
        )
    assert result.value == "142 t/h"
    assert result.source == "sensor:SEN-COR-01"


def test_operator_confirmed_false_still_blocks() -> None:
    clock = FixedClock(datetime(2026, 7, 12, 6, 0, 0))
    inject_for_tests(now_fn=clock.now)
    with pytest.raises(ValueError, match="ask_user"):
        FillFpFieldTool().run(
            process_id="CA01",
            section="A",
            field="Data",
            value="12/07/2026",
            operator_confirmed=False,
        )


def test_get_fp_status_exposes_proposed_on_auto_validated() -> None:
    clock = FixedClock(datetime(2026, 7, 12, 6, 0, 0))
    sim = inject_for_tests(now_fn=clock.now)
    sim.ensure_process("CA02")
    status = GetFpStatusTool().run("CA02")
    auto = [f for f in status.pending_fields if f.fill_type == "auto_validated"]
    assert status.current_step_id == "A.1"
    assert not auto
    headers = {f.field for f in status.pending_fields}
    assert "Data" in headers
    assert all(f.field != "Data" for f in status.actionable_fields)


def test_propose_value_for_date_field() -> None:
    """Testa proposta automática de data para campos manuais."""
    clock = FixedClock(datetime(2026, 7, 12, 6, 0, 0))
    inject_for_tests(now_fn=clock.now)
    
    spec = {
        "section": "A",
        "field": "Data",
        "fill_type": "manual",
        "fill_trigger": "immediate",
        "format": "DD/MM/AAAA"
    }
    
    proposal = propose_value("CA01", spec)
    assert proposal is not None
    assert proposal["value"] == "12/07/2026"
    assert proposal["sensor_id"] == "system_clock"
    assert proposal["unit"] == ""


def test_date_needs_update_when_different() -> None:
    """Testa detecção de data desatualizada."""
    clock = FixedClock(datetime(2026, 7, 12, 6, 0, 0))
    inject_for_tests(now_fn=clock.now)
    
    # Preenche data com valor antigo
    FillFpFieldTool().run(
        process_id="CA01",
        section="A",
        field="Data",
        value="11/07/2026",  # Data diferente da atual
        operator_confirmed=True,
    )
    
    # Verifica que precisa atualizar
    store = FpStore.get()
    assert store.needs_date_update("CA01") is True


def test_date_does_not_need_update_when_same() -> None:
    """Testa que data atual não precisa ser atualizada."""
    clock = FixedClock(datetime(2026, 7, 12, 6, 0, 0))
    inject_for_tests(now_fn=clock.now)
    
    # Preenche data com valor atual
    FillFpFieldTool().run(
        process_id="CA01",
        section="A",
        field="Data",
        value="12/07/2026",  # Data igual à atual
        operator_confirmed=True,
    )
    
    # Verifica que não precisa atualizar
    store = FpStore.get()
    assert store.needs_date_update("CA01") is False


def test_date_becomes_actionable_when_outdated() -> None:
    """Testa que campos de Data ficam acionáveis quando desatualizados."""
    clock = FixedClock(datetime(2026, 7, 12, 6, 0, 0))
    inject_for_tests(now_fn=clock.now)
    
    # Preenche data antiga manualmente no store
    store = FpStore.get()
    with patch("tools.tool6_full_FP.fp_store.ScenarioEngine") as mock_scenario:
        mock_scenario.get.return_value.now.return_value = datetime(2026, 7, 11, 6, 0, 0)
        
        # Simula preenchimento de data antiga
        from tools.tool6_full_FP.fp_store import FpFieldEntry, FpProcessState
        state = FpProcessState(process_id="CA01", started_at="2026-07-11T06:00:00")
        state.fields.append(FpFieldEntry(
            section="A",
            field="Data", 
            value="11/07/2026",
            filled_at="2026-07-11T06:00:00",
            confirmed=True
        ))
        store._states["CA01"] = state
        
        # Muda para data atual (12/07)
        mock_scenario.get.return_value.now.return_value = datetime(2026, 7, 12, 6, 0, 0)
        
        # Verifica que precisa atualizar
        assert store.needs_date_update("CA01") is True
