"""Cadeia sequencial: um processo por vez e passagem com confirmação."""

from __future__ import annotations

from datetime import datetime, timedelta

import pytest

from simulation.engine import HandoffNotPending, SimulationEngine, inject_for_tests


class FixedClock:
    def __init__(self, start: datetime) -> None:
        self._current = start

    def now(self) -> datetime:
        return self._current

    def advance(self, minutes: float) -> None:
        self._current += timedelta(minutes=minutes)


@pytest.fixture(autouse=True)
def reset_simulation() -> None:
    SimulationEngine.reset()
    yield
    SimulationEngine.reset()


def _finish(sim: SimulationEngine, clock: FixedClock, process_id: str) -> None:
    steps = list(sim.scenario._flat_steps[process_id])
    for _ in steps:
        clock.advance(100000)
        sim.tick_all()
        if sim.scenario.runtime_status(process_id) == "finished":
            return
    raise AssertionError(f"{process_id} não terminou o roteiro")


def test_bootstrap_runs_only_ca01() -> None:
    clock = FixedClock(datetime(2026, 7, 12, 8, 0, 0))
    sim = inject_for_tests(now_fn=clock.now)
    output = sim.get_monitor_output()
    active = [p.process_id for p in output.processes if p.status == "active"]
    queued = [p.process_id for p in output.processes if p.status == "queued"]
    assert active == ["CA01"]
    assert queued == [f"CA{i:02d}" for i in range(2, 11)]
    assert output.handoff is None


def test_active_elapsed_grows_between_ticks() -> None:
    clock = FixedClock(datetime(2026, 7, 12, 8, 0, 0))
    sim = inject_for_tests(now_fn=clock.now)
    sim.ensure_process("CA01", "active")
    first = sim.get_monitor_output("CA01").processes[0].elapsed_in_step_minutes
    clock.advance(5)
    second = sim.get_monitor_output("CA01").processes[0].elapsed_in_step_minutes
    assert second >= first + 4


def test_queued_clock_stays_stopped() -> None:
    clock = FixedClock(datetime(2026, 7, 12, 8, 0, 0))
    sim = inject_for_tests(now_fn=clock.now)
    sim.get_monitor_output()
    ca02_step = sim.scenario.get_current_step_id("CA02")
    clock.advance(40)
    sim.tick_all()
    ca02 = sim.get_monitor_output("CA02").processes[0]
    assert ca02.status == "queued"
    assert ca02.elapsed_in_step_minutes == 0
    assert ca02.step_overdue is False
    assert sim.scenario.get_current_step_id("CA02") == ca02_step


def test_finish_freezes_clock_and_opens_handoff() -> None:
    clock = FixedClock(datetime(2026, 7, 12, 8, 0, 0))
    sim = inject_for_tests(now_fn=clock.now)
    for entry in sim.plant.processes:
        sim.ensure_process(entry.process_id, entry.status)
    _finish(sim, clock, "CA01")
    done = sim.get_monitor_output("CA01").processes[0]
    frozen = done.elapsed_minutes
    step_frozen = done.elapsed_in_step_minutes
    clock.advance(90)
    again = sim.get_monitor_output("CA01").processes[0]
    assert again.status == "finished"
    assert again.elapsed_minutes == frozen
    assert again.elapsed_in_step_minutes == step_frozen
    handoff = sim.get_monitor_output().handoff
    assert handoff is not None
    assert handoff.completed_process_id == "CA01"
    assert handoff.next_process_id == "CA02"


def test_confirm_resets_next_clock_and_second_confirm_fails() -> None:
    clock = FixedClock(datetime(2026, 7, 12, 8, 0, 0))
    sim = inject_for_tests(now_fn=clock.now)
    for entry in sim.plant.processes:
        sim.ensure_process(entry.process_id, entry.status)
    clock.advance(25)
    _finish(sim, clock, "CA01")
    announced = sim.get_monitor_output(announce_handoff=True)
    ca01 = next(p for p in announced.processes if p.process_id == "CA01")
    assert ca01.needs_attention is True
    assert ca01.attention_reason == "handoff_ready"
    again = sim.get_monitor_output(announce_handoff=True)
    ca01_again = next(p for p in again.processes if p.process_id == "CA01")
    assert ca01_again.attention_reason != "handoff_ready"

    started = sim.confirm_handoff()
    assert started.next_process_id == "CA02"
    ca02 = sim.get_monitor_output("CA02").processes[0]
    assert ca02.status == "active"
    assert ca02.current_step_id == "A.1"
    assert ca02.elapsed_in_step_minutes == 0
    assert sim.get_monitor_output().handoff is None
    with pytest.raises(HandoffNotPending):
        sim.confirm_handoff()


def test_ca10_finishes_without_next() -> None:
    clock = FixedClock(datetime(2026, 7, 12, 8, 0, 0))
    sim = inject_for_tests(now_fn=clock.now)
    for entry in sim.plant.processes:
        sim.ensure_process(entry.process_id, entry.status)
    sim.place_on_chain("CA10")
    assert sim.scenario.runtime_status("CA10") == "active"
    assert sim.scenario.runtime_status("CA09") == "finished"
    _finish(sim, clock, "CA10")
    output = sim.get_monitor_output()
    assert output.handoff is None
    assert sim.scenario.runtime_status("CA10") == "finished"
    with pytest.raises(HandoffNotPending):
        sim.confirm_handoff()
