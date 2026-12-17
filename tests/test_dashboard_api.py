"""API do dashboard (E7) — TestClient, planta banca, sem DeepSeek."""

from __future__ import annotations

import json
import queue
from datetime import datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from core.agent_log import AgentLog
from core.consult_chat import init_consult_worker, reset_consult_worker
from core.turn_memory import TurnMemory
from core.user_input import get_broker, init_broker, reset_broker
from dashboard.api import app
from simulation.engine import SimulationEngine, inject_for_tests
from simulation.plant_config import load_plant_config, resolve_plant_config_path
from tools.tool1_monitor_process.scenario_engine import ScenarioEngine
from tools.tool6_full_FP.fp_store import FpStore


class FixedClock:
    def __init__(self, start: datetime) -> None:
        self._current = start

    def now(self) -> datetime:
        return self._current

    def advance(self, minutes: float) -> None:
        self._current += timedelta(minutes=minutes)


@pytest.fixture
def client(tmp_path) -> TestClient:
    TurnMemory.reset()
    SimulationEngine.reset()
    ScenarioEngine.reset()
    FpStore.reset()
    AgentLog.reset()
    reset_broker()
    reset_consult_worker()
    FpStore._instance = FpStore(output_dir=tmp_path)

    start = datetime(2026, 7, 12, 8, 0, 0)
    clock = FixedClock(start)
    plant = load_plant_config(resolve_plant_config_path("banca"))
    sim = inject_for_tests(now_fn=clock.now, plant=plant)
    for entry in plant.processes:
        sim.ensure_process(entry.process_id, entry.status)
    sim.tick_all()

    init_broker(queue.Queue())
    init_consult_worker(start_thread=False)
    from dashboard.api import set_shift_view
    set_shift_view(False)
    return TestClient(app)


def test_health(client: TestClient) -> None:
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["ok"] is True
    assert client.get("/docs").status_code == 200
    metrics = client.get("/metrics")
    assert metrics.status_code == 200
    assert "agent_cycles_total" in metrics.text


def test_plant_banca_one_active_and_clock(client: TestClient) -> None:
    r = client.get("/api/plant")
    assert r.status_code == 200
    payload = r.json()
    processes = payload["processes"]
    assert len(processes) == 10
    assert payload["scenario_now"]
    assert payload["time_scale"] == 12
    assert payload["handoff"] is None
    by_id = {p["process_id"]: p for p in processes}
    assert by_id["CA01"]["status"] == "active"
    assert by_id["CA01"]["current_step_id"] == "A.1"
    assert by_id["CA01"]["next_step_id"] == "A.2"
    assert by_id["CA01"]["next_step_name"] == "Calibração e zero da balança rodoviária"
    assert by_id["CA02"]["status"] == "queued"
    assert by_id["CA02"]["needs_attention"] is False
    assert by_id["CA07"]["status"] == "queued"
    active = [p["process_id"] for p in processes if p["status"] == "active"]
    assert active == ["CA01"]


def test_chain_confirm_without_pending(client: TestClient) -> None:
    r = client.post("/api/chain/confirm")
    assert r.status_code == 409


def test_index_html(client: TestClient) -> None:
    r = client.get("/")
    assert r.status_code == 200
    assert "text/html" in r.headers.get("content-type", "")
    assert "Monitoramento da planta" in r.text
    assert "agent-dock" in r.text
    assert "chat-fab" in r.text
    assert "chat-modal" in r.text
    assert "chat-expand" in r.text
    assert 'id="sound-toggle"' in r.text
    assert 'id="control-open"' in r.text
    assert 'id="control-modal"' in r.text
    assert "chat-panel" not in r.text
    assert 'id="scenario-modal"' in r.text
    assert ".card.warning" in r.text
    assert ".card.critical" in r.text
    assert "Em preparação, verificando a próxima etapa" in r.text
    assert "Em preparação, verificando o encerramento do roteiro." in r.text
    assert 'modal.style.display = "none"' not in r.text
    assert 'modal.style.display = ""' in r.text
    kiosk = client.get("/?kiosk=1")
    assert kiosk.status_code == 200


def test_presentation_html(client: TestClient) -> None:
    r = client.get("/presentation")
    assert r.status_code == 200
    assert "kiosk" in r.text
    assert "28px" in r.text


def test_sensors_ca02_warning(client: TestClient) -> None:
    r = client.get("/api/processes/CA02/sensors")
    assert r.status_code == 200
    brt = next(x for x in r.json()["readings"] if x["sensor_id"] == "SEN-BRT-02")
    assert brt["value"] == 71.0
    assert brt["status"] == "warning"


def test_fp_has_actionable_and_next_row(client: TestClient) -> None:
    r = client.get("/api/fp/CA02")
    assert r.status_code == 200
    body = r.json()
    assert "actionable_fields" in body
    assert "next_row_id" in body
    assert body["process_id"] == "CA02"


def test_unknown_process_404(client: TestClient) -> None:
    assert client.get("/api/processes/CA99/sensors").status_code == 404
    assert client.get("/api/fp/CA99").status_code == 404


def test_log_ring_buffer(client: TestClient) -> None:
    AgentLog.get().append("Trigger", "ciclo de teste")
    r = client.get("/api/log?n=10")
    assert r.status_code == 200
    events = r.json()["events"]
    assert events[-1]["kind"] == "Trigger"
    assert "ciclo de teste" in events[-1]["text"]


def test_log_notify_includes_kind_and_level(client: TestClient) -> None:
    AgentLog.get().record(
        "notify",
        "CA02 SEN-BRT-02 em 71 °C",
        dashboard_kind="notify",
        level="warning",
        notify_kind="alert",
        action="notified",
    )
    events = client.get("/api/log?n=10").json()["events"]
    last = events[-1]
    assert last["kind"] == "notify"
    assert last["level"] == "warning"
    assert last["notify_kind"] == "alert"
    assert last["action"] == "notified"


def test_control_pause_and_resume(client: TestClient) -> None:
    assert client.get("/api/control").json() == {"paused": False}
    paused = client.post("/api/control", json={"paused": True})
    assert paused.status_code == 200
    assert paused.json() == {"paused": True}
    assert client.get("/api/control").json()["paused"] is True
    resumed = client.post("/api/control", json={"paused": False})
    assert resumed.status_code == 200
    assert resumed.json() == {"paused": False}


def test_ask_null_then_pending(client: TestClient) -> None:
    assert client.get("/api/ask").json() is None
    AgentLog.get().set_pending_ask({"question": "Confirma 71°C?", "fp": {"process_id": "CA02"}})
    body = client.get("/api/ask").json()
    assert body["question"] == "Confirma 71°C?"
    assert body["fp"]["process_id"] == "CA02"


def test_answer_requires_wait(client: TestClient) -> None:
    r = client.post("/api/answer", json={"text": "s"})
    assert r.status_code == 409


def test_answer_when_waiting(client: TestClient) -> None:
    broker = get_broker()
    broker.begin_wait_for_answer()
    r = client.post("/api/answer", json={"text": "s"})
    assert r.status_code == 200
    assert broker._answer_queue.get_nowait().strip() == "s"


def test_chat_records_without_agent_queue(client: TestClient) -> None:
    broker = get_broker()
    r = client.post("/api/chat", json={"text": "estado do CA01"})
    assert r.status_code == 200
    with pytest.raises(queue.Empty):
        broker._event_queue.get_nowait()
    body = client.get("/api/chat").json()
    assert body["busy"] is True
    assert body["status"] == "queued"
    assert "embeddings" in body["status_label"] or "fila" in body["status_label"]
    assert body["messages"][-1]["role"] == "user"
    assert body["messages"][-1]["text"] == "estado do CA01"


def test_chat_allowed_while_ask(client: TestClient) -> None:
    get_broker().begin_wait_for_answer()
    r = client.post("/api/chat", json={"text": "oi"})
    assert r.status_code == 200
    assert client.get("/api/chat").json()["messages"][-1]["text"] == "oi"


def test_chat_empty_rejected(client: TestClient) -> None:
    r = client.post("/api/chat", json={"text": "  "})
    assert r.status_code == 400


def test_consult_manual_observation_is_citation_not_json(client: TestClient) -> None:
    from core.agent import _log_react

    payload = {
        "source_chunks": [{"source_file": "IT_CA01.json", "step_id": "A.2"}],
        "query": "passo A.2",
        "answer": "texto longo da IT que não deve ir cru para o dashboard",
        "process_id": "CA01",
        "citation": "IT_CA01.json · A.2",
    }
    _log_react("Observation", json.dumps(payload, ensure_ascii=False))
    events = client.get("/api/log").json()["events"]
    text = events[-1]["text"]
    assert "citação" in text
    assert "IT_CA01.json · A.2" in text
    assert "texto longo da IT" not in text


def test_sim_set_ca02(client: TestClient) -> None:
    r = client.post(
        "/api/sim",
        json={
            "subcommand": "set",
            "process_id": "CA02",
            "args": ["SEN-BRT-02", "80", "critical"],
        },
    )
    assert r.status_code == 200
    body = r.json()
    assert body["ok"] is True
    assert "80" in body["message"]
    status = client.post("/api/sim", json={"subcommand": "status", "process_id": "CA02"})
    assert status.status_code == 200
    assert status.json()["ok"] is True


def test_plant_reports_time_pace(client: TestClient) -> None:
    payload = client.get("/api/plant").json()
    assert payload["time_pace"] == "normal"
    assert payload["time_scale"] == 12
    assert payload["time_scale_base"] == 12


def test_roadmap_active_process_marks_done_current_pending(client: TestClient) -> None:
    r = client.get("/api/processes/CA01/roadmap")
    assert r.status_code == 200
    body = r.json()
    assert body["process_id"] == "CA01"
    assert body["status"] == "active"
    assert body["current_step_id"] == "A.1"
    assert body["current_sequence_id"] == "A"
    assert [s["id"] for s in body["sequences"]] == ["A", "B", "C", "D", "E", "F"]
    assert body["steps_total"] == 23
    assert body["steps_done"] == 0
    seq_a = body["sequences"][0]
    assert seq_a["state"] == "current"
    assert seq_a["total_typical_minutes"] == 48
    assert [s["state"] for s in seq_a["steps"]] == ["current", "pending", "pending", "pending", "pending"]
    assert seq_a["steps"][0]["duration"]["typical"] == 12
    assert seq_a["steps"][0]["elapsed_in_step_minutes"] is not None
    assert seq_a["steps"][1]["elapsed_in_step_minutes"] is None
    assert body["sequences"][1]["state"] == "pending"
    assert body["total_typical_minutes"] == sum(
        s["total_typical_minutes"] for s in body["sequences"]
    )

    sim = SimulationEngine.get()
    sim.advance_time(13, "CA01")
    sim.tick_all()
    body = client.get("/api/processes/CA01/roadmap").json()
    assert body["current_step_id"] == "A.2"
    assert body["steps_done"] == 1
    states = [s["state"] for s in body["sequences"][0]["steps"]]
    assert states == ["done", "current", "pending", "pending", "pending"]
    assert body["sequences"][0]["steps_done"] == 1


def test_roadmap_queued_all_pending_and_finished_all_done(client: TestClient) -> None:
    queued = client.get("/api/processes/CA02/roadmap").json()
    assert queued["status"] == "queued"
    assert queued["current_step_id"] == ""
    assert queued["steps_done"] == 0
    assert all(
        step["state"] == "pending" for seq in queued["sequences"] for step in seq["steps"]
    )
    assert all(seq["state"] == "pending" for seq in queued["sequences"])

    SimulationEngine.get().scenario.retire("CA01")
    finished = client.get("/api/processes/CA01/roadmap").json()
    assert finished["status"] == "finished"
    assert finished["steps_done"] == finished["steps_total"]
    assert finished["remaining_typical_minutes"] == 0
    assert all(seq["state"] == "done" for seq in finished["sequences"])


def test_roadmap_step_detail_fields(client: TestClient) -> None:
    body = client.get("/api/processes/CA01/roadmap").json()
    step = body["sequences"][0]["steps"][0]
    assert step["name"] == "DDS e verificação de equipe"
    assert step["trigger"]["type"] == "fixed_time"
    assert step["duration"]["alert_threshold"] == 25
    assert step["actions"] and step["actions"][0]["text"]
    assert step["fp_fields_count"] > 0
    per_truck = next(s for s in body["sequences"][1]["steps"] if s["id"] == "B.1")
    assert per_truck["duration"]["type"] == "per_occurrence"
    assert per_truck["duration"]["occurrence"]


def test_roadmap_unknown_process_404(client: TestClient) -> None:
    assert client.get("/api/processes/CA99/roadmap").status_code == 404


def test_index_html_has_roadmap_modal(client: TestClient) -> None:
    html = client.get("/").text
    assert 'id="roadmap-modal"' in html
    assert 'id="roadmap-body"' in html
    assert "/roadmap" in html
    assert "data-roadmap" in html
    assert "tempo normal" in html


def test_session_is_a_normal_shift_by_default(client: TestClient) -> None:
    assert client.get("/api/session").json() == {"shift": False}
    html = client.get("/").text
    assert "Disparar o agente" not in html
    assert "Banca · 5 min" not in html
    assert "html.shift .sim-panel" in html


def test_shift_view_hides_scenario_launcher(client: TestClient) -> None:
    from dashboard.api import set_shift_view

    set_shift_view(True)
    try:
        assert client.get("/api/session").json()["shift"] is True
    finally:
        set_shift_view(False)


def test_banca_open_warns_scale_and_asks_dds_after_a1(client: TestClient) -> None:
    from simulation.profile_loader import banca_opening_plant

    sim = SimulationEngine.get()
    sim.plant = banca_opening_plant(sim.plant)
    sim.tick_all()
    opened = client.get("/api/plant").json()
    ca01 = next(p for p in opened["processes"] if p["process_id"] == "CA01")
    assert ca01["current_step_id"] == "A.1"
    assert ca01["needs_attention"] is False

    sim.advance_time(13)

    moved = client.get("/api/plant").json()
    ca01 = next(p for p in moved["processes"] if p["process_id"] == "CA01")
    assert ca01["current_step_id"] == "A.2"
    assert ca01["step_advanced"] is True
    assert ca01["needs_attention"] is True
    readings = client.get("/api/processes/CA01/sensors").json()["readings"]
    scale = next(item for item in readings if item["sensor_id"] == "SEN-BAL-P1")
    assert scale["value"] == 72.0
    assert scale["status"] == "warning"
    fields = [item["field"] for item in client.get("/api/fp/CA01").json()["actionable_fields"]]
    assert any("DDS" in field for field in fields)
