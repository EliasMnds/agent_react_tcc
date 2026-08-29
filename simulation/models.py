"""Modelos de dados da camada de simulação."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class PlantProcessConfig:
    process_id: str
    status: str = "active"
    profile: str = ""


@dataclass(frozen=True)
class PlantConfig:
    processes: list[PlantProcessConfig]


@dataclass
class SensorDefault:
    process_id: str
    sensor_name: str
    value: float
    unit: str
    expected_range: str
    status: str = "normal"


@dataclass
class SensorCatalogEntry:
    sensor_id: str
    process_id: str
    variable: str = ""
    role: str = ""
    thresholds_text: list[str] = field(default_factory=list)
    default: SensorDefault | None = None


@dataclass
class StepSensorContext:
    sensor_id: str
    process_id: str
    step_id: str
    variable: str = ""
    role: str = ""
    thresholds_text: list[str] = field(default_factory=list)


@dataclass
class SensorOverride:
    value: float | None = None
    status: str | None = None
    expected_range: str | None = None
    unit: str | None = None
    sensor_name: str | None = None


@dataclass
class ScheduledEvent:
    at_step: str
    event_type: str
    payload: dict = field(default_factory=dict)
    sensor_id: str = ""
    sensor_override: SensorOverride | None = None


@dataclass
class SimulationProfile:
    name: str
    description: str = ""
    sensor_overrides: dict[str, SensorOverride] = field(default_factory=dict)
    scheduled_events: list[ScheduledEvent] = field(default_factory=list)
    scenario_start: str = ""
    seed: int | None = None


@dataclass
class RuntimeSensorReading:
    sensor_id: str
    sensor_name: str
    value: float
    unit: str
    expected_range: str
    status: str


@dataclass
class SimEvent:
    process_id: str
    event_type: str
    payload: dict
    created_at: str


def serialize_sim_event(event: SimEvent) -> dict:
    return {
        "event_type": event.event_type,
        "created_at": event.created_at,
        "payload": event.payload,
    }
