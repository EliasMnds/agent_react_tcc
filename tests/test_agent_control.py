"""Pausa dos ciclos autônomos do agente."""

from __future__ import annotations

import queue

from core.agent_control import AgentControl, ticks_enabled
from main import enqueue_autonomous_tick


def test_ticks_enabled_by_default() -> None:
    assert ticks_enabled() is True
    assert AgentControl.get().snapshot() == {"paused": False}


def test_pause_disables_ticks() -> None:
    AgentControl.get().set_paused(True)
    assert ticks_enabled() is False
    assert AgentControl.get().is_paused() is True
    AgentControl.get().set_paused(False)
    assert ticks_enabled() is True


def test_enqueue_tick_skipped_when_paused() -> None:
    event_queue: queue.Queue = queue.Queue()
    AgentControl.get().set_paused(True)
    assert enqueue_autonomous_tick(event_queue) is False
    assert event_queue.empty()
    AgentControl.get().set_paused(False)
    assert enqueue_autonomous_tick(event_queue) is True
    assert event_queue.get_nowait() == "tick"
