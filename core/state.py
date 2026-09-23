"""Histórico de mensagens e memória curta do agente."""

from __future__ import annotations

import json
from dataclasses import dataclass, field

import config
from core.prompts.system_prompt import build_system_prompt

TICK_TRIGGER_PREFIX = "Novo ciclo de monitoramento"
OPERATOR_TRIGGER_PREFIX = "O operador enviou uma mensagem:"
PERSISTENT_TOOL_NAMES = frozenset({"ask_user", "fill_fp_field"})


def _tool_names_from_assistant(message: dict) -> set[str]:
    names: set[str] = set()
    for call in message.get("tool_calls") or []:
        function = call.get("function") or {}
        name = function.get("name")
        if name:
            names.add(name)
    return names


def _tool_call_ids(message: dict) -> set[str]:
    ids: set[str] = set()
    for call in message.get("tool_calls") or []:
        call_id = call.get("id")
        if call_id:
            ids.add(call_id)
    return ids


def select_persistent_messages(messages: list[dict]) -> list[dict]:
    """Mantém system + fio conversacional; descarta ticks e observations da planta."""
    if not messages:
        return []

    system = messages[0] if messages[0].get("role") == "system" else None
    rest = messages[1:] if system else messages
    kept: list[dict] = []
    i = 0
    while i < len(rest):
        msg = rest[i]
        role = msg.get("role")

        if role == "user":
            content = msg.get("content") or ""
            if isinstance(content, str) and content.startswith(TICK_TRIGGER_PREFIX):
                i += 1
                continue
            kept.append(msg)
            i += 1
            continue

        if role == "assistant":
            tool_calls = msg.get("tool_calls") or []
            if not tool_calls:
                kept.append(msg)
                i += 1
                continue
            j = i + 1
            tools: list[dict] = []
            while j < len(rest) and rest[j].get("role") == "tool":
                tools.append(rest[j])
                j += 1
            if _tool_names_from_assistant(msg) & PERSISTENT_TOOL_NAMES:
                kept.append(msg)
                kept.extend(tools)
            i = j
            continue

        i += 1

    if system is None:
        return kept
    return [system, *kept]


def trim_persistent(messages: list[dict], keep: int) -> list[dict]:
    """Corta o histórico persistente sem deixar tool_calls órfãos."""
    if not messages:
        return []

    system = messages[0] if messages[0].get("role") == "system" else None
    rest = messages[1:] if system else messages
    if keep < 0:
        keep = 0
    trimmed = rest[-keep:] if keep else []

    while trimmed and trimmed[0].get("role") == "tool":
        trimmed = trimmed[1:]

    if trimmed and trimmed[0].get("role") == "assistant" and trimmed[0].get("tool_calls"):
        needed = _tool_call_ids(trimmed[0])
        found: set[str] = set()
        k = 1
        while k < len(trimmed) and trimmed[k].get("role") == "tool":
            found.add(trimmed[k].get("tool_call_id") or "")
            k += 1
        if needed - found:
            trimmed = trimmed[k:]
            while trimmed and trimmed[0].get("role") == "tool":
                trimmed = trimmed[1:]

    if system is None:
        return trimmed
    return [system, *trimmed]


@dataclass
class AgentState:
    """
    Mantém o histórico de mensagens no formato esperado pela API
    (lista de dicts com 'role' e 'content').

    O histórico é enviado integralmente a cada chamada ao LLM, permitindo
    que o modelo contextualize seu raciocínio com todas as ações anteriores.
    """

    system_prompt: str | None = None
    messages: list[dict] = field(default_factory=list)

    def __post_init__(self) -> None:
        prompt = self.system_prompt or build_system_prompt()
        self.messages.append({"role": "system", "content": prompt})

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
        """Mantém o system prompt e o fio conversacional (ask_user / FP / operador)."""
        persistent = select_persistent_messages(self.messages)
        self.messages = trim_persistent(persistent, config.CYCLE_HISTORY_KEEP)
