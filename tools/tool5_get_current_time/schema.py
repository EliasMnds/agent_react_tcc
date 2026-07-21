"""Schemas de entrada e saída da Tool 5 — get_current_time."""

from __future__ import annotations

from pydantic import BaseModel, Field


class GetCurrentTimeInput(BaseModel):
    pass


class GetCurrentTimeOutput(BaseModel):
    iso_datetime: str = Field(
        description="Data e hora atuais em ISO 8601 (mesmo formato de started_at em monitor_process)."
    )
    date: str = Field(description="Data no formato YYYY-MM-DD.")
    time: str = Field(description="Hora no formato HH:MM:SS.")
    weekday: str = Field(description="Dia da semana em português (ex.: 'quinta-feira').")
