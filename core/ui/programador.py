"""Interface detalhada com log ReAct estilizado para o programador."""

from __future__ import annotations

import json
from datetime import datetime

from rich.console import Console
from rich.panel import Panel
from rich.rule import Rule
from rich.syntax import Syntax
from rich.text import Text

from core.user_input import get_broker

_LEVEL_STYLE = {
    "info": ("Informação", "cyan"),
    "warning": ("Atenção", "yellow"),
    "critical": ("Crítico", "bold red"),
}

_STEP_STYLES = {
    "Trigger": "dim",
    "Action": "blue",
    "Observation": "green",
    "Thought": "yellow",
    "Error": "red",
    "Critical": "bold red",
    "Warning": "yellow",
}


def is_consult_manual_observation(parsed: object) -> bool:
    if not isinstance(parsed, dict):
        return False
    return (
        "source_chunks" in parsed
        and "query" in parsed
        and "answer" in parsed
        and "process_id" in parsed
    )


def format_consult_manual_log(parsed: dict) -> str:
    citation = str(parsed.get("citation") or "(sem citação)")
    files: list[str] = []
    for chunk in parsed.get("source_chunks") or []:
        if not isinstance(chunk, dict):
            continue
        name = str(chunk.get("source_file") or "")
        step = str(chunk.get("step_id") or "")
        label = f"{name} · {step}" if name and step else name
        if label and label not in files:
            files.append(label)
    lines = [f"citação: {citation}"]
    if files:
        lines.append(f"fontes: {', '.join(files)}")
    return "\n".join(lines)


class ProgramadorUI:
    """Log ReAct completo com cores, painéis e JSON formatado."""

    def __init__(self) -> None:
        self._console = Console()

    def banner(self) -> None:
        import config

        self._console.print()
        self._console.print(Rule("[bold]Agent ReAct — Modo Programador[/bold]"))
        self._console.print(f"  Modelo: [cyan]{config.DEEPSEEK_MODEL}[/cyan]")
        self._console.print(
            f"  Ciclo autônomo: [cyan]{config.TIMER_INTERVAL_SECONDS}s[/cyan]"
        )
        self._console.print(Rule())
        self._console.print()

    def cycle_divider(self) -> None:
        ts = datetime.now().strftime("%H:%M:%S")
        self._console.print()
        self._console.print(Rule(f"[dim]Ciclo · {ts}[/dim]"))
        self._console.print()

    def react_step(self, label: str, content: str) -> None:
        style = _STEP_STYLES.get(label, "white")
        label_text = Text(f" {label:<11} ", style=f"bold {style}")

        if label == "Observation":
            self._console.print(label_text)
            self._print_observation(content)
        else:
            self._console.print(label_text, content)

    def _print_observation(self, content: str) -> None:
        try:
            parsed = json.loads(content)
        except (json.JSONDecodeError, TypeError):
            preview = content[:500] + ("..." if len(content) > 500 else "")
            self._console.print(f"  {preview}")
            return

        if is_consult_manual_observation(parsed):
            for line in format_consult_manual_log(parsed).splitlines():
                self._console.print(f"  {line}")
            return

        formatted = json.dumps(parsed, ensure_ascii=False, indent=2)
        self._console.print(
            Syntax(formatted, "json", theme="monokai", padding=(0, 2))
        )

    def reasoning(self, content: str) -> None:
        self._console.print(Text(" Reasoning  ", style="bold dim italic"))
        for line in content.splitlines():
            self._console.print(Text(f"  {line}", style="dim italic"))

    def final_answer(self, content: str) -> None:
        self._console.print()
        self._console.print(Panel(content, title="Resposta", border_style="bold white"))
        self._console.print()

    def notify(self, message: str, level: str = "info") -> None:
        title, style = _LEVEL_STYLE.get(level, _LEVEL_STYLE["info"])
        self._console.print()
        self._console.print(Panel(message, title=title, border_style=style))
        self._console.print()

    def ask(self, question: str, fp: dict | None = None) -> str:
        self._console.print()
        if fp:
            from core.ui.operador import _format_fp_ask

            self._console.print(Panel(_format_fp_ask(question, fp), title="FP", border_style="blue"))
        else:
            self._console.print(Panel(question, title="Agente", border_style="blue"))
        return get_broker().wait_for_answer()

    def status(self, message: str) -> None:
        self._console.print(f"[dim][AGENT][/dim] {message}")

    def error(self, message: str, *, stack: str | None = None) -> None:
        self._console.print(f"[bold red][ERROR][/bold red] {message}")
        if stack:
            self._console.print(Text(stack, style="dim red"))

    def warning(self, message: str) -> None:
        self._console.print(f"[yellow][WARNING][/yellow] {message}")

    def debug(self, message: str) -> None:
        self._console.print(f"[dim][DEBUG][/dim] {message}")

    def sim_result(self, message: str, *, ok: bool = True, details: dict | None = None) -> None:
        prefix = "SIM-CTL" if ok else "SIM-CTL ERRO"
        style = "green" if ok else "red"
        self._console.print(f"[{style}][{prefix}][/{style}] {message}")
        if details:
            formatted = json.dumps(details, ensure_ascii=False, indent=2)
            self._console.print(Syntax(formatted, "json", theme="monokai", padding=(0, 2)))
