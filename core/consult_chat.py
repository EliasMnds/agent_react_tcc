"""Chat consultivo do dashboard: worker em thread, sem a fila do monitoramento."""

from __future__ import annotations

import json
import queue
import threading

import config
from core import reasoning
from core.agent_log import AgentLog
from core.error_handling import ToolExecutionError, log_error
from core.state import AgentState
from simulation.engine import SimulationEngine
from tools.registry import ToolRegistry
from tools.tool1_monitor_process.scenario_engine import ScenarioEngine, normalize_process_id
from tools.tool1_monitor_process.schema import MonitorProcessOutput
from tools.tool1_monitor_process.tool import MonitorProcessTool
from tools.tool2_sensors.schema import SensorsOutput
from tools.tool2_sensors.tool import SensorsTool
from tools.tool3_manual_rag.tool import ConsultManualTool
from tools.tool5_get_current_time.tool import GetCurrentTimeTool
from tools.tool6_full_FP.schema import GetFpStatusOutput
from tools.tool6_full_FP.tool import GetFpStatusTool

CONSULT_TOOL_NAMES = frozenset(
    {
        "monitor_process",
        "sensors",
        "consult_manual",
        "get_current_time",
        "get_fp_status",
    }
)

_TOOL_STATUS = {
    "consult_manual": "rag",
    "sensors": "sensors",
    "monitor_process": "monitor",
    "get_current_time": "time",
    "get_fp_status": "fp",
}

CONSULT_SYSTEM_PROMPT = """\
Você é um consultor da planta de beneficiamento de ouro. O operador faz perguntas \
no chat do dashboard.

Responda em português, de forma objetiva. Use somente tools de leitura:
monitor_process (snapshot da planta, não avança o tempo), sensors, consult_manual, \
get_fp_status e get_current_time.

Não preencha Folha de Processo, não notifique, não exporte e não chame ask_user. \
Não tome ação operacional — só explique o estado e os procedimentos.

Quando usar consult_manual, repita o campo citation na resposta final.
"""

CONSULT_TRIGGER = (
    "Consulta do operador (somente leitura). Não preencha FP, não notifique, "
    "não exporte e não use ask_user. Pergunta: {question}"
)


def _plant_status(process_id: str) -> str:
    pid = normalize_process_id(process_id)
    sim = SimulationEngine._instance
    if sim is None:
        return "active"
    for entry in sim.plant.processes:
        if entry.process_id == pid:
            return entry.status
    return "active"


class PeekMonitorProcessTool(MonitorProcessTool):
    """Igual à tool 1, sem tick_all — o chat não avança o cenário."""

    def run(self, process_id: str | None = None) -> MonitorProcessOutput:
        sim = SimulationEngine.get()
        for entry in sim.plant.processes:
            try:
                sim.ensure_process(entry.process_id, entry.status)
            except FileNotFoundError:
                continue
        return sim.get_monitor_output(process_id)


class PeekSensorsTool(SensorsTool):
    """Leituras sem limpar a memória de alertas do turno de monitoramento."""

    def run(self, process_id: str) -> SensorsOutput:
        return SimulationEngine.get().get_sensor_readings(process_id)


class PeekGetFpStatusTool(GetFpStatusTool):
    """FP sem forçar o processo para active."""

    def run(self, process_id: str) -> GetFpStatusOutput:
        engine = ScenarioEngine.get()
        pid = normalize_process_id(process_id)
        if pid not in engine._state:
            engine.ensure_process(pid, _plant_status(pid))
        saved = engine.ensure_process
        engine.ensure_process = lambda process_id, status="active": None  # type: ignore[method-assign]
        try:
            return super().run(process_id)
        finally:
            engine.ensure_process = saved  # type: ignore[method-assign]


def build_consult_registry() -> ToolRegistry:
    registry = ToolRegistry()
    registry.register(PeekMonitorProcessTool())
    registry.register(PeekSensorsTool())
    registry.register(ConsultManualTool())
    registry.register(GetCurrentTimeTool())
    registry.register(PeekGetFpStatusTool())
    return registry


class ConsultWorker:
    """Fila própria: uma pergunta de cada vez, em paralelo ao loop de tick."""

    def __init__(self, *, start_thread: bool = True) -> None:
        self._queue: queue.Queue[str] = queue.Queue()
        self._registry = build_consult_registry()
        self._thread: threading.Thread | None = None
        if start_thread:
            self._thread = threading.Thread(
                target=self._loop,
                daemon=True,
                name="ConsultChat",
            )
            self._thread.start()

    @property
    def started(self) -> bool:
        return self._thread is not None

    def submit(self, text: str) -> str:
        stripped = (text or "").strip()
        if not stripped:
            return "empty"
        log = AgentLog.get()
        log.append_chat("user", stripped)
        log.set_chat_status_if_idle("queued")
        self._queue.put(stripped)
        return "ok"

    def _loop(self) -> None:
        state = AgentState(system_prompt=CONSULT_SYSTEM_PROMPT)
        tools = self._registry.to_openai_tools(CONSULT_TOOL_NAMES)
        while True:
            question = self._queue.get()
            self._run_cycle(state, tools, question)

    def _run_cycle(self, state: AgentState, tools: list[dict], question: str) -> None:
        log = AgentLog.get()
        log.set_chat_status("thinking")
        state.reset_cycle()
        state.add_trigger(CONSULT_TRIGGER.format(question=question))

        max_steps = config.MAX_REACT_STEPS
        consecutive_errors = 0
        had_tools = False

        for _step in range(max_steps):
            if had_tools:
                log.set_chat_status("answering")
            try:
                response = reasoning.step(state, tools)
            except Exception as exc:
                consecutive_errors += 1
                log_error(exc, "ConsultWorker reasoning")
                if consecutive_errors >= 2:
                    log.append_chat("assistant", f"Não consegui consultar agora: {exc}")
                    log.set_chat_status("")
                    return
                continue

            if response.has_error:
                consecutive_errors += 1
                if consecutive_errors >= 3:
                    log.append_chat(
                        "assistant",
                        response.content or "Erro ao consultar. Tente de novo.",
                    )
                    log.set_chat_status("")
                    return
                continue

            consecutive_errors = 0

            if response.reasoning_content:
                from core.agent import _log_react

                _log_react("Reasoning", response.reasoning_content)

            if response.has_tool_calls:
                had_tools = True
                state.messages.append(
                    {
                        "role": "assistant",
                        "content": response.content or "",
                        "tool_calls": [
                            {
                                "id": call.id,
                                "type": "function",
                                "function": {
                                    "name": call.name,
                                    "arguments": json.dumps(call.arguments, ensure_ascii=False)
                                    if isinstance(call.arguments, dict)
                                    else str(call.arguments),
                                },
                            }
                            for call in response.tool_calls
                        ],
                    }
                )
                for call in response.tool_calls:
                    log.set_chat_status(_TOOL_STATUS.get(call.name, "thinking"))
                    try:
                        result_json = self._registry.dispatch(call.name, call.arguments)
                    except Exception as exc:
                        tool_error = ToolExecutionError(call.name, str(exc), exc)
                        log_error(tool_error, f"ConsultWorker {call.name}")
                        result_json = json.dumps(
                            {"error": True, "message": str(exc), "tool_name": call.name}
                        )
                    state.add_tool_result(call.id, result_json)
                continue

            final = (response.content or "").strip() or "(sem resposta)"
            state.add_assistant(final)
            log.append_chat("assistant", final)
            log.set_chat_status("")
            return

        log.append_chat("assistant", "Limite de passos da consulta atingido. Reformule a pergunta.")
        log.set_chat_status("")


_worker: ConsultWorker | None = None


def init_consult_worker(*, start_thread: bool = True) -> ConsultWorker:
    global _worker
    _worker = ConsultWorker(start_thread=start_thread)
    return _worker


def get_consult_worker() -> ConsultWorker:
    if _worker is None:
        raise RuntimeError("ConsultWorker não inicializado. Chame init_consult_worker() em main().")
    return _worker


def reset_consult_worker() -> None:
    global _worker
    _worker = None
