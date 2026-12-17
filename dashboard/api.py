"""API FastAPI do dashboard: lê SimulationEngine / FpStore / AgentLog."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel, Field

import config
from core.agent_control import AgentControl
from core.agent_log import AgentLog
from core.consult_chat import get_consult_worker
from core.metrics import RuntimeMetrics
from core.user_input import get_broker
from simulation.control import SimCommand, execute_command
from simulation.engine import HandoffNotPending, SimulationEngine
from tools.tool1_monitor_process.scenario_engine import normalize_process_id
from tools.tool6_full_FP.tool import GetFpStatusTool

_STATIC = Path(__file__).resolve().parent / "static"
_VALID_SIM = frozenset({"advance", "set", "event", "status", "reset-turn"})

# Definição dos cenários demonstrativos
DEMO_SCENARIOS = {
    "critical_bearing": {
        "title": "Alerta Crítico de Mancal",
        "description": "Simula superaquecimento do mancal principal (71°C) quando CA02 está em execução. O agente detecta, classifica como WARNING, consulta sensores, notifica o operador e evita spam de alertas duplicados.",
        "capabilities": ["Detecção Automática", "Notificação Inteligente", "Anti-spam"],
        "duration": "30-60 segundos",
        "commands": [
            {"subcommand": "set", "process_id": "CA02", "args": ["SEN-BRT-02", "71", "warning"]}
        ]
    },
    "intelligent_fp": {
        "title": "Preenchimento Inteligente da Folha de Processo",
        "description": "Avança processo CA01 para próxima etapa (A.1→A.2). O agente identifica campos obrigatórios da Folha de Processo, propõe valores automáticos e solicita confirmação humana (HITL).",
        "capabilities": ["HITL", "Progressão de Passos", "Campos Automáticos"],
        "duration": "45-90 segundos",
        "commands": [
            {"subcommand": "advance", "process_id": "CA01", "minutes": 13}
        ]
    },
    "contextual_rag": {
        "title": "Consulta RAG Contextual",
        "description": "Posiciona processo CA01 no passo A.2 e demonstra consulta inteligente ao manual técnico. O agente busca informações contextuais sobre sensores (SEN-BAL-P1) e procedimentos específicos.",
        "capabilities": ["Inteligência Baseada em Docs", "Contextualização", "RAG"],
        "duration": "30-45 segundos",
        "commands": [
            {"subcommand": "advance", "process_id": "CA01", "minutes": 13}
        ]
    },
    "logistics_flow": {
        "title": "Fluxo Logístico Completo",
        "description": "Simula chegada sequencial de 3 caminhões no processo CA01. O agente gerencia automaticamente registros da seção D (logística), cria linhas individuais e mantém rastreabilidade completa.",
        "capabilities": ["Eventos Externos", "Logs Estruturados", "Rastreabilidade"],
        "duration": "90-120 segundos",
        "commands": [
            {"subcommand": "advance", "process_id": "CA01", "minutes": 80},  # Avançar para B.1
            {"subcommand": "event", "process_id": "CA01", "args": ["vehicle_arrived", "1"]},
            {"subcommand": "event", "process_id": "CA01", "args": ["vehicle_arrived", "2"]},
            {"subcommand": "event", "process_id": "CA01", "args": ["vehicle_arrived", "3"]}
        ]
    }
}

app = FastAPI(title="Agent ReAct — Dashboard", version="e7")


class TextBody(BaseModel):
    text: str = ""


class ControlBody(BaseModel):
    paused: bool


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


_shift_view = False


def set_shift_view(enabled: bool) -> None:
    """Esconde o painel de cenários. O agente segue no ciclo normal."""
    global _shift_view
    _shift_view = bool(enabled)


@app.get("/api/session")
def session() -> dict[str, bool]:
    return {"shift": _shift_view}


@app.get("/api/plant")
def plant() -> dict[str, Any]:
    sim = _sim()
    payload = sim.get_monitor_output().model_dump()
    for row in payload.get("processes") or []:
        nxt = sim.scenario.peek_next_step(row.get("process_id", ""))
        row["next_step_id"] = nxt["id"]
        row["next_step_name"] = nxt["name"]
    payload["scenario_now"] = sim.now().isoformat(timespec="seconds")
    payload["time_scale"] = sim.effective_time_scale()
    payload["time_scale_base"] = config.SCENARIO_TIME_SCALE
    payload["time_pace"] = sim.time_pace()
    return payload


@app.post("/api/chain/confirm")
def chain_confirm() -> dict[str, Any]:
    try:
        handoff = _sim().confirm_handoff()
    except HandoffNotPending as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return {"ok": True, "handoff": handoff.model_dump()}


@app.get("/api/processes/{process_id}/sensors")
def sensors(process_id: str) -> dict[str, Any]:
    pid = normalize_process_id(process_id)
    if pid not in _known_process_ids():
        raise HTTPException(status_code=404, detail=f"Processo desconhecido: {pid}")
    _sim().ensure_configured(pid)
    return _sim().get_sensor_readings(pid).model_dump()


@app.get("/api/processes/{process_id}/roadmap")
def roadmap(process_id: str) -> dict[str, Any]:
    """Roteiro IT completo: etapas (A–F), subetapas, tempos e estado de cada uma."""
    pid = normalize_process_id(process_id)
    if pid not in _known_process_ids():
        raise HTTPException(status_code=404, detail=f"Processo desconhecido: {pid}")
    sim = _sim()
    try:
        sim.ensure_configured(pid)
        payload = sim.scenario.get_roadmap(pid)
        payload.step_held = sim.warning_holds(pid)
        return payload.model_dump()
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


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


@app.get("/api/control")
def control_get() -> dict[str, Any]:
    return AgentControl.get().snapshot()


@app.post("/api/control")
def control_post(body: ControlBody) -> dict[str, Any]:
    paused = AgentControl.get().set_paused(body.paused)
    return {"paused": paused}


@app.get("/api/scenarios")
def get_demo_scenarios() -> dict[str, Any]:
    return {"scenarios": DEMO_SCENARIOS}


@app.get("/api/ask")
def ask() -> Response:
    payload = AgentLog.get().get_pending_ask()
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


@app.get("/api/chat")
def chat_get() -> dict[str, Any]:
    return AgentLog.get().chat_snapshot()


@app.post("/api/chat")
def chat(body: TextBody) -> dict[str, Any]:
    try:
        worker = get_consult_worker()
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    status = worker.submit(body.text)
    if status == "empty":
        raise HTTPException(status_code=400, detail="Texto vazio.")
    return {"ok": True}


@app.post("/api/scenarios/{scenario_id}/execute")
def execute_scenario(scenario_id: str) -> dict[str, Any]:
    scenario = DEMO_SCENARIOS.get(scenario_id)
    if not scenario:
        raise HTTPException(404, "Cenário não encontrado")
    
    results = []
    # Executar comandos do cenário
    for cmd_data in scenario["commands"]:
        if cmd_data["subcommand"] not in _VALID_SIM:
            raise HTTPException(
                status_code=400,
                detail=f"Subcomando inválido: {cmd_data['subcommand']}",
            )
        
        cmd = SimCommand(
            subcommand=cmd_data["subcommand"],
            process_id=cmd_data.get("process_id", ""),
            args=tuple(cmd_data.get("args", [])),
            minutes=cmd_data.get("minutes"),
        )
        
        result = execute_command(cmd, _sim())
        results.append({
            "command": cmd_data,
            "ok": result.ok,
            "message": result.message,
            "details": result.details
        })
        
        try:
            get_broker().report_sim(result)
        except RuntimeError:
            pass
    
    return {
        "status": "executed", 
        "scenario": scenario["title"],
        "scenario_id": scenario_id,
        "commands_executed": len(results),
        "results": results
    }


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
