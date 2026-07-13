# Correção do Bug de Formato de Mensagens

Este documento detalha as correções implementadas para resolver o `BadRequestError` da API DeepSeek causado por formato incorreto de mensagens.

## Problema Original

**Erro capturado:**
```
BadRequestError: messages[2]: invalid type: map, expected a string at line 1 column 2185
```

**Causa raiz:** O campo `content` de algumas mensagens continha objetos Python (dict) ao invés de strings JSON, violando o formato esperado pela API OpenAI/DeepSeek.

## Correções Implementadas

### 1. Serialização Segura no State - `core/state.py`

**Antes:**
```python
def add_tool_result(self, tool_name: str, result_json: str) -> None:
    self.messages.append({"role": "tool", "content": result_json, "name": tool_name})
```

**Depois:**
```python
def add_tool_result(self, tool_name: str, result_json: str | dict) -> None:
    # Garante que content seja sempre string para compatibilidade com API
    if isinstance(result_json, dict):
        content = json.dumps(result_json, ensure_ascii=False)
    elif isinstance(result_json, str):
        content = result_json
    else:
        content = json.dumps(str(result_json), ensure_ascii=False)
    
    self.messages.append({
        "role": "tool", 
        "content": content, 
        "name": tool_name
    })
```

**Benefício:** Previne o problema na origem, garantindo que todos os resultados de tools sejam strings.

### 2. Validação de Mensagens - `core/reasoning.py`

**Nova função adicionada:**
```python
def _validate_messages(messages: list[dict]) -> list[dict]:
    """Valida e sanitiza mensagens antes de enviar para API."""
    validated = []
    for i, msg in enumerate(messages):
        validated_msg = msg.copy()
        
        if 'content' in validated_msg:
            content = validated_msg['content']
            if not isinstance(content, str):
                try:
                    validated_msg['content'] = json.dumps(content, ensure_ascii=False)
                except (TypeError, ValueError):
                    validated_msg['content'] = str(content)
        
        if 'role' not in validated_msg:
            continue  # Filtra mensagens inválidas
            
        validated.append(validated_msg)
    
    return validated
```

**Benefício:** Camada adicional de proteção que sanitiza todas as mensagens antes da API call.

### 3. Logs de Debug Detalhados

**Logs adicionados:**
```python
if config.VERBOSE:
    print(f"[DEBUG     ] Sending {len(filtered_messages)} messages to API")
    for i, msg in enumerate(filtered_messages):
        role = msg.get('role', 'unknown')
        content_preview = str(msg.get('content', ''))[:100]
        print(f"[DEBUG     ] Message {i}: [{role}] {content_preview}...")
```

**Benefício:** Visibilidade completa das mensagens sendo enviadas, facilitando debug de futuros problemas.

### 4. Tratamento Específico de BadRequestError

**Melhoria no tratamento:**
```python
except openai.BadRequestError as e:
    error_msg = str(e)
    
    if "invalid type: map, expected a string" in error_msg:
        context = "Message format validation failed - non-string content detected"
        
        # Log detalhado para debug
        if config.VERBOSE:
            for i, msg in enumerate(filtered_messages):
                content = msg.get('content')
                if not isinstance(content, str):
                    print(f"[DEBUG] Invalid message {i}: content_type={type(content)}")
```

**Benefício:** Diagnóstico específico e logs detalhados para identificar rapidamente problemas de formato.

## Arquivos Criados/Modificados

### Modificados
- `core/state.py` - Serialização segura em `add_tool_result()`
- `core/reasoning.py` - Validação de mensagens e logs de debug
- `test_error_handling.py` - Testes específicos para validação de mensagens

### Criados
- `debug_messages.py` - Script de debug interativo para inspecionar formato de mensagens
- `MESSAGE_FORMAT_FIX_README.md` - Esta documentação

## Sistema de Proteção Multicamadas

```
┌─────────────────────────────────────┐
│         API DeepSeek                │ ← Formato correto garantido
└─────────────────────────────────────┘
                  ↑
┌─────────────────────────────────────┐
│    Validação de Mensagens           │ ← Última verificação
│    _validate_messages()             │
└─────────────────────────────────────┘
                  ↑
┌─────────────────────────────────────┐
│    Logs de Debug                    │ ← Visibilidade completa
│    (quando VERBOSE=True)            │
└─────────────────────────────────────┘
                  ↑
┌─────────────────────────────────────┐
│    Serialização no State           │ ← Prevenção na origem
│    add_tool_result()                │
└─────────────────────────────────────┘
```

## Testes Implementados

### 1. Suite de Testes Automáticos
```bash
python test_error_handling.py
```
- Testa conversão automática de dict para JSON string
- Valida preservação de strings já válidas
- Verifica filtragem de mensagens sem 'role'
- Testa mix de mensagens válidas e inválidas

### 2. Debug Interativo
```bash
# Testa formato das mensagens no estado
python debug_messages.py state

# Simula execução de tools
python debug_messages.py tools

# Debug específico do erro original
python debug_messages.py error
```

## Resultados Esperados

### Antes da Correção
❌ `BadRequestError` causava falha imediata  
❌ Não havia visibilidade sobre formato das mensagens  
❌ Erro críptico e difícil de debugar  
❌ Agente travava silenciosamente  

### Depois da Correção
✅ Validação automática previne erros de formato  
✅ Logs detalhados mostram exatamente qual mensagem está problemática  
✅ Correção automática de tipos incorretos  
✅ Fallback graceful mesmo com dados malformados  
✅ Sistema resiliente e continua operando  

## Como Testar

### 1. Executar Testes Automáticos
```powershell
python test_error_handling.py
```

### 2. Debug Manual de Mensagens
```powershell
python debug_messages.py
```

### 3. Testar com Agente Principal
```powershell
$env:DEEPSEEK_API_KEY="sua-chave-aqui"
python main.py
```

Agora as mensagens serão validadas automaticamente e você verá logs detalhados (se `VERBOSE=True`) mostrando o formato correto sendo enviado para a API.

## Status Final

🔥 **BUG CORRIGIDO COM SUCESSO**  
🛡️ **SISTEMA MULTIPROTEÇÃO ATIVO**  
📊 **LOGS DETALHADOS IMPLEMENTADOS**  
🧪 **TESTES ABRANGENTES CRIADOS**  
🚀 **AGENTE RESILIENTE E OPERACIONAL**  

O agente ReAct agora possui proteção robusta contra erros de formato de mensagens, garantindo compatibilidade total com a API DeepSeek.