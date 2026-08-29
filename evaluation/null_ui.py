"""UI no-op para eval (não pinta Rich)."""

from __future__ import annotations


class NullUI:
    def banner(self) -> None:
        return None

    def cycle_divider(self) -> None:
        return None

    def react_step(self, label: str, content: str) -> None:
        return None

    def reasoning(self, content: str) -> None:
        return None

    def final_answer(self, content: str) -> None:
        return None

    def notify(self, message: str, level: str = "info") -> None:
        return None

    def ask(self, question: str, fp: dict | None = None) -> str:
        return "s"

    def status(self, message: str) -> None:
        return None

    def error(self, message: str, *, stack: str | None = None) -> None:
        return None

    def warning(self, message: str) -> None:
        return None

    def debug(self, message: str) -> None:
        return None

    def sim_result(self, message: str, *, ok: bool = True, details: dict | None = None) -> None:
        return None
