"""Relógio de cenário com escala variável (×12 ↔ ×1) e pace do SimulationEngine."""

from __future__ import annotations

from datetime import datetime, timedelta

import pytest

from simulation.engine import SimulationEngine, inject_for_tests
from simulation.plant_config import load_plant_config, resolve_plant_config_path
from tools.tool1_monitor_process.scenario_engine import AcceleratedClock, ScenarioEngine

T0 = datetime(2026, 7, 12, 8, 0, 0)


def _clock(scale: float = 12) -> AcceleratedClock:
    clock = AcceleratedClock(scale, scenario_start=T0, wall_start=T0)
    clock.set_wall_now(T0)
    return clock


def _wall(minutes: float = 0, seconds: float = 0) -> datetime:
    return T0 + timedelta(minutes=minutes, seconds=seconds)


def _elapsed_min(clock: AcceleratedClock) -> float:
    return (clock.now() - T0).total_seconds() / 60


def test_base_scale_runs_accelerated() -> None:
    clock = _clock()
    clock.set_wall_now(_wall(minutes=2))
    assert _elapsed_min(clock) == pytest.approx(24)
    assert clock.effective_scale() == 12
    assert clock.pace() == AcceleratedClock.PACE_NORMAL


def test_hold_runs_real_time_without_jump_and_resumes() -> None:
    clock = _clock()
    clock.set_wall_now(_wall(minutes=1))
    assert _elapsed_min(clock) == pytest.approx(12)

    clock.set_hold(True)
    assert _elapsed_min(clock) == pytest.approx(12)  # sem salto ao trocar de escala
    assert clock.pace() == AcceleratedClock.PACE_ASK
    assert clock.effective_scale() == 1

    clock.set_wall_now(_wall(minutes=3))  # 2 min reais em ×1
    assert _elapsed_min(clock) == pytest.approx(14)

    clock.set_hold(False)
    clock.set_wall_now(_wall(minutes=4))  # 1 min real em ×12
    assert _elapsed_min(clock) == pytest.approx(26)
    assert clock.effective_scale() == 12


def test_slow_at_switches_exactly_at_the_boundary() -> None:
    clock = _clock()
    clock.set_slow_at(T0 + timedelta(minutes=24))  # alcançado em 2 min reais

    clock.set_wall_now(_wall(minutes=1))
    assert _elapsed_min(clock) == pytest.approx(12)
    assert clock.pace() == AcceleratedClock.PACE_NORMAL

    # 3 min reais: 2 min a ×12 (24) + 1 min a ×1 (1) — sem precisar consultar antes
    clock.set_wall_now(_wall(minutes=3))
    assert _elapsed_min(clock) == pytest.approx(25)
    assert clock.pace() == AcceleratedClock.PACE_STEP_DONE
    assert clock.effective_scale() == 1


def test_slow_at_in_the_past_runs_real_time_and_clearing_restores_speed() -> None:
    clock = _clock()
    clock.set_wall_now(_wall(minutes=1))  # cenário em +12
    clock.set_slow_at(T0 + timedelta(minutes=5))  # já passou
    clock.set_wall_now(_wall(minutes=2))
    assert _elapsed_min(clock) == pytest.approx(13)

    clock.set_slow_at(None)
    clock.set_wall_now(_wall(minutes=3))
    assert _elapsed_min(clock) == pytest.approx(25)
    assert clock.pace() == AcceleratedClock.PACE_NORMAL


def test_hold_has_priority_over_slow_at_and_both_release_cleanly() -> None:
    clock = _clock()
    clock.set_slow_at(T0 + timedelta(minutes=120))
    clock.set_hold(True)
    clock.set_wall_now(_wall(minutes=1))
    assert _elapsed_min(clock) == pytest.approx(1)
    assert clock.pace() == AcceleratedClock.PACE_ASK
    clock.set_hold(False)
    clock.set_wall_now(_wall(minutes=2))
    assert _elapsed_min(clock) == pytest.approx(13)


def test_advance_scenario_minutes_moves_forward() -> None:
    clock = _clock()
    clock.set_wall_now(_wall(minutes=1))
    clock.advance_scenario_minutes(30)
    assert _elapsed_min(clock) == pytest.approx(42)
    clock.set_wall_now(_wall(minutes=2))
    assert _elapsed_min(clock) == pytest.approx(54)


# ---------------------------------------------------------------------------
# Pace no SimulationEngine (relógio acelerado real, parede fixa)
# ---------------------------------------------------------------------------


@pytest.fixture
def sim() -> SimulationEngine:
    SimulationEngine.reset()
    ScenarioEngine.reset()
    plant = load_plant_config(resolve_plant_config_path("banca"))
    engine = inject_for_tests(plant=plant)
    clock = engine.scenario._clock
    assert clock is not None
    clock.set_wall_now(clock._anchor_wall)
    for entry in plant.processes:
        engine.ensure_process(entry.process_id, entry.status)
    engine.tick_all()
    yield engine
    SimulationEngine.reset()
    ScenarioEngine.reset()


def _wall_advance(sim: SimulationEngine, seconds: float) -> None:
    clock = sim.scenario._clock
    clock.set_wall_now(clock._wall() + timedelta(seconds=seconds))


def test_step_done_slows_clock_until_next_cycle_advances_the_step(sim: SimulationEngine) -> None:
    assert sim.scenario.get_current_step_id("CA01") == "A.1"
    assert sim.effective_time_scale() == 12
    assert sim.time_pace() == "normal"

    # A.1 típico = 12 min de cenário = 60 s reais a ×12
    _wall_advance(sim, 61)
    sim.get_monitor_output("CA01")  # poll do dashboard reprograma o pace
    assert sim.scenario.get_current_step_id("CA01") == "A.1"  # ninguém fez tick ainda
    assert sim.time_pace() == "step_done"
    assert sim.effective_time_scale() == 1

    before = sim.now()
    _wall_advance(sim, 30)
    assert (sim.now() - before).total_seconds() == pytest.approx(30)  # ×1, sem skip

    sim.tick_all()  # próximo ciclo do agente avança o passo
    assert sim.scenario.get_current_step_id("CA01") == "A.2"
    assert sim.time_pace() == "normal"
    assert sim.effective_time_scale() == 12


def test_slowdown_happens_at_the_exact_boundary_without_polling(sim: SimulationEngine) -> None:
    start = sim.now()
    sim.refresh_pace()
    _wall_advance(sim, 120)  # 2 min reais sem ninguém consultar
    elapsed = (sim.now() - start).total_seconds() / 60
    # 60 s a ×12 (12 min) + 60 s a ×1 (1 min)
    assert elapsed == pytest.approx(13)


def test_open_warning_keeps_accelerated_clock(sim: SimulationEngine) -> None:
    sim.place_on_chain("CA02")
    assert sim.warning_holds("CA02")
    _wall_advance(sim, 600)
    sim.refresh_pace()
    assert sim.time_pace() == "normal"
    assert sim.effective_time_scale() == 12


def test_ask_pending_runs_real_time_and_releases(sim: SimulationEngine) -> None:
    start = sim.now()
    sim.set_ask_pending(True)
    assert sim.time_pace() == "ask"
    assert sim.effective_time_scale() == 1
    _wall_advance(sim, 30)
    assert (sim.now() - start).total_seconds() == pytest.approx(30)

    sim.set_ask_pending(False)
    assert sim.time_pace() == "normal"
    mark = sim.now()
    _wall_advance(sim, 10)
    assert (sim.now() - mark).total_seconds() == pytest.approx(120)


def test_finished_process_goes_back_to_accelerated(sim: SimulationEngine) -> None:
    sim.scenario.retire("CA01")
    sim.refresh_pace()
    assert sim.time_pace() == "normal"
    assert sim.effective_time_scale() == 12


def test_ask_user_tool_holds_clock_only_while_waiting(sim: SimulationEngine) -> None:
    from unittest.mock import MagicMock, patch

    from core.agent_log import AgentLog
    from core.turn_memory import TurnMemory
    from tools.tool4_user_io.tool import AskUserTool

    TurnMemory.reset()
    AgentLog.reset()
    seen: dict[str, object] = {}

    def fake_ask(question: str, fp=None) -> str:
        seen["pace"] = sim.time_pace()
        seen["scale"] = sim.effective_time_scale()
        return "ok"

    ui = MagicMock()
    ui.ask.side_effect = fake_ask
    with patch("tools.tool4_user_io.tool.get_ui", return_value=ui):
        result = AskUserTool().run(question="Posso seguir?")

    assert result.action == "answered"
    assert seen == {"pace": "ask", "scale": 1}
    assert sim.time_pace() == "normal"
    assert sim.effective_time_scale() == 12


def test_ask_user_tool_releases_clock_when_ui_raises(sim: SimulationEngine) -> None:
    from unittest.mock import MagicMock, patch

    from core.agent_log import AgentLog
    from core.turn_memory import TurnMemory
    from tools.tool4_user_io.tool import AskUserTool

    TurnMemory.reset()
    AgentLog.reset()
    ui = MagicMock()
    ui.ask.side_effect = RuntimeError("stdin fechado")
    with patch("tools.tool4_user_io.tool.get_ui", return_value=ui):
        with pytest.raises(RuntimeError):
            AskUserTool().run(question="Posso seguir?")
    assert sim.time_pace() == "normal"
