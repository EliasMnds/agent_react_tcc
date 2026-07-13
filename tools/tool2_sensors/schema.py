"""Schemas de entrada e saída da Tool 2 — sensors."""

from __future__ import annotations

from pydantic import BaseModel, Field


class SensorsInput(BaseModel):
    process_id: str = Field(description="ID do processo cujos sensores devem ser consultados (ex: 'CA01').")


class SensorReading(BaseModel):
    sensor_id: str
    sensor_name: str
    value: float
    unit: str
    expected_range: str = Field(description="Descrição textual da faixa normal (ex: '0–150 μg/m³').")
    status: str = Field(description="'normal' | 'warning' | 'critical'")


class SensorsOutput(BaseModel):
    process_id: str
    readings: list[SensorReading]
