"""Chat consultivo em paralelo ao monitoramento."""

from __future__ import annotations

from datetime import datetime

import pytest

from core.agent_log import AgentLog
from core.consult_chat import (
    CONSULT_TOOL_NAMES,
    PeekMonitorProcessTool,
    build_consult_registry,
    init_consult_worker,
    reset_consult_worker,
)
from simulation.engine import SimulationEngine, inject_for_tests
from tools.tool1_monitor_process.tool import MonitorProcessTool


class FixedClock:
    def __init__(self, start: datetime) -> None:
        self._current = start

    def now(self) -> datetime:
        return self._current


@pytest.fixture(autouse=True)
def _reset() -> None:
    AgentLog.reset()
    SimulationEngine.reset()
    reset_consult_worker()
    yield
    reset_consult_worker()
    AgentLog.reset()
    SimulationEngine.reset()


def test_consult_registry_is_read_only() -> None:
    registry = build_consult_registry()
    names = {schema["function"]["name"] for schema in registry.to_openai_tools()}
    assert names == CONSULT_TOOL_NAMES
    assert "fill_fp_field" not in names
    assert "notify_user" not in names
    assert "ask_user" not in names


def test_peek_monitor_does_not_tick() -> None:
    clock = FixedClock(datetime(2026, 7, 12, 8, 0, 0))
    sim = inject_for_tests(now_fn=clock.now)
    sim.ensure_process("CA01", "active")
    called: list[str] = []
    original = sim.tick_all

    def wrapped() -> None:
        called.append("tick")
        original()

    sim.tick_all = wrapped  # type: ignore[method-assign]
    PeekMonitorProcessTool().run("CA01")
    assert called == []
    MonitorProcessTool().run("CA01")
    assert called == ["tick"]


def test_submit_without_thread_does_not_use_agent_queue() -> None:
    worker = init_consult_worker(start_thread=False)
    assert worker.submit("qual o passo do CA02?") == "ok"
    snap = AgentLog.get().chat_snapshot()
    assert snap["busy"] is True
    assert snap["status"] == "queued"
    assert snap["messages"][0]["text"] == "qual o passo do CA02?"
    assert worker.submit("   ") == "empty"
