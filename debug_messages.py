"""
Script de debug para inspecionar formato de mensagens em detalhes.

Use este script para investigar problemas de formato antes de enviar
para a API DeepSeek.
"""

import json
import os
import sys
from typing import Any

# Importa módulos do agente
import config
from core.state import AgentState
from core.reasoning import _validate_messages
from tools.registry import ToolRegistry
from tools.tool1_monitor_process.tool import MonitorProcessTool
from tools.tool2_sensors.tool import SensorsTool
from tools.tool3_manual_rag.tool import ConsultManualTool
from tools.tool4_user_io.tool import AskUserTool, NotifyUserTool


def inspect_message_format(msg: dict, index: int) -> None:
    """Inspeciona formato de uma mensagem individual."""
    print(f"\n--- Mensagem {index} ---")
    print(f"Role: {msg.get('role', 'MISSING')}")
    
    content = msg.get('content')
    print(f"Content Type: {type(content)}")
    print(f"Content Valid: {isinstance(content, str)}")
    
    if isinstance(content, str):
        print(f"Content Length: {len(content)} chars")
        print(f"Content Preview: {content[:100]}{'...' if len(content) > 100 else ''}")
    else:
        print(f"Content Value: {content}")
        try:
            json_str = json.dumps(content, ensure_ascii=False)
            print(f"JSON Conversion: OK ({len(json_str)} chars)")
        except Exception as e:
            print(f"JSON Conversion: FAILED - {e}")
    
    # Outros campos
    for key, value in msg.items():
        if key not in ['role', 'content']:
            print(f"{key}: {value} ({type(value)})")


def simulate_tool_execution() -> None:
    """Simula execução de tool para testar formato de resultado."""
    print("🔧 Simulando execução de tools...")
    
    registry = ToolRegistry()
    registry.register(MonitorProcessTool())
    registry.register(SensorsTool())
    registry.register(ConsultManualTool())
    registry.register(NotifyUserTool())
    registry.register(AskUserTool())
    
    # Testa dispatch de cada tool
    test_cases = [
        ("monitor_process", {}),
        ("sensors", {"process_id": "CA01"}),
        ("consult_manual", {"query": "teste"}),
        ("notify_user", {"message": "teste", "alert_level": "info"}),
        ("ask_user", {"question": "teste?"})
    ]
    
    for tool_name, args in test_cases:
        print(f"\n--- Testando {tool_name} ---")
        try:
            result = registry.dispatch(tool_name, args)
            print(f"Result Type: {type(result)}")
            print(f"Result Length: {len(result) if isinstance(result, str) else 'N/A'}")
            print(f"Result Preview: {result[:200]}{'...' if len(str(result)) > 200 else ''}")
            
            # Testa parsing JSON
            try:
                parsed = json.loads(result)
                print("JSON Parse: OK")
            except Exception as e:
                print(f"JSON Parse: FAILED - {e}")
                
        except Exception as e:
            print(f"Tool Execution Failed: {e}")


def test_state_messages() -> None:
    """Testa criação e formato das mensagens no AgentState."""
    print("📝 Testando formato das mensagens no estado...")
    
    state = AgentState()
    print(f"Initial messages: {len(state.messages)}")
    
    # Adiciona diferentes tipos de mensagem
    state.add_trigger("Teste de trigger do usuário")
    print(f"After trigger: {len(state.messages)}")
    
    # Simula resultado de tool como string
    state.add_tool_result("test_tool", '{"status": "ok", "data": "string_result"}')
    print(f"After string result: {len(state.messages)}")
    
    # Simula resultado de tool como dict (caso problemático)
    state.add_tool_result("problematic_tool", {"status": "error", "details": {"code": 500, "message": "Falha interna"}})
    print(f"After dict result: {len(state.messages)}")
    
    state.add_assistant("Resposta final do assistente")
    print(f"Final messages: {len(state.messages)}")
    
    # Inspeciona cada mensagem
    for i, msg in enumerate(state.messages):
        inspect_message_format(msg, i)
    
    # Testa validação
    print("\n🔍 Testando validação...")
    validated = _validate_messages(state.messages)
    print(f"Messages before validation: {len(state.messages)}")
    print(f"Messages after validation: {len(validated)}")
    
    # Verifica se todas são válidas
    all_valid = all(isinstance(msg.get('content'), str) for msg in validated if 'content' in msg)
    print(f"All messages valid: {all_valid}")


def debug_specific_error() -> None:
    """Debug específico baseado no erro reportado."""
    print("🐛 Debugging erro específico: messages[2]: invalid type: map, expected a string")
    
    # Recria cenário que causou o erro
    state = AgentState()
    state.add_trigger("Novo ciclo de monitoramento autônomo iniciado. Verifique o estado dos processos e sensores.")
    
    # Simula primeira tool call - monitor_process
    registry = ToolRegistry()
    registry.register(MonitorProcessTool())
    
    try:
        result = registry.dispatch("monitor_process", {})
        print(f"Monitor process result type: {type(result)}")
        
        # Adiciona resultado ao estado
        state.add_tool_result("monitor_process", result)
        
        print(f"Message count: {len(state.messages)}")
        print(f"Message at index 2 (if exists): {state.messages[2] if len(state.messages) > 2 else 'NOT FOUND'}")
        
        # Inspeciona mensagens
        for i, msg in enumerate(state.messages):
            if i >= 2:  # Foca na mensagem problemática
                inspect_message_format(msg, i)
                
    except Exception as e:
        print(f"Error during simulation: {e}")


def main():
    """Função principal de debug."""
    print("🔍 DEBUG MODE - Message Format Inspector")
    print("=" * 50)
    
    # Configura ambiente
    if not os.getenv("DEEPSEEK_API_KEY"):
        os.environ["DEEPSEEK_API_KEY"] = "debug-key"
    
    if len(sys.argv) > 1:
        mode = sys.argv[1]
        
        if mode == "state":
            test_state_messages()
        elif mode == "tools":
            simulate_tool_execution()
        elif mode == "error":
            debug_specific_error()
        else:
            print(f"Modo desconhecido: {mode}")
            print("Modos disponíveis: state, tools, error")
    else:
        # Executa todos os testes
        test_state_messages()
        print("\n" + "="*50 + "\n")
        simulate_tool_execution()
        print("\n" + "="*50 + "\n")
        debug_specific_error()
    
    print("\n🎯 Debug concluído. Verifique os logs acima para identificar problemas de formato.")


if __name__ == "__main__":
    main()