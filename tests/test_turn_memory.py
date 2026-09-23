"""Testes da memória de turno e anti-spam de notify_user (E3-T1)."""

from __future__ import annotations

import tempfile
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from core.agent_log import AgentLog
from core.turn_memory import TurnMemory, extract_process_id, extract_sensor_id
from simulation.control import SimCommand, execute_command, parse_command_line
from simulation.engine import SimulationEngine, inject_for_tests
from tools.tool2_sensors.tool import SensorsTool
from tools.tool4_user_io.tool import AskUserTool, NotifyUserTool


class FixedClock:
    def __init__(self, start: datetime) -> None:
        self._current = start

    def now(self) -> datetime:
        return self._current

    def advance(self, minutes: float) -> None:
        self._current += timedelta(minutes=minutes)


@pytest.fixture(autouse=True)
def reset_singletons() -> None:
    TurnMemory.reset()
    SimulationEngine.reset()
    yield
    TurnMemory.reset()
    SimulationEngine.reset()


def _notify_tool() -> NotifyUserTool:
    return NotifyUserTool()


def test_extract_ids_from_message() -> None:
    text = "CA02 mancal SEN-BRT-02 em 71 C"
    assert extract_process_id(text) == "CA02"
    assert extract_sensor_id(text) == "SEN-BRT-02"


def test_duplicate_alert_is_suppressed() -> None:
    ui = MagicMock()
    tool = _notify_tool()
    kwargs = {
        "message": "CA02 SEN-BRT-02 em 71 °C",
        "level": "warning",
        "process_id": "CA02",
        "sensor_id": "SEN-BRT-02",
        "kind": "alert",
    }
    with patch("tools.tool4_user_io.tool.get_ui", return_value=ui), patch(
        "config.SILENT_USER_IO", False
    ):
        first = tool.run(**kwargs)
        second = tool.run(**kwargs)

    assert first.action == "notified"
    assert second.action == "suppressed"
    assert ui.notify.call_count == 1


def test_notify_records_kind_on_dashboard() -> None:
    ui = MagicMock()
    with patch("tools.tool4_user_io.tool.get_ui", return_value=ui), patch(
        "config.SILENT_USER_IO", False
    ):
        NotifyUserTool().run(
            message="CA01 A.1 → A.2",
            level="info",
            process_id="CA01",
            kind="step",
            previous_step_id="A.1",
            current_step_id="A.2",
        )
    event = AgentLog.get().recent(1)[0]
    assert event["kind"] == "notify"
    assert event["notify_kind"] == "step"
    assert event["action"] == "notified"
    assert event["level"] == "info"


def test_escalation_warning_to_critical_notifies() -> None:
    ui = MagicMock()
    tool = _notify_tool()
    with patch("tools.tool4_user_io.tool.get_ui", return_value=ui), patch(
        "config.SILENT_USER_IO", False
    ):
        warning = tool.run(
            message="CA02 SEN-BRT-02 warning",
            level="warning",
            process_id="CA02",
            sensor_id="SEN-BRT-02",
            kind="alert",
        )
        critical = tool.run(
            message="CA02 SEN-BRT-02 critical",
            level="critical",
            process_id="CA02",
            sensor_id="SEN-BRT-02",
            kind="alert",
        )

    assert warning.action == "notified"
    assert critical.action == "notified"
    assert ui.notify.call_count == 2


def test_regex_fallback_without_schema_ids() -> None:
    ui = MagicMock()
    tool = _notify_tool()
    message = "Alerta CA02: SEN-BRT-02 acima do limiar"
    with patch("tools.tool4_user_io.tool.get_ui", return_value=ui), patch(
        "config.SILENT_USER_IO", False
    ):
        first = tool.run(message=message, level="warning")
        second = tool.run(message=message, level="warning")

    assert first.action == "notified"
    assert second.action == "suppressed"
    assert ui.notify.call_count == 1


def test_kind_info_is_not_stored_as_alert() -> None:
    ui = MagicMock()
    tool = _notify_tool()
    with patch("tools.tool4_user_io.tool.get_ui", return_value=ui), patch(
        "config.SILENT_USER_IO", False
    ):
        first = tool.run(
            message="FP gravada no CA01",
            level="info",
            process_id="CA01",
            kind="info",
        )
        second = tool.run(
            message="FP gravada no CA01",
            level="info",
            process_id="CA01",
            kind="info",
        )

    assert first.action == "notified"
    assert second.action == "notified"
    assert ui.notify.call_count == 2
    assert not TurnMemory.get().notified_alerts


def test_duplicate_step_transition_suppressed() -> None:
    ui = MagicMock()
    tool = _notify_tool()
    kwargs = {
        "message": "CA01 A.1 → A.2",
        "level": "info",
        "process_id": "CA01",
        "kind": "step",
        "previous_step_id": "A.1",
        "current_step_id": "A.2",
    }
    with patch("tools.tool4_user_io.tool.get_ui", return_value=ui), patch(
        "config.SILENT_USER_IO", False
    ):
        first = tool.run(**kwargs)
        second = tool.run(**kwargs)

    assert first.action == "notified"
    assert second.action == "suppressed"


def test_sim_reset_turn_allows_alert_again() -> None:
    ui = MagicMock()
    tool = _notify_tool()
    kwargs = {
        "message": "CA02 SEN-BRT-02 em 71 °C",
        "level": "warning",
        "process_id": "CA02",
        "sensor_id": "SEN-BRT-02",
        "kind": "alert",
    }
    with patch("tools.tool4_user_io.tool.get_ui", return_value=ui), patch(
        "config.SILENT_USER_IO", False
    ):
        assert tool.run(**kwargs).action == "notified"
        assert tool.run(**kwargs).action == "suppressed"

        from tools.tool6_full_FP.fp_store import FpStore

        with tempfile.TemporaryDirectory() as tmp:
            FpStore.reset()
            FpStore._instance = FpStore(output_dir=Path(tmp))
            cmd = parse_command_line("sim reset-turn", ui_mode="programador")
            assert cmd is not None
            result = execute_command(cmd, SimulationEngine.get())
            assert result.ok

        assert tool.run(**kwargs).action == "notified"
    assert ui.notify.call_count == 2


def test_export_fp_clears_only_that_process_fp() -> None:
    memory = TurnMemory.get()
    memory.record_alert("CA02", "SEN-BRT-02", "warning")
    memory.record_fp("CA01", "A", "Data")
    memory.record_fp("CA02", "A", "Turno")
    memory.clear_fp("CA01")
    assert "CA02:SEN-BRT-02:warning" in memory.notified_alerts
    assert not memory.has_fp("CA01", "A", "Data")
    assert memory.has_fp("CA02", "A", "Turno")


def test_sensors_normal_clears_alert_so_it_can_refire() -> None:
    start = datetime(2026, 7, 12, 6, 0, 0)
    clock = FixedClock(start)
    sim = inject_for_tests(now_fn=clock.now)
    sim.ensure_process("CA02")

    memory = TurnMemory.get()
    memory.record_alert("CA02", "SEN-BRT-02", "warning")

    sim.set_sensor("CA02", "SEN-BRT-02", 40.0, "normal")
    sim.tick_all()
    SensorsTool().run("CA02")

    assert memory.should_notify_alert("CA02", "SEN-BRT-02", "warning")

    ui = MagicMock()
    with patch("tools.tool4_user_io.tool.get_ui", return_value=ui), patch(
        "config.SILENT_USER_IO", False
    ):
        result = NotifyUserTool().run(
            message="voltou o warning",
            level="warning",
            process_id="CA02",
            sensor_id="SEN-BRT-02",
            kind="alert",
        )
    assert result.action == "notified"


def test_ask_user_skipped_if_fp_already_recorded() -> None:
    TurnMemory.get().record_fp("CA01", "A", "Data")
    ui = MagicMock()
    with patch("tools.tool4_user_io.tool.get_ui", return_value=ui):
        result = AskUserTool().run(
            question="Confirma Data=12/07?",
            process_id="CA01",
            section="A",
            field="Data",
        )
    assert result.action == "skipped"
    ui.ask.assert_not_called()


def test_summary_for_prompt_lists_alerts() -> None:
    memory = TurnMemory.get()
    memory.record_alert("CA02", "SEN-BRT-02", "warning")
    memory.record_step("CA01", "A.1", "A.2")
    text = memory.summary_for_prompt()
    assert "CA02:SEN-BRT-02:warning" in text
    assert "CA01:A.1:A.2" in text


def test_parse_reset_turn_operador() -> None:
    cmd = parse_command_line("/sim reset-turn", ui_mode="operador")
    assert cmd is not None
    assert cmd.subcommand == "reset-turn"
    assert cmd.process_id == ""
