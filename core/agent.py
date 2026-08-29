"""Loop principal do agente ReAct: orquestra Reasoning e Acting."""

from __future__ import annotations

import json
import queue

import config
from core import reasoning
from core.error_handling import ToolExecutionError, log_error
from core.state import AgentState
from core.turn_memory import TurnMemory
from core.ui import get_ui
from tools.registry import ToolRegistry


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
                    ui.react_step("Error", f"Reasoning failed: {response.content}")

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
                            ui.react_step("Action", f"{call.name}({call.arguments})")
                            result_json = registry.dispatch(call.name, call.arguments)
                            ui.react_step("Observation", result_json)
                            state.add_tool_result(call.id, result_json)

                        except Exception as e:
                            tool_execution_errors += 1
                            tool_error = ToolExecutionError(call.name, str(e), e)
                            log_error(tool_error, f"Executing tool {call.name}")

                            error_result = {
                                "error": True,
                                "message": f"Tool '{call.name}' failed: {str(e)}",
                                "tool_name": call.name
                            }
                            state.add_tool_result(call.id, str(error_result))
                            ui.react_step("Observation", f"ERROR: {str(e)}")

                    if tool_execution_errors >= len(response.tool_calls):
                        ui.warning("Todas as tools falharam. Continuando com próximo step...")

                else:
                    final = response.content or "(sem resposta)"
                    ui.react_step("Thought", final)
                    state.add_assistant(final)
                    ui.final_answer(final)
                    break

            except Exception as e:
                consecutive_errors += 1
                context = f"Agent loop step {step_num + 1}/{max_steps}"
                log_error(e, context)

                ui.react_step("Critical", f"Erro crítico no step {step_num + 1}: {str(e)}")

                if consecutive_errors >= 2:
                    ui.error("Erros críticos consecutivos. Encerrando ciclo atual.")
                    break

                ui.warning("Tentando recuperar do erro crítico...")

        else:
            ui.warning("Limite de steps atingido neste ciclo.")

        if consecutive_errors > 0:
            ui.status(f"Ciclo finalizado com {consecutive_errors} erro(s) consecutivo(s).")
