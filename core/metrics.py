"""Contadores in-memory de runtime (E8-T3). Sem Prometheus server."""

from __future__ import annotations

from dataclasses import dataclass
from typing import ClassVar


@dataclass
class RuntimeMetrics:
    _instance: ClassVar[RuntimeMetrics | None] = None
    agent_cycles_total: int = 0
    tool_errors_total: int = 0
    api_retries_total: int = 0
    llm_calls_total: int = 0
    llm_prompt_tokens_total: int = 0
    llm_completion_tokens_total: int = 0

    @classmethod
    def get(cls) -> RuntimeMetrics:
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    @classmethod
    def reset(cls) -> None:
        cls._instance = None

    def inc_cycles(self, n: int = 1) -> None:
        self.agent_cycles_total += n

    def inc_tool_errors(self, n: int = 1) -> None:
        self.tool_errors_total += n

    def inc_retries(self, n: int = 1) -> None:
        self.api_retries_total += n

    def add_llm_usage(self, prompt_tokens: int = 0, completion_tokens: int = 0) -> None:
        self.llm_calls_total += 1
        self.llm_prompt_tokens_total += prompt_tokens
        self.llm_completion_tokens_total += completion_tokens

    def prometheus_text(self) -> str:
        return (
            "# HELP agent_cycles_total Ciclos ReAct (live) ou atores de eval.\n"
            "# TYPE agent_cycles_total counter\n"
            f"agent_cycles_total {self.agent_cycles_total}\n"
            "# HELP tool_errors_total Falhas ao despachar tools.\n"
            "# TYPE tool_errors_total counter\n"
            f"tool_errors_total {self.tool_errors_total}\n"
            "# HELP api_retries_total Retries da API DeepSeek.\n"
            "# TYPE api_retries_total counter\n"
            f"api_retries_total {self.api_retries_total}\n"
            "# HELP llm_calls_total Chamadas ao LLM com uso informado.\n"
            "# TYPE llm_calls_total counter\n"
            f"llm_calls_total {self.llm_calls_total}\n"
            "# HELP llm_prompt_tokens_total Tokens de entrada acumulados.\n"
            "# TYPE llm_prompt_tokens_total counter\n"
            f"llm_prompt_tokens_total {self.llm_prompt_tokens_total}\n"
            "# HELP llm_completion_tokens_total Tokens de saida acumulados.\n"
            "# TYPE llm_completion_tokens_total counter\n"
            f"llm_completion_tokens_total {self.llm_completion_tokens_total}\n"
        )
