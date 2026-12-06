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


# Respostas do operador simulado a campos da FP sem valor proposto pelo sistema.
_OPERATOR_VALUES: tuple[tuple[tuple[str, ...], str], ...] = (
    (("ticket",), "SB10-{row}"),
    (("placa", "caminh"), "ABC1D23"),
    (("zona", "corpo"), "Z1"),
    (("turno",), "1"),
    (("nome", "operador"), "Operador Teste"),
    (("meta",), "800"),
    (("horário", "horario", "hora"), "06:00"),
)


class ScriptedOperatorUI(NullUI):
    """Operador simulado e cooperativo para a avaliação live.

    * Campo da FP com `proposed_value`: confirma ("s").
    * Campo da FP sem proposta: informa um valor plausível, escolhido pelo nome do campo.
    * Pergunta que não é de FP (ex.: "o warning foi resolvido?"): confirma ("s").

    Nunca recusa e nunca fornece valor errado: mede o agente, não a resistência do operador.
    """

    def __init__(self) -> None:
        self.asked: list[dict] = []

    def ask(self, question: str, fp: dict | None = None) -> str:
        answer = "s"
        if fp and not fp.get("proposed_value"):
            answer = "ok"
            # Casa primeiro pelo nome do campo; só depois pelo texto da pergunta.
            for label in (str(fp.get("field", "")).lower(), question.lower()):
                match = next(
                    (t for keys, t in _OPERATOR_VALUES if any(key in label for key in keys)), None
                )
                if match:
                    answer = match.format(row=fp.get("row_id") or 0)
                    break
        self.asked.append({"question": question, "fp": fp, "answer": answer})
        return answer
