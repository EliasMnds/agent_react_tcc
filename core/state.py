"""Histórico de mensagens e memória curta do agente."""

from __future__ import annotations

import json
from dataclasses import dataclass, field

from core.prompts.system_prompt import build_system_prompt


@dataclass
class AgentState:
    """
    Mantém o histórico de mensagens no formato esperado pelo Ollama
    (lista de dicts com 'role' e 'content').

    O histórico é enviado integralmente a cada chamada ao LLM, permitindo
    que o modelo contextualize seu raciocínio com todas as ações anteriores.
    """

    messages: list[dict] = field(default_factory=list)

    def __post_init__(self) -> None:
        self.messages.append({"role": "system", "content": build_system_prompt()})

    def add_trigger(self, trigger_text: str) -> None:
        """Adiciona o evento que disparou o ciclo atual (timer ou input do usuário)."""
        self.messages.append({"role": "user", "content": trigger_text})

    def add_tool_result(self, tool_call_id: str, result_json: str | dict) -> None:
        """
        Adiciona o resultado de uma tool call ao histórico.

        Args:
            tool_call_id: ID da tool call (protocolo OpenAI)
            result_json: Resultado da tool (string JSON ou dict Python)
        """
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
            "tool_call_id": tool_call_id,
        })

    def add_assistant(self, content: str) -> None:
        """Adiciona a resposta final do assistente ao histórico."""
        self.messages.append({"role": "assistant", "content": content})

    def reset_cycle(self) -> None:
        """
        Mantém apenas o system prompt entre ciclos para evitar que o contexto
        cresça indefinidamente. Pode ser ajustado para manter N mensagens anteriores.
        """
        system = self.messages[0]
        self.messages = [system]
