"""Schemas de entrada e saída da Tool 4 — user_io."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class NotifyInput(BaseModel):
    message: str = Field(description="Mensagem de notificação a exibir ao usuário.")
    level: Literal["info", "warning", "critical"] = Field(
        default="info",
        description="Nível de severidade: 'info', 'warning' ou 'critical'.",
    )


class AskUserInput(BaseModel):
    question: str = Field(description="Pergunta a fazer ao usuário, esperando resposta textual.")


class UserIOOutput(BaseModel):
    action: str = Field(description="'notified' ou 'answered'")
    user_response: str | None = Field(
        default=None,
        description="Resposta do usuário quando action='answered'.",
    )
