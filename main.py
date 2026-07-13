"""
Ponto de entrada do agente ReAct.

Inicia duas threads auxiliares:
  - TimerThread: coloca um evento "tick" na fila a cada TIMER_INTERVAL_SECONDS.
  - StdinReaderThread: lê linhas do terminal e coloca o texto digitado na fila.

O loop principal (core/agent.py) consome a fila e executa um ciclo ReAct
para cada evento recebido.
"""

from __future__ import annotations

import queue
import sys
import threading
import time

import config
from core import agent
from tools.registry import ToolRegistry
from tools.tool1_monitor_process.tool import MonitorProcessTool
from tools.tool2_sensors.tool import SensorsTool
from tools.tool3_manual_rag.tool import ConsultManualTool
from tools.tool4_user_io.tool import AskUserTool, NotifyUserTool


def _build_registry() -> ToolRegistry:
    registry = ToolRegistry()
    registry.register(MonitorProcessTool())
    registry.register(SensorsTool())
    registry.register(ConsultManualTool())
    registry.register(NotifyUserTool())
    registry.register(AskUserTool())
    return registry


def _timer_thread(event_queue: queue.Queue, stop: threading.Event) -> None:
    """Dispara um 'tick' imediatamente e depois a cada TIMER_INTERVAL_SECONDS."""
    event_queue.put("tick")  # primeiro ciclo imediato ao iniciar
    while not stop.is_set():
        stop.wait(timeout=config.TIMER_INTERVAL_SECONDS)
        if not stop.is_set():
            event_queue.put("tick")


def _stdin_reader_thread(event_queue: queue.Queue, stop: threading.Event) -> None:
    """Lê stdin e envia cada linha como evento ao loop do agente."""
    print(f"[AGENT] Digite uma mensagem a qualquer momento para interagir. "
          f"(ciclo autônomo: {config.TIMER_INTERVAL_SECONDS}s)\n")
    while not stop.is_set():
        try:
            line = input()
        except EOFError:
            break
        if line.strip():
            event_queue.put(line.strip())


def main() -> None:
    print("=" * 60)
    print("  Agent ReAct — Monitoramento de Processos Industriais")
    print(f"  Modelo: {config.DEEPSEEK_MODEL}")
    print(f"  Ciclo autônomo: {config.TIMER_INTERVAL_SECONDS}s")
    print("=" * 60)

    registry = _build_registry()
    event_queue: queue.Queue = queue.Queue()
    stop_event = threading.Event()

    timer = threading.Thread(
        target=_timer_thread,
        args=(event_queue, stop_event),
        daemon=True,
        name="TimerThread",
    )
    stdin_reader = threading.Thread(
        target=_stdin_reader_thread,
        args=(event_queue, stop_event),
        daemon=True,
        name="StdinReaderThread",
    )

    timer.start()
    stdin_reader.start()

    try:
        agent.run(event_queue, registry)
    except KeyboardInterrupt:
        print("\n[AGENT] Encerrando monitoramento...")
    finally:
        stop_event.set()
        sys.exit(0)


if __name__ == "__main__":
    main()
