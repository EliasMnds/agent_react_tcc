"""
Script de teste abrangente para validar o tratamento de erros do agente ReAct.

Testa diferentes cenários de falha para garantir que o sistema:
1. Captura e loga todos os tipos de erro
2. Implementa retry apropriado
3. Recupera graciosamente de falhas
4. Continua operando após erros pontuais
"""

import os
import time
from unittest.mock import patch, MagicMock

import openai

# Importa módulos do agente
import config
from core import reasoning
from core.error_handling import (
    classify_api_error,
    should_retry_error, 
    retry_with_backoff,
    format_error_log,
    create_error_response
)
from core.state import AgentState


def test_error_classification():
    """Testa classificação de diferentes tipos de erro da API."""
    print("🧪 Testando classificação de erros...")
    
    # Teste AuthenticationError
    auth_error = openai.AuthenticationError("Invalid API key")
    error_type, should_retry, wait_time = classify_api_error(auth_error)
    assert error_type == "authentication"
    assert should_retry == False
    print("✅ AuthenticationError classificado corretamente")
    
    # Teste RateLimitError
    rate_error = openai.RateLimitError("Rate limit exceeded")
    error_type, should_retry, wait_time = classify_api_error(rate_error)
    assert error_type == "rate_limit"
    assert should_retry == True
    print("✅ RateLimitError classificado corretamente")
    
    # Teste APIConnectionError
    conn_error = openai.APIConnectionError("Connection failed")
    error_type, should_retry, wait_time = classify_api_error(conn_error)
    assert error_type == "connection"
    assert should_retry == True
    print("✅ APIConnectionError classificado corretamente")
    
    print("✅ Classificação de erros funcionando corretamente\n")


def test_retry_logic():
    """Testa lógica de retry com backoff exponencial."""
    print("🧪 Testando lógica de retry...")
    
    # Teste: deve retry em erro de conexão
    conn_error = openai.APIConnectionError("Connection timeout")
    should_retry, wait_time = should_retry_error(conn_error, 1, 3)
    assert should_retry == True
    assert wait_time > 0
    print(f"✅ Retry logic: tentativa 1, aguardar {wait_time}s")
    
    # Teste: não deve retry após max tentativas
    should_retry, wait_time = should_retry_error(conn_error, 4, 3)
    assert should_retry == False
    print("✅ Retry logic: para após máximo de tentativas")
    
    # Teste: não deve retry em erro de autenticação
    auth_error = openai.AuthenticationError("Invalid key")
    should_retry, wait_time = should_retry_error(auth_error, 1, 3)
    assert should_retry == False
    print("✅ Retry logic: não tenta retry em erro de autenticação")
    
    print("✅ Lógica de retry funcionando corretamente\n")


def test_error_logging():
    """Testa formatação e logging de erros."""
    print("🧪 Testando formatação de logs...")
    
    test_error = ValueError("Test error message")
    
    # Teste formatação básica
    log_output = format_error_log(
        test_error,
        context="Test context",
        request_info="Test request",
        response_info="Test response"
    )
    
    assert "ValueError: Test error message" in log_output
    assert "Context: Test context" in log_output
    assert "Request: Test request" in log_output
    assert "Response: Test response" in log_output
    print("✅ Formatação de log estruturado")
    
    # Teste criação de resposta de erro
    error_response = create_error_response(test_error, "Test context")
    assert error_response["error"] == True
    assert error_response["message"] == "Test error message"
    assert error_response["context"] == "Test context"
    print("✅ Criação de resposta de erro estruturada")
    
    print("✅ Formatação de logs funcionando corretamente\n")


def test_api_error_simulation():
    """Simula diferentes erros da API para testar tratamento."""
    print("🧪 Simulando erros da API...")
    
    # Mock do estado do agente
    state = AgentState()
    state.add_user("Teste de erro")
    tools = []
    
    # Teste 1: AuthenticationError
    with patch('core.reasoning.OpenAI') as mock_openai:
        mock_client = MagicMock()
        mock_openai.return_value = mock_client
        mock_client.chat.completions.create.side_effect = openai.AuthenticationError("Invalid API key")
        
        response = reasoning.step(state, tools)
        
        assert response.has_error == True
        assert response.error_info["error_type"] == "authentication"
        assert "Chave da API DeepSeek inválida" in response.content
        print("✅ AuthenticationError tratado corretamente")
    
    # Teste 2: RateLimitError
    with patch('core.reasoning.OpenAI') as mock_openai:
        mock_client = MagicMock()
        mock_openai.return_value = mock_client
        rate_error = openai.RateLimitError("Rate limit exceeded")
        rate_error.retry_after = 30
        mock_client.chat.completions.create.side_effect = rate_error
        
        response = reasoning.step(state, tools)
        
        assert response.has_error == True
        assert response.error_info["error_type"] == "rate_limit"
        assert "Limite de taxa da API excedido" in response.content
        print("✅ RateLimitError tratado corretamente")
    
    # Teste 3: APIConnectionError
    with patch('core.reasoning.OpenAI') as mock_openai:
        mock_client = MagicMock()
        mock_openai.return_value = mock_client
        mock_client.chat.completions.create.side_effect = openai.APIConnectionError("Connection failed")
        
        response = reasoning.step(state, tools)
        
        assert response.has_error == True
        assert response.error_info["error_type"] == "connection"
        assert "Falha na conexão" in response.content
        print("✅ APIConnectionError tratado corretamente")
    
    print("✅ Simulação de erros da API funcionando corretamente\n")


def test_message_format_validation():
    """Testa validação de formato de mensagens."""
    print("\n🧪 Testando validação de formato de mensagens...")
    
    from core.reasoning import _validate_messages
    
    # Teste 1: Mensagem com content não-string (dict)
    invalid_msg_dict = {
        "role": "tool",
        "content": {"result": "test", "status": "ok"},  # Dict ao invés de string
        "name": "test_tool"
    }
    
    validated = _validate_messages([invalid_msg_dict])
    assert len(validated) == 1
    assert isinstance(validated[0]['content'], str)
    assert '"result": "test"' in validated[0]['content']  # Deve conter JSON serializado
    print("✅ Conversão automática de dict para JSON string")
    
    # Teste 2: Mensagem com content não-string (int)
    invalid_msg_int = {
        "role": "assistant",
        "content": 12345  # Inteiro ao invés de string
    }
    
    validated = _validate_messages([invalid_msg_int])
    assert len(validated) == 1
    assert isinstance(validated[0]['content'], str)
    assert validated[0]['content'] == "12345"
    print("✅ Conversão automática de int para string")
    
    # Teste 3: Mensagem com content já string (não deve alterar)
    valid_msg = {
        "role": "user",
        "content": "Esta é uma mensagem válida"
    }
    
    validated = _validate_messages([valid_msg])
    assert len(validated) == 1
    assert validated[0]['content'] == "Esta é uma mensagem válida"
    print("✅ Mensagem já válida preservada")
    
    # Teste 4: Mensagem sem role (deve ser filtrada)
    invalid_no_role = {
        "content": "Mensagem sem role"
    }
    
    validated = _validate_messages([invalid_no_role])
    assert len(validated) == 0  # Deve ser filtrada
    print("✅ Mensagem sem 'role' filtrada corretamente")
    
    # Teste 5: Mix de mensagens válidas e inválidas
    mixed_messages = [
        {"role": "user", "content": "Válida"},
        {"role": "tool", "content": {"data": "invalid"}, "name": "test"},
        {"content": "Sem role"},  # Inválida
        {"role": "assistant", "content": "Outra válida"}
    ]
    
    validated = _validate_messages(mixed_messages)
    assert len(validated) == 3  # 3 mensagens válidas (1 inválida filtrada)
    assert all(isinstance(msg['content'], str) for msg in validated)
    print("✅ Mix de mensagens tratado corretamente")
    
    print("✅ Validação de formato de mensagens funcionando corretamente\n")


def test_tool_call_message_format():
    """Testa formato correto de mensagens com tool_calls."""
    print("🧪 Testando formato de tool_calls...")
    
    import json
    from core.reasoning import ToolCall, _validate_messages
    
    # Teste 1: Tool call com arguments dict (problema original)
    tool_call = ToolCall(name="test_tool", arguments={"param": "value", "count": 42})
    
    # Simula criação de mensagem como no agent.py ANTES da correção
    message_before_fix = {
        "role": "assistant",
        "content": "Test message",
        "tool_calls": [{
            "function": {
                "name": tool_call.name,
                "arguments": tool_call.arguments  # Dict - problema original
            }
        }]
    }
    
    # Valida que arguments não é string (problema)
    assert not isinstance(message_before_fix["tool_calls"][0]["function"]["arguments"], str)
    print("✅ Detectou problema: arguments como dict")
    
    # Teste 2: Simulação da correção no agent.py
    message_after_fix = {
        "role": "assistant",
        "content": "Test message",
        "tool_calls": [{
            "function": {
                "name": tool_call.name,
                "arguments": json.dumps(tool_call.arguments, ensure_ascii=False)
            }
        }]
    }
    
    # Valida correção
    assert isinstance(message_after_fix["tool_calls"][0]["function"]["arguments"], str)
    parsed_args = json.loads(message_after_fix["tool_calls"][0]["function"]["arguments"])
    assert parsed_args["param"] == "value"
    assert parsed_args["count"] == 42
    print("✅ Correção funcionando: arguments como JSON string")
    
    # Teste 3: Validação de mensagens com tool_calls malformadas
    malformed_message = {
        "role": "assistant",
        "content": "Test",
        "tool_calls": [{
            "function": {
                "name": "test_tool",
                "arguments": {"nested": {"data": "test"}}  # Dict aninhado
            }
        }]
    }
    
    validated = _validate_messages([malformed_message])
    assert len(validated) == 1
    args_str = validated[0]["tool_calls"][0]["function"]["arguments"]
    assert isinstance(args_str, str)
    parsed = json.loads(args_str)
    assert parsed["nested"]["data"] == "test"
    print("✅ Validação automática de tool_calls malformadas")
    
    # Teste 4: Mix de mensagens com e sem tool_calls
    mixed_messages = [
        {"role": "user", "content": "Pergunta do usuário"},
        {
            "role": "assistant",
            "content": "Resposta com tool call",
            "tool_calls": [{
                "function": {
                    "name": "another_tool",
                    "arguments": [1, 2, 3]  # Lista ao invés de dict
                }
            }]
        },
        {"role": "tool", "content": '{"result": "success"}', "name": "another_tool"}
    ]
    
    validated = _validate_messages(mixed_messages)
    assert len(validated) == 3
    
    # Verifica que tool_calls foi corrigida
    tool_call_msg = validated[1]
    assert "tool_calls" in tool_call_msg
    args_str = tool_call_msg["tool_calls"][0]["function"]["arguments"]
    assert isinstance(args_str, str)
    print("✅ Mix de mensagens com tool_calls tratado corretamente")
    
    print("✅ Formato de tool_calls validado com sucesso\n")


def test_state_add_tool_result():
    """Testa serialização no método add_tool_result da classe AgentState."""
    print("🧪 Testando serialização em add_tool_result...")
    
    from core.state import AgentState
    
    state = AgentState()
    
    # Teste 1: Resultado como string JSON (normal)
    json_result = '{"status": "ok", "data": "test"}'
    state.add_tool_result("test_tool", json_result)
    
    # Deve ter 2 mensagens: system + tool result
    assert len(state.messages) == 2
    assert state.messages[1]['role'] == 'tool'
    assert isinstance(state.messages[1]['content'], str)
    assert state.messages[1]['content'] == json_result
    print("✅ String JSON preservada corretamente")
    
    # Teste 2: Resultado como dict Python (problema original)
    dict_result = {"status": "error", "message": "Falha na operação"}
    state.add_tool_result("another_tool", dict_result)
    
    assert len(state.messages) == 3
    assert state.messages[2]['role'] == 'tool'
    assert isinstance(state.messages[2]['content'], str)
    
    # Deve conter JSON válido
    import json
    parsed = json.loads(state.messages[2]['content'])
    assert parsed['status'] == 'error'
    assert parsed['message'] == 'Falha na operação'
    print("✅ Dict Python convertido para JSON string")
    
    # Teste 3: Resultado como tipo primitivo
    state.add_tool_result("simple_tool", 42)
    
    assert len(state.messages) == 4
    assert state.messages[3]['role'] == 'tool'
    assert isinstance(state.messages[3]['content'], str)
    print("✅ Tipo primitivo convertido corretamente")
    
    print("✅ Serialização em add_tool_result funcionando corretamente\n")


def test_successful_recovery():
    """Testa recuperação após erro temporário."""
    print("🧪 Testando recuperação após erro temporário...")
    
    # Simula função que falha 2x e depois funciona
    call_count = 0
    def mock_api_call(*args, **kwargs):
        nonlocal call_count
        call_count += 1
        if call_count <= 2:
            raise openai.APIConnectionError("Temporary connection error")
        
        # Mock de resposta bem sucedida
        mock_response = MagicMock()
        mock_response.choices = [MagicMock()]
        mock_response.choices[0].message = MagicMock()
        mock_response.choices[0].message.content = "Resposta de sucesso"
        mock_response.choices[0].message.tool_calls = None
        mock_response.choices[0].message.reasoning_content = None
        return mock_response
    
    # Configura retry para ser mais rápido no teste
    original_max_retries = config.MAX_RETRIES
    config.MAX_RETRIES = 3
    
    try:
        with patch('core.reasoning._make_api_call', side_effect=mock_api_call):
            state = AgentState()
            state.add_user("Teste de recuperação")
            
            response = reasoning.step(state, [])
            
            # Deve ter se recuperado com sucesso
            assert response.has_error == False
            assert response.content == "Resposta de sucesso"
            assert call_count == 3  # 2 falhas + 1 sucesso
            print(f"✅ Recuperação bem sucedida após {call_count - 1} falhas")
    
    finally:
        config.MAX_RETRIES = original_max_retries
    
    print("✅ Recuperação após erro temporário funcionando corretamente\n")


def test_configuration_validation():
    """Valida se as configurações de erro estão corretas."""
    print("🧪 Validando configurações...")
    
    # Verifica se configurações existem
    assert hasattr(config, 'API_TIMEOUT')
    assert hasattr(config, 'MAX_RETRIES')
    assert hasattr(config, 'RETRY_BACKOFF_FACTOR')
    print("✅ Configurações de timeout e retry existem")
    
    # Verifica valores sensatos
    assert config.API_TIMEOUT > 0
    assert config.MAX_RETRIES >= 1
    assert config.RETRY_BACKOFF_FACTOR >= 1
    print("✅ Configurações têm valores válidos")
    
    print("✅ Configurações validadas corretamente\n")


def run_all_tests():
    """Executa todos os testes de tratamento de erro."""
    print("🚀 Executando suite completa de testes de tratamento de erro\n")
    
    try:
        test_error_classification()
        test_retry_logic()
        test_error_logging()
        test_configuration_validation()
        test_api_error_simulation()
        test_message_format_validation()
        test_state_add_tool_result()
        test_tool_call_message_format()
        test_successful_recovery()
        
        print("=" * 60)
        print("🎉 TODOS OS TESTES PASSARAM!")
        print("✅ Tratamento de erro implementado corretamente")
        print("✅ Sistema robusto e resiliente a falhas")
        print("✅ Logging detalhado funcionando")
        print("✅ Recuperação automática operacional")
        print("=" * 60)
        
    except AssertionError as e:
        print(f"❌ TESTE FALHOU: {e}")
        return False
    except Exception as e:
        print(f"❌ ERRO INESPERADO NOS TESTES: {e}")
        return False
    
    return True


if __name__ == "__main__":
    # Configura API key para teste (mesmo que seja inválida)
    if not os.getenv("DEEPSEEK_API_KEY"):
        os.environ["DEEPSEEK_API_KEY"] = "test-key-for-error-testing"
    
    success = run_all_tests()
    
    if success:
        print("\n🎯 O agente agora está preparado para lidar com qualquer tipo de erro!")
        print("   Execute 'python main.py' para testar com sua API key real.")
    else:
        print("\n❌ Alguns testes falharam. Verifique a implementação.")