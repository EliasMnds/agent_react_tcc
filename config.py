"""Configurações globais do agente."""

import os
from pathlib import Path

# Configurações da API DeepSeek
DEEPSEEK_API_KEY = os.getenv("DEEPSEEK_API_KEY", "sua-chave-aqui")
DEEPSEEK_MODEL = "deepseek-reasoner"
DEEPSEEK_BASE_URL = "https://api.deepseek.com"
RAG_DEEPSEEK_MODEL = os.getenv("RAG_DEEPSEEK_MODEL", "deepseek-chat")

# Modo de interface: "operador" (minimalista) ou "programador" (log ReAct completo)
UI_MODE = os.getenv("UI_MODE", "operador")

# Intervalo entre ciclos autônomos de Reasoning (em segundos)
TIMER_INTERVAL_SECONDS = 60

# Escala de tempo do cenário IT: minutos de cenário por minuto real (12 = 1 min real = 12 min IT).
# Cai para ×1 enquanto há pergunta HITL pendente e quando o passo já cumpriu o tempo típico
# e só espera o próximo ciclo do agente (ver AcceleratedClock em scenario_engine.py).
SCENARIO_TIME_SCALE = 12

# Exibe fluxo ReAct no terminal (Action/Observation/Resposta) — definido por apply_ui_mode()
VERBOSE = True

# Raciocínio interno do deepseek-reasoner: "final" | "all" | "none"
SHOW_REASONING = "final"

# Truncar JSON bruto nas observations se o formatter não reconhecer a tool
OBSERVATION_MAX_CHARS = 120

# Diretório de saída das Folhas de Processo (FP) exportadas
FP_OUTPUT_DIR = Path(__file__).parent / "output" / "fp"

# Bootstrap da simulação (processos ativos + defaults de sensores)
SIMULATION_BOOTSTRAP_DIR = Path(__file__).parent / "simulation" / "bootstrap"

# JSON da planta: caminho, nome em bootstrap/ ou atalho (ex.: banca)
PLANT_CONFIG = os.getenv("PLANT_CONFIG", "")

# Limite de tool-calls por ciclo ReAct (10 processos exigem folga para notify_user)
MAX_REACT_STEPS = 16

# Mensagens persistentes (ask_user / FP / operador) a manter entre ciclos
CYCLE_HISTORY_KEEP = 8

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

# Auditoria JSONL (E8) — uma linha por evento ReAct
def _env_flag(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


LOG_JSONL = _env_flag("LOG_JSONL", True)
LOG_DIR = Path(os.getenv("LOG_DIR") or str(Path(__file__).parent / "output" / "logs"))


def apply_ui_mode(mode: str) -> None:
    """Aplica flags de verbose/reasoning conforme o modo de interface."""
    global UI_MODE, VERBOSE, SHOW_REASONING, SILENT_USER_IO
    UI_MODE = mode
    if mode == "operador":
        VERBOSE = False
        SHOW_REASONING = "none"
        SILENT_USER_IO = False
    else:
        VERBOSE = True
        SHOW_REASONING = "all"
        SILENT_USER_IO = False
