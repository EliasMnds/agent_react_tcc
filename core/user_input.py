"""Broker de entrada do terminal: único leitor de stdin, roteamento ask vs evento livre."""

from __future__ import annotations

import queue
import threading


class UserInputBroker:
    """
    Centraliza o roteamento de linhas lidas do stdin.

    Quando ask_user está ativo, linhas vão para a fila de resposta.
    Caso contrário, linhas não vazias vão para a fila de eventos do agente.
    """

    def __init__(self, event_queue: queue.Queue) -> None:
        self._event_queue = event_queue
        self._waiting_for_answer = threading.Event()
        self._answer_queue: queue.Queue[str] = queue.Queue()

    def is_waiting_for_answer(self) -> bool:
        return self._waiting_for_answer.is_set()

    def begin_wait_for_answer(self) -> None:
        self._waiting_for_answer.set()

    def cancel_wait(self) -> None:
        self._waiting_for_answer.clear()

    def wait_for_answer(self) -> str:
        """Bloqueia até a stdin thread entregar uma linha para ask_user."""
        self.begin_wait_for_answer()
        try:
            return self._answer_queue.get().strip()
        except EOFError:
            return ""
        finally:
            self.cancel_wait()

    def route_line(self, line: str) -> None:
        """Roteia uma linha lida exclusivamente pela StdinReaderThread."""
        if self._waiting_for_answer.is_set():
            self._answer_queue.put(line)
        elif line.strip():
            self._event_queue.put(line.strip())


_broker: UserInputBroker | None = None


def init_broker(event_queue: queue.Queue) -> UserInputBroker:
    global _broker
    _broker = UserInputBroker(event_queue)
    return _broker


def get_broker() -> UserInputBroker:
    if _broker is None:
        raise RuntimeError("UserInputBroker não inicializado. Chame init_broker() em main().")
    return _broker
