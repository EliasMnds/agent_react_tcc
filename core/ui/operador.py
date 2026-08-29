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


def _format_fp_ask(question: str, fp: dict) -> str:
    pid = fp.get("process_id") or ""
    section = fp.get("section") or ""
    field = fp.get("field") or ""
    row_id = fp.get("row_id") or 0
    proposed = fp.get("proposed_value") or ""
    source = fp.get("proposed_source") or ""
    header = f"{pid} · {section} · {field}"
    if row_id:
        header += f" · linha {row_id}"
    lines = [header]
    if proposed:
        origin = f" ({source})" if source else ""
        lines.append(f"Proposto: {proposed}{origin}")
        lines.append("[s] confirma  ·  outro texto substitui  ·  [n] recusa")
    if question:
        lines.append("")
        lines.append(question)
    return "\n".join(lines)


def _format_sim_body(message: str, details: dict | None) -> str:
    if not details or "processes" not in details:
        return message
    lines = [message, ""]
    for row in details["processes"]:
        flag = "*" if row.get("needs_attention") else " "
        pid = row.get("process_id", "")
        status = row.get("status", "")
        step = row.get("current_step_id", "")
        reason = row.get("attention_reason") or ""
        extra = f"  {reason}" if reason else ""
        lines.append(f"{flag} {pid:<5} {status:<8} {step}{extra}")
    return "\n".join(lines).rstrip()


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

    def ask(self, question: str, fp: dict | None = None) -> str:
        self._console.print()
        if fp:
            body = _format_fp_ask(question, fp)
            self._console.print(Panel(body, title="FP", border_style="blue"))
        else:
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

    def sim_result(self, message: str, *, ok: bool = True, details: dict | None = None) -> None:
        body = _format_sim_body(message, details)
        style = "green" if ok else "red"
        self._console.print()
        self._console.print(Panel(body, title="Simulação", border_style=style))
        self._console.print()
