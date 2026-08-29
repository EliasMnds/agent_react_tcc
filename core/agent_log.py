"""Ring buffer do ciclo ReAct para o dashboard (E7)."""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, ClassVar


@dataclass
class AgentLog:
    """Últimos eventos do agente + pergunta HITL pendente."""

    _instance: ClassVar[AgentLog | None] = None
    _events: deque[dict[str, Any]] = field(default_factory=lambda: deque(maxlen=200))
    pending_ask: dict[str, Any] | None = None

    @classmethod
    def get(cls) -> AgentLog:
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    @classmethod
    def reset(cls) -> None:
        cls._instance = None

    def append(self, kind: str, text: str) -> None:
        cleaned = (text or "").strip()
        if len(cleaned) > 500:
            cleaned = cleaned[:497] + "..."
        self._events.append(
            {
                "ts": datetime.now().strftime("%H:%M:%S"),
                "kind": kind,
                "text": cleaned,
            }
        )

    def recent(self, n: int = 40) -> list[dict[str, Any]]:
        items = list(self._events)
        if n <= 0:
            return items
        return items[-n:]

    def set_pending_ask(self, payload: dict[str, Any] | None) -> None:
        self.pending_ask = payload

    def clear_pending_ask(self) -> None:
        self.pending_ask = None
