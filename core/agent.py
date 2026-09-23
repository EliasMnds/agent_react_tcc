"""Loop principal do agente ReAct: orquestra Reasoning e Acting."""

from __future__ import annotations

import json
import queue

import config
from core import reasoning
from core.error_handling import ToolExecutionError, log_error
from core.state import AgentState
from core.turn_memory import TurnMemory
from core.agent_control import ticks_enabled
from core.agent_log import AgentLog
from core.metrics import RuntimeMetrics
from core.ui import get_ui
from core.ui.programador import format_consult_manual_log, is_consult_manual_observation
from tools.registry import ToolRegistry

_LABEL_TO_JSONL = {
    "Trigger": "trigger",
    "Action": "tool_call",
    "Observation": "tool_result",
    "Thought": "thought",
    "Resposta": "final_answer",
    "Error": "error",
    "Critical": "error",
}


def _tool_name(action: str) -> str:
    return (action or "").split("(", 1)[0].strip()


def _log_react(label: str, content: str) -> None:
    text = content or ""
    if label == "Observation":
        try:
            parsed = json.loads(text)
        except (json.JSONDecodeError, TypeError):
            parsed = None
        if isinstance(parsed, dict) and is_consult_manual_observation(parsed):
            text = format_consult_manual_log(parsed)
    log = AgentLog.get()
    if label == "Trigger":
        log.begin_cycle()
        RuntimeMetrics.get().inc_cycles()
        log.record("cycle_start", text, dashboard_kind=None)
        log.record("trigger", text, dashboard_kind="Trigger")
        return
    if label == "Resposta":
        log.record("final_answer", text, dashboard_kind="Resposta")
        log.end_cycle()
        return
    if label == "Action":
        log.record("tool_call", text, dashboard_kind="Action", tool=_tool_name(text))
        return
    jsonl_kind = _LABEL_TO_JSONL.get(label, label.lower())
    extra: dict = {}
    if jsonl_kind == "error":
        extra["label"] = label
    log.record(jsonl_kind, text, dashboard_kind=label, **extra)


def run(event_queue: queue.Queue, registry: ToolRegistry) -> None:
    """
    Loop principal do agente. Bloqueia em event_queue aguardando:
      - evento de timer (string "tick")
      - input do usuário (string com o texto digitado)

    A cada evento, executa um ciclo ReAct completo:
      Thought → Action (tool call) → Observation → ... → resposta final
    """
    ui = get_ui()
    state = AgentState()
    tools = registry.to_openai_tools()

    ui.status("Monitoramento iniciado. Aguardando primeiro ciclo...")

    while True:
        try:
            event: str = event_queue.get(timeout=1)
        except queue.Empty:
            continue

        if event == "tick" and not ticks_enabled():
            continue

        ui.cycle_divider()

        # Prepara mensagem de trigger para o LLM
        if event == "tick":
            trigger_text = (
                "Novo ciclo de monitoramento autônomo iniciado. "
                "Verifique processos, sensores, horário (se aplicável), "
                "campos pendentes da FP e step_advanced (transições de passo). "
                + TurnMemory.get().summary_for_prompt()
            )
        else:
            trigger_text = f"O operador enviou uma mensagem: {event}"

        ui.react_step("Trigger", trigger_text)
        _log_react("Trigger", trigger_text)
        state.reset_cycle()
        state.add_trigger(trigger_text)

        # Ciclo interno de Reasoning + Acting
        max_steps = config.MAX_REACT_STEPS
        consecutive_errors = 0  # Contador de erros consecutivos

        for step_num in range(max_steps):
            try:
                response = reasoning.step(state, tools)

                # Verifica se houve erro no reasoning
                if response.has_error:
                    consecutive_errors += 1
                    err = f"Reasoning failed: {response.content}"
                    ui.react_step("Error", err)
                    _log_react("Error", err)

                    if consecutive_errors >= 3:
                        ui.error(
                            f"Muitos erros consecutivos ({consecutive_errors}). "
                            "Pulando para próximo ciclo."
                        )
                        break

                    if response.error_info and response.error_info.get("recoverable", False):
                        ui.warning("Erro recuperável detectado, tentando continuar...")
                        continue

                    ui.error("Erro não recuperável detectado. Pulando para próximo ciclo.")
                    break

                consecutive_errors = 0

                if response.reasoning_content and config.SHOW_REASONING in ("all", "final"):
                    ui.reasoning(response.reasoning_content)

                if response.has_tool_calls:
                    state.messages.append({
                        "role": "assistant",
                        "content": response.content or "",
                        "tool_calls": [
                            {
                                "id": c.id,
                                "type": "function",
                                "function": {
                                    "name": c.name,
                                    "arguments": json.dumps(c.arguments, ensure_ascii=False)
                                               if isinstance(c.arguments, dict)
                                               else str(c.arguments),
                                }
                            }
                            for c in response.tool_calls
                        ],
                    })

                    tool_execution_errors = 0
                    for call in response.tool_calls:
                        try:
                            action = f"{call.name}({call.arguments})"
                            ui.react_step("Action", action)
                            _log_react("Action", action)
                            result_json = registry.dispatch(call.name, call.arguments)
                            ui.react_step("Observation", result_json)
                            _log_react("Observation", result_json)
                            state.add_tool_result(call.id, result_json)

                        except Exception as e:
                            tool_execution_errors += 1
                            RuntimeMetrics.get().inc_tool_errors()
                            tool_error = ToolExecutionError(call.name, str(e), e)
                            log_error(tool_error, f"Executing tool {call.name}")

                            error_result = {
                                "error": True,
                                "message": f"Tool '{call.name}' failed: {str(e)}",
                                "tool_name": call.name
                            }
                            state.add_tool_result(call.id, str(error_result))
                            err_obs = f"ERROR: {str(e)}"
                            ui.react_step("Observation", err_obs)
                            _log_react("Observation", err_obs)

                    if tool_execution_errors >= len(response.tool_calls):
                        ui.warning("Todas as tools falharam. Continuando com próximo step...")

                else:
                    final = response.content or "(sem resposta)"
                    ui.react_step("Thought", final)
                    _log_react("Thought", final)
                    state.add_assistant(final)
                    ui.final_answer(final)
                    _log_react("Resposta", final)
                    break

            except Exception as e:
                consecutive_errors += 1
                context = f"Agent loop step {step_num + 1}/{max_steps}"
                log_error(e, context)

                crit = f"Erro crítico no step {step_num + 1}: {str(e)}"
                ui.react_step("Critical", crit)
                _log_react("Critical", crit)

                if consecutive_errors >= 2:
                    ui.error("Erros críticos consecutivos. Encerrando ciclo atual.")
                    break

                ui.warning("Tentando recuperar do erro crítico...")

        else:
            ui.warning("Limite de steps atingido neste ciclo.")

        if AgentLog.get().cycle_in_progress():
            AgentLog.get().end_cycle()

        if consecutive_errors > 0:
            ui.status(f"Ciclo finalizado com {consecutive_errors} erro(s) consecutivo(s).")
