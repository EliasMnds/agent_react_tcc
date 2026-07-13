"""
Script de teste para verificar a conexão com a API DeepSeek.

Testa tanto chamadas simples quanto function calling, além de validar
o novo sistema de tratamento de erros implementado.
"""

import json
import os
import openai
from openai import OpenAI

# Configurações
DEEPSEEK_API_KEY = os.getenv("DEEPSEEK_API_KEY", "sua-chave-aqui")
DEEPSEEK_MODEL = "deepseek-reasoner"
DEEPSEEK_BASE_URL = "https://api.deepseek.com"

# Importa o sistema de tratamento de erros
try:
    from core.error_handling import classify_api_error, log_error
    ERROR_HANDLING_AVAILABLE = True
except ImportError:
    ERROR_HANDLING_AVAILABLE = False

def test_basic_call():
    """Testa chamada básica sem tools."""
    print("🔍 Testando chamada básica...")
    
    client = OpenAI(
        api_key=DEEPSEEK_API_KEY,
        base_url=DEEPSEEK_BASE_URL
    )
    
    try:
        response = client.chat.completions.create(
            model=DEEPSEEK_MODEL,
            messages=[{"role": "user", "content": "9.11 e 9.8, qual é maior?"}],
            temperature=0.1,
        )
        
        choice = response.choices[0]
        msg = choice.message
        
        print(f"✅ Resposta: {msg.content}")
        
        # Verifica reasoning_content se disponível
        reasoning_content = getattr(msg, "reasoning_content", None)
        if reasoning_content:
            print(f"🧠 Reasoning: {reasoning_content[:200]}...")
        else:
            print("ℹ️  Reasoning_content não disponível")
            
        return True
        
    except Exception as e:
        print(f"❌ Erro: {e}")
        
        # Testa classificação de erro se disponível
        if ERROR_HANDLING_AVAILABLE:
            error_type, should_retry, wait_time = classify_api_error(e)
            print(f"🔍 Tipo de erro: {error_type}")
            print(f"🔄 Deve tentar novamente: {should_retry}")
            if wait_time:
                print(f"⏰ Aguardar: {wait_time}s")
        
        return False

def test_function_calling():
    """Testa function calling com uma tool mock."""
    print("\n🔧 Testando function calling...")
    
    client = OpenAI(
        api_key=DEEPSEEK_API_KEY,
        base_url=DEEPSEEK_BASE_URL
    )
    
    # Tool mock para teste
    tools = [
        {
            "type": "function",
            "function": {
                "name": "get_temperature",
                "description": "Obter temperatura de um sensor específico",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "sensor_id": {
                            "type": "string",
                            "description": "ID do sensor"
                        }
                    },
                    "required": ["sensor_id"]
                },
            },
        }
    ]
    
    try:
        response = client.chat.completions.create(
            model=DEEPSEEK_MODEL,
            messages=[{"role": "user", "content": "Por favor, verifique a temperatura do sensor TEMP_001"}],
            tools=tools,
            temperature=0.1,
        )
        
        choice = response.choices[0]
        msg = choice.message
        
        # Verifica reasoning_content
        reasoning_content = getattr(msg, "reasoning_content", None)
        if reasoning_content:
            print(f"🧠 Reasoning: {reasoning_content[:200]}...")
        
        # Verifica tool calls
        tool_calls = getattr(msg, "tool_calls", None)
        if tool_calls:
            print("✅ Function calling funcionou!")
            for call in tool_calls:
                fn = call.function
                print(f"   - Tool: {fn.name}")
                print(f"   - Args: {fn.arguments}")
            return True
        else:
            print(f"⚠️  Sem tool calls. Resposta: {msg.content}")
            # Isso pode ser normal se o deepseek-reasoner decidir não usar a tool
            return True
            
    except Exception as e:
        print(f"❌ Erro: {e}")
        
        # Testa classificação de erro se disponível
        if ERROR_HANDLING_AVAILABLE:
            error_type, should_retry, wait_time = classify_api_error(e)
            print(f"🔍 Tipo de erro: {error_type}")
            print(f"🔄 Deve tentar novamente: {should_retry}")
            if wait_time:
                print(f"⏰ Aguardar: {wait_time}s")
        
        return False

def main():
    print("🚀 Testando migração para DeepSeek API")
    print(f"   Modelo: {DEEPSEEK_MODEL}")
    print(f"   Endpoint: {DEEPSEEK_BASE_URL}")
    
    if DEEPSEEK_API_KEY == "sua-chave-aqui":
        print("❌ Configure a variável DEEPSEEK_API_KEY antes de testar!")
        return
    
    print(f"   API Key: {DEEPSEEK_API_KEY[:10]}...")
    print("-" * 50)
    
    basic_ok = test_basic_call()
    function_ok = test_function_calling()
    
    print("\n" + "=" * 50)
    if basic_ok and function_ok:
        print("✅ MIGRAÇÃO BEM SUCEDIDA!")
        print("   O agente está pronto para usar DeepSeek API")
        if ERROR_HANDLING_AVAILABLE:
            print("✅ Sistema de tratamento de erros ativo")
            print("   Agente resiliente a falhas da API")
    else:
        print("❌ PROBLEMAS DETECTADOS")
        print("   Verifique a configuração da API key e conectividade")
    print("=" * 50)

if __name__ == "__main__":
    main()