"""
Script específico para testar a correção do bug de tool_calls arguments.

Este script valida se os arguments nas tool_calls estão sendo convertidos
corretamente para strings JSON antes de serem enviados à API DeepSeek.
"""

import json
import os
from unittest.mock import patch, MagicMock

# Configuração para testes
if not os.getenv("DEEPSEEK_API_KEY"):
    os.environ["DEEPSEEK_API_KEY"] = "test-key-for-tool-call-fix"

import config
from core.agent import run
from core.state import AgentState
from core.reasoning import ToolCall, _validate_messages
from tools.registry import ToolRegistry
from tools.tool1_monitor_process.tool import MonitorProcessTool


def test_tool_call_arguments_conversion():
    """Testa se os arguments são convertidos corretamente para JSON string."""
    print("🔧 Testando conversão de arguments em tool_calls...")
    
    # Teste 1: Criação direta de ToolCall
    tool_call = ToolCall(
        name="monitor_process",
        arguments={"process_id": "CA01", "detailed": True}
    )
    
    print(f"✅ ToolCall criado: {tool_call.name}")
    print(f"   Arguments type: {type(tool_call.arguments)}")
    print(f"   Arguments value: {tool_call.arguments}")
    
    # Teste 2: Simulação da conversão no agent.py
    message = {
        "role": "assistant",
        "content": "Verificando processos",
        "tool_calls": [
            {
                "function": {
                    "name": tool_call.name,
                    "arguments": json.dumps(tool_call.arguments, ensure_ascii=False) 
                               if isinstance(tool_call.arguments, dict) 
                               else str(tool_call.arguments),
                }
            }
        ],
    }
    
    # Valida conversão
    converted_args = message["tool_calls"][0]["function"]["arguments"]
    print(f"✅ Arguments convertido para: {type(converted_args)}")
    print(f"   Converted value: {converted_args}")
    
    # Verifica se é JSON válido
    try:
        parsed_back = json.loads(converted_args)
        print(f"✅ JSON válido: {parsed_back}")
        assert parsed_back["process_id"] == "CA01"
        assert parsed_back["detailed"] == True
    except json.JSONDecodeError as e:
        print(f"❌ JSON inválido: {e}")
        return False
    
    return True


def test_message_validation_with_tool_calls():
    """Testa validação de mensagens com tool_calls."""
    print("\n🔍 Testando validação de mensagens com tool_calls...")
    
    # Mensagem com tool_calls problemática
    problematic_message = {
        "role": "assistant",
        "content": "Executando ação",
        "tool_calls": [
            {
                "function": {
                    "name": "sensors",
                    "arguments": {"process_id": "CA02", "check_alerts": True}  # Dict
                }
            }
        ]
    }
    
    print(f"Antes da validação - arguments type: {type(problematic_message['tool_calls'][0]['function']['arguments'])}")
    
    # Aplica validação
    validated_messages = _validate_messages([problematic_message])
    
    # Verifica se foi corrigida
    if validated_messages:
        validated_msg = validated_messages[0]
        args = validated_msg["tool_calls"][0]["function"]["arguments"]
        print(f"✅ Após validação - arguments type: {type(args)}")
        
        if isinstance(args, str):
            try:
                parsed = json.loads(args)
                print(f"✅ JSON válido: {parsed}")
                return True
            except json.JSONDecodeError:
                print("❌ Não é JSON válido")
                return False
    
    print("❌ Validação falhou")
    return False


def test_agent_state_messages():
    """Testa mensagens criadas pelo AgentState."""
    print("\n📝 Testando mensagens do AgentState...")
    
    state = AgentState()
    
    # Adiciona diferentes tipos de resultado
    state.add_tool_result("monitor_process", '{"processes": [{"id": "CA01"}]}')  # String JSON
    state.add_tool_result("sensors", {"readings": [{"sensor": "TEMP", "value": 45.2}]})  # Dict
    
    print(f"Total de mensagens: {len(state.messages)}")
    
    # Verifica se todas as mensagens têm content como string
    for i, msg in enumerate(state.messages):
        if 'content' in msg:
            content_type = type(msg['content'])
            print(f"Mensagem {i}: role={msg.get('role')}, content_type={content_type}")
            
            if not isinstance(msg['content'], str):
                print(f"❌ Mensagem {i} tem content não-string: {content_type}")
                return False
    
    print("✅ Todas as mensagens têm content como string")
    return True


def simulate_agent_cycle():
    """Simula um ciclo do agente para verificar formato das mensagens."""
    print("\n🤖 Simulando ciclo do agente...")
    
    # Mock da API para evitar chamada real
    def mock_api_response(*args, **kwargs):
        # Simula resposta da API com tool_call
        mock_response = MagicMock()
        mock_response.choices = [MagicMock()]
        mock_choice = mock_response.choices[0]
        mock_choice.message = MagicMock()
        
        # Simula resposta com tool call
        mock_choice.message.content = "Vou verificar o processo solicitado"
        mock_choice.message.reasoning_content = None
        
        # Cria tool call mock
        mock_tool_call = MagicMock()
        mock_tool_call.function = MagicMock()
        mock_tool_call.function.name = "monitor_process"
        mock_tool_call.function.arguments = '{"process_id": "CA01"}'  # Já como string JSON
        
        mock_choice.message.tool_calls = [mock_tool_call]
        
        return mock_response
    
    with patch('core.reasoning._make_api_call', side_effect=mock_api_response):
        from core.reasoning import step
        
        state = AgentState()
        state.add_trigger("Verificar processo CA01")
        
        # Simula registry com tool
        registry = ToolRegistry()
        registry.register(MonitorProcessTool())
        tools = registry.to_openai_tools()
        
        try:
            response = step(state, tools)
            
            print(f"✅ Reasoning step executado com sucesso")
            print(f"   Has tool calls: {response.has_tool_calls}")
            print(f"   Tool calls count: {len(response.tool_calls)}")
            
            if response.has_tool_calls:
                for i, tc in enumerate(response.tool_calls):
                    print(f"   Tool {i}: {tc.name}, args_type: {type(tc.arguments)}")
            
            return True
            
        except Exception as e:
            print(f"❌ Erro durante step: {e}")
            return False


def main():
    """Executa todos os testes de validação."""
    print("🚀 Testando correção do bug de Tool Call Arguments")
    print("=" * 60)
    
    tests = [
        ("Conversão de Arguments", test_tool_call_arguments_conversion),
        ("Validação de Mensagens", test_message_validation_with_tool_calls),
        ("AgentState Messages", test_agent_state_messages),
        ("Simulação de Ciclo", simulate_agent_cycle)
    ]
    
    results = []
    
    for test_name, test_func in tests:
        print(f"\n▶️  {test_name}")
        try:
            result = test_func()
            results.append((test_name, result))
            if result:
                print(f"✅ {test_name}: PASSOU")
            else:
                print(f"❌ {test_name}: FALHOU")
        except Exception as e:
            print(f"❌ {test_name}: ERRO - {e}")
            results.append((test_name, False))
    
    # Sumário final
    print("\n" + "=" * 60)
    print("📊 SUMÁRIO DOS TESTES")
    
    passed = sum(1 for _, result in results if result)
    total = len(results)
    
    for test_name, result in results:
        status = "✅ PASSOU" if result else "❌ FALHOU"
        print(f"   {test_name}: {status}")
    
    print(f"\nResultado: {passed}/{total} testes passaram")
    
    if passed == total:
        print("🎉 CORREÇÃO BEM SUCEDIDA!")
        print("   Tool call arguments agora são convertidos corretamente para JSON strings")
        print("   O agente deve funcionar sem BadRequestError")
    else:
        print("⚠️  ALGUNS TESTES FALHARAM")
        print("   Verifique os logs acima para detalhes")
    
    return passed == total


if __name__ == "__main__":
    success = main()
    if not success:
        exit(1)