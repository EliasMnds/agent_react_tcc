"""Configurações globais do agente."""

import os

# Configurações da API DeepSeek
DEEPSEEK_API_KEY = os.getenv("DEEPSEEK_API_KEY", "sua-chave-aqui")
DEEPSEEK_MODEL = "deepseek-reasoner"
DEEPSEEK_BASE_URL = "https://api.deepseek.com"
RAG_DEEPSEEK_MODEL = os.getenv("RAG_DEEPSEEK_MODEL", "deepseek-chat")

# Intervalo entre ciclos autônomos de Reasoning (em segundos)
TIMER_INTERVAL_SECONDS = 60

# Exibe fluxo ReAct no terminal (Action/Observation/Resposta)
VERBOSE = True

# Raciocínio interno do deepseek-reasoner: "final" | "all" | "none"
SHOW_REASONING = "final"

# Truncar JSON bruto nas observations se o formatter não reconhecer a tool
OBSERVATION_MAX_CHARS = 120

# notify_user: quando True e VERBOSE=True, a tool não imprime (agent loga via Observation)
SILENT_USER_IO = True

# Configurações de timeout e retry para API calls
API_TIMEOUT = 30  # Timeout geral para requisições (segundos)
API_READ_TIMEOUT = 60  # Timeout de leitura (segundos)

# Configurações de retry
MAX_RETRIES = 3  # Número máximo de tentativas
RETRY_BACKOFF_FACTOR = 2  # Fator de backoff exponencial (1s, 2s, 4s, etc.)

# Configurações de logging de erro
ERROR_LOG_LEVEL = "ERROR"  # Nível mínimo para logs de erro
DEBUG_MODE = False  # Exibe stack traces detalhados
