"""
Módulo centralizado para tratamento de erros do agente ReAct.

Fornece classes de exceção customizadas, utilitários de logging,
estratégias de retry e recuperação graceful de erros.
"""

from __future__ import annotations

import time
import traceback
from datetime import datetime
from typing import Any, Optional

import openai

import config


class ReasoningError(Exception):
    """Exceção base para erros no módulo de reasoning."""
    pass


class APIError(ReasoningError):
    """Erro relacionado à API DeepSeek."""
    
    def __init__(self, message: str, original_error: Exception, retry_after: Optional[int] = None):
        super().__init__(message)
        self.original_error = original_error
        self.retry_after = retry_after


class ToolExecutionError(Exception):
    """Erro na execução de uma tool."""
    
    def __init__(self, tool_name: str, message: str, original_error: Exception):
        super().__init__(f"Tool '{tool_name}' failed: {message}")
        self.tool_name = tool_name
        self.original_error = original_error


def format_error_log(error: Exception, context: str = "", request_info: str = "", response_info: str = "") -> str:
    """
    Formata um erro para logging estruturado.
    
    Args:
        error: A exceção ocorrida
        context: Contexto onde o erro ocorreu
        request_info: Detalhes da requisição (se aplicável)
        response_info: Detalhes da resposta (se aplicável)
    
    Returns:
        String formatada para log
    """
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    error_type = type(error).__name__
    
    lines = [
        f"[ERROR      ] [{timestamp}] {error_type}: {str(error)}"
    ]
    
    if context:
        lines.append(f"[ERROR      ] Context: {context}")
    
    if request_info:
        lines.append(f"[ERROR      ] Request: {request_info}")
    
    if response_info:
        lines.append(f"[ERROR      ] Response: {response_info}")
    
    # Adiciona stack trace se estiver em modo verbose
    if config.VERBOSE:
        stack_trace = traceback.format_exc()
        lines.append(f"[ERROR      ] Stack: {stack_trace}")
    
    return "\n".join(lines)


def log_error(error: Exception, context: str = "", request_info: str = "", response_info: str = "") -> None:
    """
    Loga um erro usando o formato estruturado.
    """
    error_log = format_error_log(error, context, request_info, response_info)
    print(error_log)


def classify_api_error(error: Exception) -> tuple[str, bool, Optional[int]]:
    """
    Classifica um erro da API para determinar estratégia de recuperação.
    
    Args:
        error: Exceção da API
    
    Returns:
        Tupla com (tipo_erro, deve_retry, tempo_espera)
    """
    if isinstance(error, openai.AuthenticationError):
        return ("authentication", False, None)
    
    elif isinstance(error, openai.RateLimitError):
        # Extrai tempo de espera do header se disponível
        retry_after = getattr(error, 'retry_after', None) or 60
        return ("rate_limit", True, retry_after)
    
    elif isinstance(error, openai.APIConnectionError):
        return ("connection", True, 5)  # Retry após 5s
    
    elif isinstance(error, openai.BadRequestError):
        return ("bad_request", False, None)
    
    elif isinstance(error, openai.InternalServerError):
        return ("server_error", True, 10)  # Retry após 10s
    
    elif isinstance(error, openai.APITimeoutError):
        return ("timeout", True, 2)  # Retry após 2s
    
    else:
        return ("unknown", False, None)


def should_retry_error(error: Exception, attempt: int, max_retries: int) -> tuple[bool, int]:
    """
    Determina se deve tentar novamente e por quanto tempo esperar.
    
    Args:
        error: Exceção ocorrida
        attempt: Número da tentativa atual (começando em 1)
        max_retries: Máximo de tentativas permitidas
    
    Returns:
        Tupla com (deve_retry, tempo_espera_segundos)
    """
    if attempt >= max_retries:
        return (False, 0)
    
    error_type, should_retry, base_wait = classify_api_error(error)
    
    if not should_retry:
        return (False, 0)
    
    if base_wait is None:
        base_wait = 1
    
    # Backoff exponencial: base_wait * (2 ^ (attempt - 1))
    wait_time = base_wait * (config.RETRY_BACKOFF_FACTOR ** (attempt - 1))
    
    # Máximo de 300s (5 minutos) de espera
    wait_time = min(wait_time, 300)
    
    return (True, int(wait_time))


def retry_with_backoff(func, *args, **kwargs):
    """
    Executa uma função com retry automático e backoff exponencial.
    
    Args:
        func: Função a ser executada
        *args: Argumentos posicionais para a função
        **kwargs: Argumentos nomeados para a função
    
    Returns:
        Resultado da função se bem sucedida
        
    Raises:
        APIError: Se todas as tentativas falharam
    """
    max_retries = getattr(config, 'MAX_RETRIES', 3)
    
    for attempt in range(1, max_retries + 1):
        try:
            return func(*args, **kwargs)
            
        except Exception as e:
            should_retry, wait_time = should_retry_error(e, attempt, max_retries)
            
            error_type, _, _ = classify_api_error(e)
            context = f"Attempt {attempt}/{max_retries}"
            
            log_error(e, context)
            
            if should_retry:
                print(f"[WARNING    ] Retrying in {wait_time} seconds...")
                time.sleep(wait_time)
            else:
                # Última tentativa ou erro não recuperável
                raise APIError(f"API call failed after {attempt} attempts", e)
    
    # Esta linha nunca deveria ser alcançada
    raise APIError("Unexpected error in retry logic", Exception("Unknown error"))


def create_error_response(error: Exception, context: str = "") -> dict:
    """
    Cria uma resposta de erro estruturada para retornar ao agente.
    
    Args:
        error: Exceção ocorrida
        context: Contexto do erro
    
    Returns:
        Dicionário com informações do erro
    """
    error_type, _, _ = classify_api_error(error)
    
    return {
        "error": True,
        "error_type": error_type,
        "message": str(error),
        "context": context,
        "timestamp": datetime.now().isoformat(),
        "recoverable": error_type in ["rate_limit", "connection", "server_error", "timeout"]
    }