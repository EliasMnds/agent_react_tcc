"""API FastAPI do dashboard: lê SimulationEngine / FpStore / AgentLog."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel, Field

from core.agent_log import AgentLog
from core.metrics import RuntimeMetrics
from core.user_input import get_broker
from simulation.control import SimCommand, execute_command
from simulation.engine import SimulationEngine
from tools.tool1_monitor_process.scenario_engine import normalize_process_id
from tools.tool6_full_FP.tool import GetFpStatusTool

_STATIC = Path(__file__).resolve().parent / "static"
_VALID_SIM = frozenset({"advance", "set", "event", "status", "reset-turn"})

app = FastAPI(title="Agent ReAct — Dashboard", version="e7")


class TextBody(BaseModel):
    text: str = ""


class SimBody(BaseModel):
    subcommand: str
    process_id: str = ""
    args: list[str] = Field(default_factory=list)
    minutes: float | None = None


def _sim() -> SimulationEngine:
    return SimulationEngine.get()


def _known_process_ids() -> set[str]:
    return {
        normalize_process_id(entry.process_id) for entry in _sim().plant.processes
    }


@app.get("/health")
def health() -> dict[str, bool]:
    return {"ok": True}


@app.get("/metrics")
def metrics() -> Response:
    body = RuntimeMetrics.get().prometheus_text()
    return Response(content=body, media_type="text/plain; version=0.0.4; charset=utf-8")


@app.get("/")
def index() -> FileResponse:
    return FileResponse(_STATIC / "index.html", media_type="text/html")


@app.get("/presentation")
def presentation() -> FileResponse:
    return FileResponse(_STATIC / "index.html", media_type="text/html")


@app.get("/api/plant")
def plant() -> dict[str, Any]:
    output = _sim().get_monitor_output()
    return output.model_dump()


@app.get("/api/processes/{process_id}/sensors")
def sensors(process_id: str) -> dict[str, Any]:
    pid = normalize_process_id(process_id)
    if pid not in _known_process_ids():
        raise HTTPException(status_code=404, detail=f"Processo desconhecido: {pid}")
    _sim().ensure_process(pid)
    return _sim().get_sensor_readings(pid).model_dump()


@app.get("/api/fp/{process_id}")
def fp_status(process_id: str) -> dict[str, Any]:
    pid = normalize_process_id(process_id)
    if pid not in _known_process_ids():
        raise HTTPException(status_code=404, detail=f"Processo desconhecido: {pid}")
    try:
        return GetFpStatusTool().run(pid).model_dump()
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.get("/api/log")
def log(n: int = Query(default=40, ge=1, le=200)) -> dict[str, Any]:
    return {"events": AgentLog.get().recent(n)}


@app.get("/api/ask")
def ask() -> Response:
    payload = AgentLog.get().pending_ask
    return Response(
        content=json.dumps(payload, ensure_ascii=False),
        media_type="application/json",
    )


@app.post("/api/answer")
def answer(body: TextBody) -> dict[str, Any]:
    try:
        broker = get_broker()
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    if not broker.submit_answer(body.text):
        raise HTTPException(status_code=409, detail="Nenhuma pergunta pendente.")
    return {"ok": True}


@app.post("/api/chat")
def chat(body: TextBody) -> dict[str, Any]:
    try:
        broker = get_broker()
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    status = broker.submit_chat(body.text)
    if status == "waiting_for_answer":
        raise HTTPException(
            status_code=409,
            detail="Responda a pergunta pendente antes de enviar chat.",
        )
    if status == "empty":
        raise HTTPException(status_code=400, detail="Texto vazio.")
    return {"ok": True}


@app.post("/api/sim")
def sim(body: SimBody) -> dict[str, Any]:
    if body.subcommand not in _VALID_SIM:
        raise HTTPException(
            status_code=400,
            detail=f"Subcomando inválido: {body.subcommand}",
        )
    cmd = SimCommand(
        subcommand=body.subcommand,
        process_id=body.process_id,
        args=tuple(body.args),
        minutes=body.minutes,
    )
    result = execute_command(cmd, _sim())
    try:
        get_broker().report_sim(result)
    except RuntimeError:
        pass
    return {"ok": result.ok, "message": result.message, "details": result.details}
