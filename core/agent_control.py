"""Pausa dos ciclos autônomos (ticks) do agente de monitoramento."""

from __future__ import annotations

import threading
from dataclasses import dataclass, field
from typing import Any, ClassVar


@dataclass
class AgentControl:
    """Flag global: ticks de 60 s param; consulta, HITL e /sim seguem."""

    _instance: ClassVar[AgentControl | None] = None
    paused: bool = False
    _lock: threading.Lock = field(default_factory=threading.Lock)

    @classmethod
    def get(cls) -> AgentControl:
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    @classmethod
    def reset(cls) -> None:
        cls._instance = None

    def is_paused(self) -> bool:
        with self._lock:
            return self.paused

    def set_paused(self, paused: bool) -> bool:
        with self._lock:
            self.paused = bool(paused)
            return self.paused

    def snapshot(self) -> dict[str, Any]:
        return {"paused": self.is_paused()}


def ticks_enabled() -> bool:
    return not AgentControl.get().is_paused()
