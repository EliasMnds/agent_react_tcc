"""Schema da tool acknowledge_warning."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class AcknowledgeWarningInput(BaseModel):
    process_id: str = Field(description="Processo em warning (ex: 'CA02').")
    sensor_id: str = Field(description="Sensor em warning (ex: 'SEN-BRT-02').")
    action: Literal["resolve", "bypass"] = Field(
        description=(
            "resolve: o operador tratou o desvio e a leitura volta ao normal. "
            "bypass: seguimos mesmo com o warning; a leitura permanece e o passo é liberado."
        ),
    )
    note: str = Field(
        default="",
        description="O que o operador respondeu, em texto.",
    )


class AcknowledgeWarningOutput(BaseModel):
    process_id: str
    sensor_id: str
    action: str
    note: str = ""
