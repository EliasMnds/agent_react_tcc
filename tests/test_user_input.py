"""Testes do UserInputBroker (sem stdin real)."""

from __future__ import annotations

import queue
import threading

import pytest
from unittest.mock import patch

from core.user_input import UserInputBroker, get_broker, init_broker, reset_broker


@pytest.fixture
def broker() -> UserInputBroker:
    return UserInputBroker(queue.Queue())


def test_route_to_event_queue_when_not_waiting(broker: UserInputBroker) -> None:
    broker.route_line("  mensagem livre  ")
    assert broker._event_queue.get_nowait() == "mensagem livre"


def test_sim_command_not_routed_to_event_queue(broker: UserInputBroker) -> None:
    with patch("config.UI_MODE", "operador"):
        with patch("simulation.engine.SimulationEngine.get") as mock_get:
            mock_engine = mock_get.return_value
            mock_engine.process_pending_commands.return_value = []
            broker.route_line("/sim status CA01")
    with pytest.raises(queue.Empty):
        broker._event_queue.get_nowait()
    mock_engine.enqueue_command.assert_called_once()


def test_ignore_empty_line_when_not_waiting(broker: UserInputBroker) -> None:
    broker.route_line("   ")
    with pytest.raises(queue.Empty):
        broker._event_queue.get_nowait()


def test_route_to_answer_queue_when_waiting(broker: UserInputBroker) -> None:
    broker.begin_wait_for_answer()

    def deliver() -> None:
        broker.route_line("resposta do operador")

    t = threading.Thread(target=deliver)
    t.start()
    answer = broker.wait_for_answer()
    t.join()

    assert answer == "resposta do operador"
    with pytest.raises(queue.Empty):
        broker._event_queue.get_nowait()


def test_empty_answer_delivered_during_ask(broker: UserInputBroker) -> None:
    broker.begin_wait_for_answer()

    def deliver() -> None:
        broker.route_line("")

    t = threading.Thread(target=deliver)
    t.start()
    answer = broker.wait_for_answer()
    t.join()

    assert answer == ""


def test_cancel_wait_clears_flag(broker: UserInputBroker) -> None:
    broker.begin_wait_for_answer()
    broker.cancel_wait()
    assert not broker.is_waiting_for_answer()


def test_wait_for_answer_clears_flag_on_exit(broker: UserInputBroker) -> None:
    broker.begin_wait_for_answer()

    def deliver() -> None:
        broker.route_line("ok")

    t = threading.Thread(target=deliver)
    t.start()
    broker.wait_for_answer()
    t.join()

    assert not broker.is_waiting_for_answer()


def test_singleton_init_and_get() -> None:
    reset_broker()
    event_queue: queue.Queue = queue.Queue()
    created = init_broker(event_queue)
    assert get_broker() is created
    reset_broker()
