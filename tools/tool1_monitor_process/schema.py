"""Schemas de entrada e saída da Tool 1 — monitor_process."""

from __future__ import annotations

from pydantic import BaseModel, Field


class MonitorProcessInput(BaseModel):
    process_id: str | None = Field(
        default=None,
        description="ID do processo a consultar (ex: 'CA01'). Se omitido, retorna todos os processos.",
    )


class ExpectedSensor(BaseModel):
    id: str
    role: str
    variable: str = ""
    threshold: str = ""


class ProcessInfo(BaseModel):
    process_id: str
    name: str
    status: str = Field(description="'active' | 'idle' | 'finished'")
    current_stage: str
    started_at: str
    elapsed_minutes: int
    current_step_id: str = ""
    current_step_name: str = ""
    sequence_id: str = ""
    sequence_name: str = ""
    elapsed_in_step_minutes: float = 0.0
    duration_typical_minutes: float | None = None
    duration_alert_threshold_minutes: float | None = None
    step_overdue: bool = False
    trigger_type: str | None = None
    expected_sensors: list[ExpectedSensor] = Field(default_factory=list)
    checks_summary: list[str] = Field(default_factory=list)


class MonitorProcessOutput(BaseModel):
    processes: list[ProcessInfo]
