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


class OpenWarning(BaseModel):
    sensor_id: str
    sensor_name: str = ""
    value: float = 0.0
    unit: str = ""
    disposition: str = Field(
        description="'open' retém o passo; 'bypassed' foi aceito e o passo segue.",
    )


class ProcessInfo(BaseModel):
    process_id: str
    name: str
    status: str = Field(
        description=(
            "'active' avança o roteiro IT com o tempo simulado; "
            "'queued' espera a vez na cadeia (relógio parado); "
            "'idle' permanece no passo corrente (linha fora da cadeia); "
            "'finished' encerrou o roteiro do turno."
        )
    )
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
    needs_attention: bool = Field(
        default=False,
        description=(
            "True se o processo ativo exige sensors() neste ciclo "
            "(warning/critical, evento pendente, passo avançado ou overdue), "
            "ou se a passagem da cadeia acabou de ficar pronta (handoff_ready, uma vez). "
            "Queued/idle/finished ficam False, salvo esse aviso único de passagem."
        ),
    )
    step_held: bool = Field(
        default=False,
        description="True se um warning em aberto segura o passo. O cronômetro continua.",
    )
    warnings: list[OpenWarning] = Field(
        default_factory=list,
        description="Sensores em warning neste processo, abertos ou aceitos (bypass).",
    )
    attention_reason: str = Field(
        default="",
        description=(
            "Motivo principal: sensor_critical | sensor_warning | pending_event | "
            "step_advanced | step_overdue | handoff_ready. "
            "pending_event só para sensor_alert/vehicle_event. "
            "handoff_ready aparece uma vez no processo que acabou de terminar, "
            "enquanto o próximo espera confirmação no dashboard. "
            "Vazio se needs_attention=false."
        ),
    )


class HandoffPending(BaseModel):
    completed_process_id: str
    completed_name: str
    next_process_id: str
    next_name: str


class MonitorProcessOutput(BaseModel):
    processes: list[ProcessInfo]
    handoff: HandoffPending | None = None


class RoadmapDuration(BaseModel):
    type: str = ""
    unit: str = "min"
    min: float | None = None
    typical: float
    max: float | None = None
    alert_threshold: float | None = None
    occurrence: str = ""
    notes: str = ""


class RoadmapTrigger(BaseModel):
    type: str = ""
    description: str = ""


class RoadmapSensor(BaseModel):
    id: str
    role: str = ""
    variable: str = ""


class RoadmapAction(BaseModel):
    text: str
    typical_minutes: float | None = None


class RoadmapStep(BaseModel):
    id: str
    name: str
    state: str = Field(description="'done' | 'current' | 'pending'.")
    duration: RoadmapDuration
    trigger: RoadmapTrigger = Field(default_factory=RoadmapTrigger)
    sensors: list[RoadmapSensor] = Field(default_factory=list)
    actions: list[RoadmapAction] = Field(default_factory=list)
    checks: list[str] = Field(default_factory=list)
    fp_fields_count: int = 0
    elapsed_in_step_minutes: float | None = Field(
        default=None,
        description="Só no passo corrente: minutos de cenário desde que o passo começou.",
    )
    overdue: bool = False


class RoadmapSequence(BaseModel):
    id: str
    name: str
    state: str = Field(description="'done' | 'current' | 'pending'.")
    steps_done: int = 0
    steps_total: int = 0
    total_min_minutes: float = 0.0
    total_typical_minutes: float = 0.0
    total_max_minutes: float = 0.0
    steps: list[RoadmapStep] = Field(default_factory=list)


class ProcessRoadmap(BaseModel):
    process_id: str
    name: str
    code: str = ""
    status: str
    current_step_id: str = ""
    current_step_name: str = ""
    current_sequence_id: str = ""
    step_held: bool = Field(
        default=False,
        description="True se um warning em aberto segura o passo corrente.",
    )
    elapsed_minutes: int = 0
    steps_done: int = 0
    steps_total: int = 0
    total_typical_minutes: float = 0.0
    remaining_typical_minutes: float = 0.0
    sequences: list[RoadmapSequence] = Field(default_factory=list)
