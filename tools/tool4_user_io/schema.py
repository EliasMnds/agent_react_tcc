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
    process_id: str = Field(
        default="",
        description="ID do processo (ex: 'CA02'). Obrigatório em alertas e transições.",
    )
    sensor_id: str = Field(
        default="",
        description="ID do sensor (ex: 'SEN-BRT-02') quando kind='alert'.",
    )
    kind: str = Field(
        default="",
        description="'alert' | 'step' | 'info'. Vazio: inferido da mensagem.",
    )
    previous_step_id: str = Field(
        default="",
        description="Passo anterior quando kind='step' (ex: 'A.1').",
    )
    current_step_id: str = Field(
        default="",
        description="Passo novo quando kind='step' (ex: 'A.2').",
    )


class AskUserInput(BaseModel):
    question: str = Field(description="Pergunta a fazer ao usuário, esperando resposta textual.")
    process_id: str = Field(
        default="",
        description="ID do processo quando a pergunta for sobre um campo da FP.",
    )
    section: str = Field(
        default="",
        description="Seção da FP (ex: 'A') quando a pergunta for proposta de campo.",
    )
    field: str = Field(
        default="",
        description="Nome do campo da FP quando a pergunta for proposta de preenchimento.",
    )
    proposed_value: str = Field(
        default="",
        description="Valor proposto (sensor ou checkbox). s/sim confirma; n recusa; outro texto substitui.",
    )
    proposed_source: str = Field(
        default="",
        description="Origem da proposta (ex: SEN-COR-01).",
    )
    row_id: int = Field(
        default=0,
        description="Linha da seção D (caminhão). 0 se não aplicável.",
    )


class UserIOOutput(BaseModel):
    action: str = Field(
        description="'notified', 'answered', 'suppressed' ou 'skipped'.",
    )
    user_response: str | None = Field(
        default=None,
        description="Resposta do usuário quando action='answered'.",
    )
