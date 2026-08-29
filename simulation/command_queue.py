"""Fila thread-safe de comandos manuais de simulação (E1-T4)."""

from __future__ import annotations

import threading
from collections import deque

from simulation.control import SimCommand


class SimCommandQueue:
    """Comandos enfileirados pelo stdin e drenados no tick_all()."""

    def __init__(self) -> None:
        self._commands: deque[SimCommand] = deque()
        self._lock = threading.Lock()

    def push(self, cmd: SimCommand) -> None:
        with self._lock:
            self._commands.append(cmd)

    def drain(self) -> list[SimCommand]:
        with self._lock:
            commands = list(self._commands)
            self._commands.clear()
            return commands

    def clear(self) -> None:
        with self._lock:
            self._commands.clear()
