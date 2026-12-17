"""
Ponto de entrada do agente ReAct.

Inicia duas threads auxiliares:
  - TimerThread: coloca um evento "tick" na fila a cada TIMER_INTERVAL_SECONDS.
  - StdinReaderThread: lê linhas do terminal e coloca o texto digitado na fila.

O loop principal (core/agent.py) consome a fila e executa um ciclo ReAct
para cada evento recebido.
"""

from __future__ import annotations

import argparse
import os
import queue
import sys
import threading
import time

import config
from core import agent
from core.agent_control import ticks_enabled
from core.consult_chat import init_consult_worker
from core.ui import get_ui, init_ui
from core.user_input import get_broker, init_broker
from simulation.control import SimCommandResult
from simulation.session import reset_session_on_start
from tools.registry import ToolRegistry
from tools.tool1_monitor_process.tool import MonitorProcessTool
from tools.tool2_sensors.tool import SensorsTool
from tools.tool3_manual_rag.tool import ConsultManualTool
from tools.tool4_user_io.tool import AskUserTool, NotifyUserTool
from tools.tool5_get_current_time.tool import GetCurrentTimeTool
from tools.acknowledge_warning.tool import AcknowledgeWarningTool
from tools.tool6_full_FP.tool import ExportFpTool, FillFpFieldTool, GetFpStatusTool


def _build_registry() -> ToolRegistry:
    registry = ToolRegistry()
    registry.register(MonitorProcessTool())
    registry.register(SensorsTool())
    registry.register(ConsultManualTool())
    registry.register(NotifyUserTool())
    registry.register(AskUserTool())
    registry.register(GetCurrentTimeTool())
    registry.register(GetFpStatusTool())
    registry.register(FillFpFieldTool())
    registry.register(ExportFpTool())
    registry.register(AcknowledgeWarningTool())
    return registry


def enqueue_autonomous_tick(event_queue: queue.Queue) -> bool:
    """Enfileira um tick a menos que o agente esteja pausado."""
    if not ticks_enabled():
        return False
    event_queue.put("tick")
    return True


def _timer_thread(event_queue: queue.Queue, stop: threading.Event) -> None:
    """Dispara um 'tick' imediatamente e depois a cada TIMER_INTERVAL_SECONDS."""
    enqueue_autonomous_tick(event_queue)
    while not stop.is_set():
        stop.wait(timeout=config.TIMER_INTERVAL_SECONDS)
        if not stop.is_set():
            enqueue_autonomous_tick(event_queue)


def _on_sim_result(result: SimCommandResult) -> None:
    get_ui().sim_result(result.message, ok=result.ok, details=result.details)


def _stdin_reader_thread(stop: threading.Event) -> None:
    """Único leitor de stdin; roteia linhas via UserInputBroker."""
    ui = get_ui()
    broker = get_broker()
    if config.UI_MODE == "programador":
        ui.status(
            f"Digite uma mensagem a qualquer momento para interagir. "
            f"Comandos de simulação: sim status CA01 | /sim status CA01 (operador). "
            f"(ciclo autônomo: {config.TIMER_INTERVAL_SECONDS}s)"
        )
    while not stop.is_set():
        try:
            prompt = "Você: " if broker.is_waiting_for_answer() else ""
            line = input(prompt)
        except EOFError:
            break
        broker.route_line(line)


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Agent ReAct — Monitoramento de Processos Industriais"
    )
    parser.add_argument(
        "--mode",
        choices=["operador", "programador"],
        default=config.UI_MODE,
        help="Modo de interface: operador (minimalista) ou programador (log ReAct completo)",
    )
    parser.add_argument(
        "--plant",
        default=None,
        help="Planta: banca (pack de demonstração) | plant_config.json | caminho. Default: planta completa CA01–CA10.",
    )
    parser.add_argument(
        "--dashboard",
        action="store_true",
        help="Sobe o dashboard HTTP (FastAPI) numa thread, ao lado do terminal.",
    )
    parser.add_argument(
        "--dashboard-port",
        type=int,
        default=8765,
        help="Porta do dashboard (default 8765).",
    )
    parser.add_argument(
        "--demo",
        "--banca",
        action="store_true",
        dest="demo",
        help="Sobe a demonstração: planta banca, balança do CA01 fora da faixa ao sair do DDS, dashboard e agente já em ciclo.",
    )
    return parser.parse_args()


def _run_dashboard(host: str, port: int) -> None:
    import uvicorn
    from dashboard.api import app

    uvicorn.run(app, host=host, port=port, log_level="warning")


def main() -> None:
    args = _parse_args()
    if args.demo:
        args.dashboard = True
        if not args.plant:
            args.plant = "banca"
    config.apply_ui_mode(args.mode)
    if args.plant:
        os.environ["PLANT_CONFIG"] = args.plant
        config.PLANT_CONFIG = args.plant
    reset_session_on_start()
    init_consult_worker()
    ui = init_ui(args.mode)
    ui.banner()

    registry = _build_registry()
    event_queue: queue.Queue = queue.Queue()
    init_broker(event_queue, on_sim_result=_on_sim_result)
    if args.demo:
        from dashboard.api import set_shift_view
        from simulation.engine import SimulationEngine
        from simulation.profile_loader import banca_opening_plant

        set_shift_view(True)
        sim = SimulationEngine.get()
        sim.plant = banca_opening_plant(sim.plant)
    stop_event = threading.Event()

    timer = threading.Thread(
        target=_timer_thread,
        args=(event_queue, stop_event),
        daemon=True,
        name="TimerThread",
    )
    stdin_reader = threading.Thread(
        target=_stdin_reader_thread,
        args=(stop_event,),
        daemon=True,
        name="StdinReaderThread",
    )

    timer.start()
    stdin_reader.start()

    if args.dashboard:
        dash = threading.Thread(
            target=_run_dashboard,
            args=("127.0.0.1", args.dashboard_port),
            daemon=True,
            name="DashboardThread",
        )
        dash.start()
        url = f"http://127.0.0.1:{args.dashboard_port}"
        if args.mode == "programador":
            ui.status(f"Dashboard: {url}  ·  OpenAPI: {url}/docs  ·  kiosk: {url}/?kiosk=1")
        else:
            print(f"Dashboard: {url}", flush=True)

    try:
        agent.run(event_queue, registry)
    except KeyboardInterrupt:
        get_ui().status("Encerrando monitoramento...")
    finally:
        stop_event.set()
        sys.exit(0)


if __name__ == "__main__":
    main()
