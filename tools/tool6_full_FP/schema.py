"""Schemas de entrada e saída da Tool 6 — full_FP."""

from __future__ import annotations

from pydantic import BaseModel, Field


class GetFpStatusInput(BaseModel):
    process_id: str = Field(description="ID do processo (ex: 'CA01').")


class FpFieldPending(BaseModel):
    section: str
    field: str
    fill_type: str = ""
    fill_trigger: str = ""
    fill_trigger_description: str = ""
    format: str | None = None
    condition: str | None = None
    row_id: int = 0
    value: str | None = None


class FpFieldFilled(BaseModel):
    section: str
    field: str
    value: str
    row_id: int = 0
    filled_at: str = ""
    step_id: str = ""
    fill_type: str = ""


class GetFpStatusOutput(BaseModel):
    process_id: str
    current_step_id: str = ""
    filled_count: int = 0
    pending_count: int = 0
    filled_fields: list[FpFieldFilled] = Field(default_factory=list)
    pending_fields: list[FpFieldPending] = Field(default_factory=list)
    filled_current_step: list[FpFieldPending] = Field(default_factory=list)


class FillFpFieldInput(BaseModel):
    process_id: str = Field(description="ID do processo (ex: 'CA01').")
    section: str = Field(description="Secao da FP (ex: 'A', 'D', 'VCQ').")
    field: str = Field(description="Nome do campo conforme roteiro IT.")
    value: str = Field(description="Valor confirmado pelo operador.")
    operator_confirmed: bool = Field(
        description="Deve ser true apos confirmacao via ask_user."
    )
    row_id: int = Field(
        default=0,
        description="Indice da linha para secao D (1, 2, ... por caminhao). Default 0.",
    )


class FillFpFieldOutput(BaseModel):
    process_id: str
    section: str
    field: str
    value: str
    row_id: int = 0
    filled_count: int = 0


class ExportFpInput(BaseModel):
    process_id: str = Field(description="ID do processo (ex: 'CA01').")


class ExportFpOutput(BaseModel):
    process_id: str
    json_path: str
    pdf_path: str
    field_count: int = 0
