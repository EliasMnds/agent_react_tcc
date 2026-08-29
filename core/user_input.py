"""Broker de entrada do terminal: único leitor de stdin, roteamento ask vs evento livre."""

from __future__ import annotations

import queue
import threading
from collections.abc import Callable

import config
from simulation.control import SimCommandResult, parse_command_line


class UserInputBroker:
    """
    Centraliza o roteamento de linhas lidas do stdin.

    Quando ask_user está ativo, linhas vão para a fila de resposta.
    Caso contrário, linhas não vazias vão para a fila de eventos do agente.
    Comandos /sim ou sim ... são enfileirados no SimulationEngine.
    """

    def __init__(
        self,
        event_queue: queue.Queue,
        *,
        on_sim_result: Callable[[SimCommandResult], None] | None = None,
    ) -> None:
        self._event_queue = event_queue
        self._waiting_for_answer = threading.Event()
        self._answer_queue: queue.Queue[str] = queue.Queue()
        self._on_sim_result = on_sim_result

    def is_waiting_for_answer(self) -> bool:
        return self._waiting_for_answer.is_set()

    def begin_wait_for_answer(self) -> None:
        self._waiting_for_answer.set()

    def cancel_wait(self) -> None:
        self._waiting_for_answer.clear()

    def wait_for_answer(self) -> str:
        """Bloqueia até a stdin thread (ou o dashboard) entregar uma linha para ask_user."""
        self.begin_wait_for_answer()
        try:
            return self._answer_queue.get().strip()
        except EOFError:
            return ""
        finally:
            self.cancel_wait()

    def submit_answer(self, text: str) -> bool:
        """Entrega resposta HITL (browser ou stdin). False se ninguém está esperando."""
        if not self._waiting_for_answer.is_set():
            return False
        self._answer_queue.put(text)
        return True

    def submit_chat(self, text: str) -> str:
        """Enfileira fala livre do operador. Recusa se ask_user está ativo."""
        if self.is_waiting_for_answer():
            return "waiting_for_answer"
        stripped = (text or "").strip()
        if not stripped:
            return "empty"
        self._event_queue.put(stripped)
        return "ok"

    def route_line(self, line: str) -> None:
        """Roteia uma linha lida exclusivamente pela StdinReaderThread."""
        if self._waiting_for_answer.is_set():
            self._answer_queue.put(line)
            return

        cmd = parse_command_line(line, ui_mode=config.UI_MODE)
        if cmd is not None:
            from simulation.engine import SimulationEngine

            engine = SimulationEngine.get()
            engine.enqueue_command(cmd)
            results = engine.process_pending_commands()
            if self._on_sim_result and results:
                self._on_sim_result(results[-1])
            return

        if line.strip():
            self._event_queue.put(line.strip())

    def report_sim(self, result: SimCommandResult) -> None:
        if self._on_sim_result:
            self._on_sim_result(result)


_broker: UserInputBroker | None = None


def init_broker(
    event_queue: queue.Queue,
    *,
    on_sim_result: Callable[[SimCommandResult], None] | None = None,
) -> UserInputBroker:
    global _broker
    _broker = UserInputBroker(event_queue, on_sim_result=on_sim_result)
    return _broker


def get_broker() -> UserInputBroker:
    if _broker is None:
        raise RuntimeError("UserInputBroker não inicializado. Chame init_broker() em main().")
    return _broker


def reset_broker() -> None:
    global _broker
    _broker = None
