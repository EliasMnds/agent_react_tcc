"""Testes do UserInputBroker (sem stdin real)."""

from __future__ import annotations

import queue
import threading
import unittest
from unittest.mock import patch

from core.user_input import UserInputBroker, init_broker, get_broker


class TestUserInputBroker(unittest.TestCase):
    def setUp(self) -> None:
        self.event_queue: queue.Queue = queue.Queue()
        self.broker = UserInputBroker(self.event_queue)

    def test_route_to_event_queue_when_not_waiting(self) -> None:
        self.broker.route_line("  mensagem livre  ")
        self.assertEqual(self.event_queue.get_nowait(), "mensagem livre")

    def test_sim_command_not_routed_to_event_queue(self) -> None:
        with patch("config.UI_MODE", "operador"):
            with patch("simulation.engine.SimulationEngine.get") as mock_get:
                mock_engine = mock_get.return_value
                mock_engine.process_pending_commands.return_value = []
                self.broker.route_line("/sim status CA01")
        with self.assertRaises(queue.Empty):
            self.event_queue.get_nowait()
        mock_engine.enqueue_command.assert_called_once()

    def test_ignore_empty_line_when_not_waiting(self) -> None:
        self.broker.route_line("   ")
        with self.assertRaises(queue.Empty):
            self.event_queue.get_nowait()

    def test_route_to_answer_queue_when_waiting(self) -> None:
        self.broker.begin_wait_for_answer()

        def deliver() -> None:
            self.broker.route_line("resposta do operador")

        t = threading.Thread(target=deliver)
        t.start()
        answer = self.broker.wait_for_answer()
        t.join()

        self.assertEqual(answer, "resposta do operador")
        with self.assertRaises(queue.Empty):
            self.event_queue.get_nowait()

    def test_empty_answer_delivered_during_ask(self) -> None:
        self.broker.begin_wait_for_answer()

        def deliver() -> None:
            self.broker.route_line("")

        t = threading.Thread(target=deliver)
        t.start()
        answer = self.broker.wait_for_answer()
        t.join()

        self.assertEqual(answer, "")

    def test_cancel_wait_clears_flag(self) -> None:
        self.broker.begin_wait_for_answer()
        self.broker.cancel_wait()
        self.assertFalse(self.broker.is_waiting_for_answer())

    def test_wait_for_answer_clears_flag_on_exit(self) -> None:
        self.broker.begin_wait_for_answer()

        def deliver() -> None:
            self.broker.route_line("ok")

        t = threading.Thread(target=deliver)
        t.start()
        self.broker.wait_for_answer()
        t.join()

        self.assertFalse(self.broker.is_waiting_for_answer())

    def test_singleton_init_and_get(self) -> None:
        event_queue: queue.Queue = queue.Queue()
        broker = init_broker(event_queue)
        self.assertIs(get_broker(), broker)


if __name__ == "__main__":
    unittest.main()
