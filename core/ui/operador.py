"""Interface minimalista para o operador da máquina."""

from __future__ import annotations

from rich.console import Console
from rich.panel import Panel

from core.user_input import get_broker

_LEVEL_STYLE = {
    "info": ("Informação", "cyan"),
    "warning": ("Atenção", "yellow"),
    "critical": ("Crítico", "bold red"),
}


class OperadorUI:
    """Silêncio total exceto notificações e perguntas."""

    def __init__(self) -> None:
        self._console = Console()

    def banner(self) -> None:
        self._console.print("[dim]Monitoramento ativo.[/dim]")

    def cycle_divider(self) -> None:
        pass

    def react_step(self, label: str, content: str) -> None:
        pass

    def reasoning(self, content: str) -> None:
        pass

    def final_answer(self, content: str) -> None:
        pass

    def notify(self, message: str, level: str = "info") -> None:
        title, style = _LEVEL_STYLE.get(level, _LEVEL_STYLE["info"])
        self._console.print()
        self._console.print(Panel(message, title=title, border_style=style))
        self._console.print()

    def ask(self, question: str) -> str:
        self._console.print()
        self._console.print(Panel(question, title="Agente", border_style="blue"))
        answer = get_broker().wait_for_answer()
        self._console.print("[dim]Processando sua resposta...[/dim]")
        return answer

    def status(self, message: str) -> None:
        pass

    def error(self, message: str, *, stack: str | None = None) -> None:
        self._console.print()
        self._console.print(Panel(message, title="Erro", border_style="red"))
        self._console.print()

    def warning(self, message: str) -> None:
        pass

    def debug(self, message: str) -> None:
        pass
