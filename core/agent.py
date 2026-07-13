"""Loop principal do agente ReAct: orquestra Reasoning e Acting."""

from __future__ import annotations

import json
import queue

import config
from core import reasoning
from core.error_handling import ToolExecutionError, log_error
from core.state import AgentState
from tools.registry import ToolRegistry


def _log(label: str, content: str) -> None:
    if config.VERBOSE:
        print(f"[{label:<11}] {content}")


def run(event_queue: queue.Queue, registry: ToolRegistry) -> None:
    """
    Loop principal do agente. Bloqueia em event_queue aguardando:
      - evento de timer (string "tick")
      - input do usuário (string com o texto digitado)

    A cada evento, executa um ciclo ReAct completo:
      Thought → Action (tool call) → Observation → ... → resposta final
    """
    state = AgentState()
    tools = registry.to_openai_tools()

    print("\n[AGENT] Monitoramento iniciado. Aguardando primeiro ciclo...\n")

    while True:
        try:
            event: str = event_queue.get(timeout=1)
        except queue.Empty:
            continue

        # Prepara mensagem de trigger para o LLM
        if event == "tick":
            trigger_text = (
                "Novo ciclo de monitoramento autônomo iniciado. "
                "Verifique o estado dos processos e sensores."
            )
        else:
            trigger_text = f"O operador enviou uma mensagem: {event}"

        _log("Trigger", trigger_text)
        state.reset_cycle()
        state.add_trigger(trigger_text)

        # Ciclo interno de Reasoning + Acting
        max_steps = 10  # evita loop infinito em caso de mau comportamento do modelo
        consecutive_errors = 0  # Contador de erros consecutivos
        
        for step_num in range(max_steps):
            try:
                response = reasoning.step(state, tools)

                # Verifica se houve erro no reasoning
                if response.has_error:
                    consecutive_errors += 1
                    _log("Error", f"Reasoning failed: {response.content}")
                    
                    # Se houver muitos erros consecutivos, para o ciclo
                    if consecutive_errors >= 3:
                        print(f"[AGENT] Muitos erros consecutivos ({consecutive_errors}). Pulando para próximo ciclo.")
                        break
                    
                    # Se o erro for recuperável, tenta continuar
                    if response.error_info and response.error_info.get("recoverable", False):
                        _log("Warning", "Erro recuperável detectado, tentando continuar...")
                        continue
                    else:
                        # Erro não recuperável, pula para próximo ciclo
                        print("[AGENT] Erro não recuperável detectado. Pulando para próximo ciclo.")
                        break
                
                # Reset contador de erros em caso de sucesso
                consecutive_errors = 0

                # Log do reasoning_content se disponível (deepseek-reasoner)
                if response.reasoning_content and config.VERBOSE:
                    _log("Reasoning", response.reasoning_content[:500] + "..." if len(response.reasoning_content) > 500 else response.reasoning_content)

                if response.has_tool_calls:
                    # 1. Registra a mensagem do assistente com as tool_calls NO HISTÓRICO
                    #    antes dos resultados — ordem exigida pelo protocolo OpenAI.
                    #    IMPORTANTE: Não incluir reasoning_content na mensagem para não causar erro na API.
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

                    # 2. Executa cada tool e adiciona os resultados ao histórico
                    tool_execution_errors = 0
                    for call in response.tool_calls:
                        try:
                            _log("Action", f"{call.name}({call.arguments})")
                            result_json = registry.dispatch(call.name, call.arguments)
                            _log("Observation", result_json[:300])
                            state.add_tool_result(call.id, result_json)
                            
                        except Exception as e:
                            # Erro na execução da tool
                            tool_execution_errors += 1
                            tool_error = ToolExecutionError(call.name, str(e), e)
                            log_error(tool_error, f"Executing tool {call.name}")
                            
                            # Adiciona resultado de erro ao histórico
                            error_result = {
                                "error": True,
                                "message": f"Tool '{call.name}' failed: {str(e)}",
                                "tool_name": call.name
                            }
                            state.add_tool_result(call.id, str(error_result))
                            _log("Observation", f"ERROR: {str(e)}")
                    
                    # Se muitas tools falharam, considera pular ciclo
                    if tool_execution_errors >= len(response.tool_calls):
                        print("[AGENT] Todas as tools falharam. Continuando com próximo step...")

                else:
                    # Resposta final do modelo: sem tool calls
                    final = response.content or "(sem resposta)"
                    _log("Thought", final)
                    state.add_assistant(final)
                    print(f"\n[Resposta] {final}\n")
                    break

            except Exception as e:
                # Erro não capturado no reasoning.step - muito grave
                consecutive_errors += 1
                context = f"Agent loop step {step_num + 1}/{max_steps}"
                log_error(e, context)
                
                _log("Critical", f"Erro crítico no step {step_num + 1}: {str(e)}")
                
                if consecutive_errors >= 2:
                    print("[AGENT] Erros críticos consecutivos. Encerrando ciclo atual.")
                    break
                
                # Tenta continuar se for o primeiro erro crítico
                print("[AGENT] Tentando recuperar do erro crítico...")
                
        else:
            print("[AGENT] Limite de steps atingido neste ciclo.")
            
        # Log final do ciclo se houve erros
        if consecutive_errors > 0:
            print(f"[AGENT] Ciclo finalizado com {consecutive_errors} erro(s) consecutivo(s).")
