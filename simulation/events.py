"""Fila de eventos simulados (E1-T3)."""

from __future__ import annotations

from collections import deque

from simulation.models import SimEvent


class EventQueue:
    """Eventos pendentes da simulação — extensível em E1-T3."""

    def __init__(self) -> None:
        self._events: deque[SimEvent] = deque()

    def pending(self, process_id: str | None = None) -> list[SimEvent]:
        if process_id is None:
            return list(self._events)
        pid = process_id.upper()
        return [event for event in self._events if event.process_id.upper() == pid]

    def push(self, event: SimEvent) -> None:
        self._events.append(event)

    def pop(self, process_id: str | None = None) -> SimEvent | None:
        if process_id is None:
            return self._events.popleft() if self._events else None
        pid = process_id.upper()
        for index, event in enumerate(self._events):
            if event.process_id.upper() == pid:
                del self._events[index]
                return event
        return None

    def clear(self) -> None:
        self._events.clear()
