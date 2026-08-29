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


class FpFieldSpec(BaseModel):
    section: str
    field: str
    fill_type: str = ""
    fill_trigger: str = ""
    fill_trigger_description: str = ""
    format: str | None = None
    condition: str | None = None


class PendingEvent(BaseModel):
    event_type: str
    created_at: str
    payload: dict = Field(default_factory=dict)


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
    fp_fields_current_step: list[FpFieldSpec] = Field(default_factory=list)
    step_advanced: bool = Field(
        default=False,
        description="True se o processo avançou de passo desde a última consulta a monitor_process.",
    )
    previous_step_id: str = Field(
        default="",
        description="ID do passo anterior quando step_advanced=true.",
    )
    pending_events: list[PendingEvent] = Field(
        default_factory=list,
        description="Eventos simulados pendentes (gatilhos IT: sensor_alert, vehicle_event, etc.).",
    )


class MonitorProcessOutput(BaseModel):
    processes: list[ProcessInfo]
