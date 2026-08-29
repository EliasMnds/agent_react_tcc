"""Protocolo de interface do agente (operador vs programador)."""

from __future__ import annotations

from typing import Protocol


class AgentUI(Protocol):
    """Contrato para saída do agente no terminal."""

    def banner(self) -> None:
        """Exibe banner de startup."""

    def cycle_divider(self) -> None:
        """Marca início de um novo ciclo ReAct."""

    def react_step(self, label: str, content: str) -> None:
        """Log de passo ReAct (Trigger, Action, Observation, Thought, etc.)."""

    def reasoning(self, content: str) -> None:
        """Raciocínio interno do deepseek-reasoner."""

    def final_answer(self, content: str) -> None:
        """Resposta final do agente ao operador."""

    def notify(self, message: str, level: str = "info") -> None:
        """Notificação ao operador (info, warning, critical)."""

    def ask(self, question: str) -> str:
        """Pergunta ao operador; retorna a resposta."""

    def status(self, message: str) -> None:
        """Mensagem de status geral do agente."""

    def error(self, message: str, *, stack: str | None = None) -> None:
        """Erro — stack opcional para modo debug."""

    def warning(self, message: str) -> None:
        """Aviso não crítico."""

    def debug(self, message: str) -> None:
        """Log de debug técnico."""

    def sim_result(self, message: str, *, ok: bool = True, details: dict | None = None) -> None:
        """Feedback de comando /sim ou sim (visível também no modo operador)."""
