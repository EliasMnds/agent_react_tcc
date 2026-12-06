"""Chama a API DeepSeek e interpreta a resposta: texto final ou tool_calls."""

from __future__ import annotations

import json
import re
import time
import uuid
from dataclasses import dataclass, field

import openai
from openai import OpenAI

import config
from core.error_handling import (
    APIError,
    ReasoningError,
    log_error,
    retry_with_backoff,
    create_error_response
)
from core.state import AgentState
from core.ui import get_ui

# Padrões de fallback para detectar tool calls embutidas em texto.
# (deepseek-reasoner pode às vezes usar texto ao invés de function-calling nativo)
# Requerem "parameters" ou "arguments" como chave — não "tool_calls" — para
# evitar falso positivos no array de tool_calls do histórico de mensagens.
_FALLBACK_PATTERNS = [
    # {"name": "tool_name", "parameters": {"key": "value"}}
    re.compile(r'\{"name"\s*:\s*"([a-z_]+)"\s*,\s*"parameters"\s*:\s*(\{[^{}]*\})', re.DOTALL),
    # {"function": {"name": "tool_name", "arguments": {"key": "value"}}}
    re.compile(r'"function"\s*:\s*\{"name"\s*:\s*"([a-z_]+)"\s*,\s*"arguments"\s*:\s*(\{[^{}]*\})', re.DOTALL),
]


@dataclass
class ToolCall:
    name: str
    arguments: dict
    id: str = field(default_factory=lambda: f"call_{uuid.uuid4().hex[:12]}")


@dataclass
class ReasoningResponse:
    content: str | None
    tool_calls: list[ToolCall] = field(default_factory=list)
    reasoning_content: str | None = None
    error_info: dict | None = None
    # Telemetria da chamada (preenchida só quando a API respondeu).
    usage: dict | None = None
    latency_s: float | None = None
    model: str | None = None  # nome do modelo devolvido pela API

    @property
    def has_tool_calls(self) -> bool:
        return bool(self.tool_calls)
    
    @property
    def has_error(self) -> bool:
        return self.error_info is not None


def _int_or_zero(value: object) -> int:
    try:
        return int(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return 0


def extract_usage(response: object) -> dict | None:
    """Normaliza `response.usage` (OpenAI/DeepSeek) em um dict de inteiros.

    Campos: prompt_tokens, completion_tokens, reasoning_tokens,
    prompt_cache_hit_tokens, prompt_cache_miss_tokens. Ausentes viram 0.
    Retorna None se a API não informou uso.
    """
    usage = getattr(response, "usage", None)
    if usage is None:
        return None
    details = getattr(usage, "completion_tokens_details", None)
    prompt_tokens = _int_or_zero(getattr(usage, "prompt_tokens", 0))
    hit = _int_or_zero(getattr(usage, "prompt_cache_hit_tokens", 0))
    miss_raw = getattr(usage, "prompt_cache_miss_tokens", None)
    miss = _int_or_zero(miss_raw) if miss_raw is not None else max(prompt_tokens - hit, 0)
    return {
        "prompt_tokens": prompt_tokens,
        "completion_tokens": _int_or_zero(getattr(usage, "completion_tokens", 0)),
        "reasoning_tokens": _int_or_zero(getattr(details, "reasoning_tokens", 0)) if details else 0,
        "prompt_cache_hit_tokens": hit,
        "prompt_cache_miss_tokens": miss,
    }


def _parse_fallback_tool_calls(text: str) -> list[ToolCall]:
    """
    Tenta extrair tool calls de texto quando o modelo não usou o mecanismo
    de function-calling nativo (comportamento de fallback para deepseek-reasoner).
    """
    calls: list[ToolCall] = []
    for pattern in _FALLBACK_PATTERNS:
        for match in pattern.finditer(text):
            name = match.group(1)
            try:
                args = json.loads(match.group(2))
            except json.JSONDecodeError:
                args = {}
            calls.append(ToolCall(name=name, arguments=args, id=f"call_{uuid.uuid4().hex[:12]}"))
    return calls


def _validate_messages(messages: list[dict]) -> list[dict]:
    """
    Valida e sanitiza mensagens antes de enviar para API.
    
    Garante que todos os campos 'content' sejam strings válidas,
    prevenindo erros de BadRequest por formato incorreto.
    
    Args:
        messages: Lista de mensagens no formato OpenAI
        
    Returns:
        Lista de mensagens validadas e sanitizadas
    """
    validated = []
    for i, msg in enumerate(messages):
        validated_msg = msg.copy()
        
        # Garante que content seja sempre string
        if 'content' in validated_msg:
            content = validated_msg['content']
            if not isinstance(content, str):
                # Converte objetos Python para string JSON
                try:
                    validated_msg['content'] = json.dumps(content, ensure_ascii=False)
                    if config.VERBOSE:
                        get_ui().debug(f"Converted non-string content in message {i}: {type(content)} -> string")
                except (TypeError, ValueError) as e:
                    # Fallback para conversão simples
                    validated_msg['content'] = str(content)
                    if config.VERBOSE:
                        get_ui().debug(f"Fallback conversion in message {i}: {e}")
        
        # Valida tool_calls se existirem (OpenAI exige id, type e arguments como string)
        if 'tool_calls' in validated_msg and isinstance(validated_msg['tool_calls'], list):
            for tool_call in validated_msg['tool_calls']:
                if not isinstance(tool_call, dict):
                    continue
                if 'id' not in tool_call:
                    tool_call['id'] = f"call_{uuid.uuid4().hex[:12]}"
                    if config.VERBOSE:
                        get_ui().debug(f"Added missing tool_call id in message {i}")
                if 'type' not in tool_call:
                    tool_call['type'] = 'function'
                if 'function' in tool_call:
                    func = tool_call['function']
                    if 'arguments' in func and not isinstance(func['arguments'], str):
                        try:
                            func['arguments'] = json.dumps(func['arguments'], ensure_ascii=False)
                            if config.VERBOSE:
                                get_ui().debug(f"Converted tool arguments to JSON string in message {i}")
                        except (TypeError, ValueError) as e:
                            func['arguments'] = str(func['arguments'])
                            if config.VERBOSE:
                                get_ui().debug(f"Fallback conversion for tool arguments in message {i}: {e}")

        # Mensagens tool devem usar tool_call_id (OpenAI); name sozinho não basta
        if validated_msg.get('role') == 'tool' and 'tool_call_id' not in validated_msg:
            if config.VERBOSE:
                get_ui().debug(f"Tool message {i} missing tool_call_id (keys: {list(validated_msg.keys())})")
        
        # Valida outros campos obrigatórios
        if 'role' not in validated_msg:
            if config.VERBOSE:
                get_ui().debug(f"Missing 'role' in message {i}, skipping")
            continue
            
        validated.append(validated_msg)
    
    return validated


def _make_api_call(client: OpenAI, model: str, messages: list, tools: list[dict]) -> dict:
    """
    Faz a chamada da API com timeout configurado.
    Função separada para facilitar retry e testing.
    """
    return client.chat.completions.create(
        model=model,
        messages=messages,
        tools=tools,
        temperature=0.1,
        timeout=config.API_TIMEOUT,
    )


def step(state: AgentState, tools: list[dict]) -> ReasoningResponse:
    """
    Envia o histórico atual à API DeepSeek e retorna a resposta do LLM.

    Se o modelo decidiu chamar uma ou mais tools, retorna ToolCall(s).
    Se o modelo produziu uma resposta textual final, retorna o conteúdo.
    
    Inclui tratamento robusto de erros com retry automático e logging detalhado.
    """
    try:
        # Inicializa cliente OpenAI com endpoint DeepSeek
        client = OpenAI(
            api_key=config.DEEPSEEK_API_KEY,
            base_url=config.DEEPSEEK_BASE_URL
        )

        # Filtra reasoning_content das mensagens antes de enviar
        filtered_messages = []
        for msg in state.messages:
            if msg.get("role") == "assistant" and "reasoning_content" in msg:
                # Remove reasoning_content para não causar erro na API
                filtered_msg = {k: v for k, v in msg.items() if k != "reasoning_content"}
                filtered_messages.append(filtered_msg)
            else:
                filtered_messages.append(msg)
        
        # Valida e sanitiza mensagens para prevenir erros de formato
        filtered_messages = _validate_messages(filtered_messages)
        
        # Log de debug das mensagens sendo enviadas
        if config.VERBOSE:
            ui = get_ui()
            ui.debug(f"Sending {len(filtered_messages)} messages to API")
            for i, msg in enumerate(filtered_messages):
                role = msg.get('role', 'unknown')
                content = msg.get('content', '')
                content_preview = str(content)[:100]
                if len(str(content)) > 100:
                    content_preview += "..."
                ui.debug(f"Message {i}: [{role}] {content_preview}")

        # Faz a chamada da API com retry automático
        t_api = time.perf_counter()
        try:
            response = retry_with_backoff(
                _make_api_call,
                client,
                config.DEEPSEEK_MODEL,
                filtered_messages,
                tools
            )
            latency_s = time.perf_counter() - t_api
        except APIError as e:
            # Erro da API que falhou mesmo após retry
            context = f"API call to {config.DEEPSEEK_MODEL}"
            request_info = f"Messages: {len(filtered_messages)}, Tools: {len(tools)}"
            log_error(e.original_error, context, request_info)
            
            error_info = create_error_response(e.original_error, context)
            return ReasoningResponse(
                content=f"Erro na API: {str(e.original_error)}",
                error_info=error_info
            )

        # Parse da resposta da API
        try:
            choice = response.choices[0]
            msg = choice.message
        except (IndexError, AttributeError) as e:
            log_error(e, "Parsing API response - invalid response structure")
            error_info = create_error_response(e, "Invalid API response format")
            return ReasoningResponse(
                content="Erro: Resposta da API em formato inválido",
                error_info=error_info
            )

        # Extrai reasoning_content se disponível (específico do deepseek-reasoner)
        reasoning_content = getattr(msg, "reasoning_content", None)

        # Interpreta tool_calls retornados via mecanismo nativo da API
        raw_calls = getattr(msg, "tool_calls", None) or []
        parsed_calls: list[ToolCall] = []
        
        try:
            for call in raw_calls:
                fn = call.function
                name = fn.name
                args = fn.arguments
                if isinstance(args, str):
                    try:
                        args = json.loads(args)
                    except json.JSONDecodeError as e:
                        log_error(e, f"Parsing tool call arguments for {name}")
                        args = {}
                parsed_calls.append(ToolCall(
                    name=name,
                    arguments=args,
                    id=getattr(call, "id", None) or f"call_{uuid.uuid4().hex[:12]}",
                ))
        except (AttributeError, TypeError) as e:
            log_error(e, "Parsing tool calls from API response")
            # Continue sem tool calls em caso de erro de parsing

        content = msg.content if msg.content else None

        # Fallback: se não houve tool_calls nativos mas o texto contém JSON de tool call
        if not parsed_calls and content:
            try:
                parsed_calls = _parse_fallback_tool_calls(content)
                if parsed_calls:
                    # Remove o JSON embutido do conteúdo para não poluir o histórico
                    content = None
            except Exception as e:
                log_error(e, "Fallback tool call parsing")
                # Continue normalmente mesmo se o fallback falhar

        return ReasoningResponse(
            content=content, 
            tool_calls=parsed_calls, 
            reasoning_content=reasoning_content,
            usage=extract_usage(response),
            latency_s=latency_s,
            model=getattr(response, "model", None),
        )

    except openai.AuthenticationError as e:
        context = "DeepSeek API Authentication"
        log_error(e, context, f"API Key: {config.DEEPSEEK_API_KEY[:10]}...")
        error_info = create_error_response(e, context)
        return ReasoningResponse(
            content="Erro: Chave da API DeepSeek inválida ou expirada",
            error_info=error_info
        )

    except openai.RateLimitError as e:
        context = "DeepSeek API Rate Limit"
        retry_after = getattr(e, 'retry_after', 'unknown')
        log_error(e, context, f"Retry after: {retry_after}s")
        error_info = create_error_response(e, context)
        return ReasoningResponse(
            content=f"Erro: Limite de taxa da API excedido. Tente novamente em {retry_after}s",
            error_info=error_info
        )

    except openai.APIConnectionError as e:
        context = "DeepSeek API Connection"
        log_error(e, context, f"Endpoint: {config.DEEPSEEK_BASE_URL}")
        error_info = create_error_response(e, context)
        return ReasoningResponse(
            content="Erro: Falha na conexão com a API DeepSeek",
            error_info=error_info
        )

    except openai.BadRequestError as e:
        error_msg = str(e)
        
        # Tratamento específico para erro de formato de mensagem
        if "invalid type: map, expected a string" in error_msg:
            context = "Message format validation failed - non-string content detected"
            log_error(e, context, f"Messages: {len(filtered_messages)}")
            
            # Log detalhado das mensagens para debug
            if config.VERBOSE:
                ui = get_ui()
                ui.debug("Analyzing messages for format errors:")
                for i, msg in enumerate(filtered_messages):
                    content = msg.get('content')
                    if not isinstance(content, str):
                        ui.debug(f"Invalid message {i}: role={msg.get('role')}, content_type={type(content)}")
                        ui.debug(f"Content: {content}")
                    
            error_content = "Erro: Formato de mensagem inválido - campos 'content' devem ser strings"

        elif "missing field `id`" in error_msg or "missing field 'id'" in error_msg:
            context = "Tool call missing required id/type fields"
            log_error(e, context, f"Messages: {len(filtered_messages)}")
            if config.VERBOSE:
                ui = get_ui()
                for i, msg in enumerate(filtered_messages):
                    if msg.get("tool_calls"):
                        ui.debug(f"Message {i} tool_calls keys: {[list(tc.keys()) for tc in msg['tool_calls']]}")
            error_content = "Erro: tool_calls sem campo 'id' obrigatório"
        
        elif "messages" in error_msg and "invalid" in error_msg:
            context = "DeepSeek API Message Format Error"
            request_info = f"Model: {config.DEEPSEEK_MODEL}, Messages: {len(filtered_messages)}"
            log_error(e, context, request_info)
            error_content = "Erro: Estrutura de mensagens inválida para a API"
        
        else:
            # Outros tipos de BadRequestError
            context = "DeepSeek API Bad Request"
            request_info = f"Model: {config.DEEPSEEK_MODEL}, Messages: {len(filtered_messages)}"
            log_error(e, context, request_info)
            error_content = "Erro: Formato de requisição inválido para a API"
            
        error_info = create_error_response(e, context)
        return ReasoningResponse(
            content=error_content,
            error_info=error_info
        )

    except Exception as e:
        # Captura qualquer erro não previsto
        context = "Unexpected error in reasoning.step"
        log_error(e, context)
        error_info = create_error_response(e, context)
        return ReasoningResponse(
            content=f"Erro inesperado no reasoning: {str(e)}",
            error_info=error_info
        )
