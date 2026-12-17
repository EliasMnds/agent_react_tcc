"""JSONL de auditoria (E8-T1) — tmp_path, sem DeepSeek."""

from __future__ import annotations

import json
from pathlib import Path

from core.agent import _log_react
from core.agent_log import AgentLog
from core.audit import analyze_jsonl
from core.error_handling import log_error
from core.metrics import RuntimeMetrics


def test_synthetic_cycle_writes_jsonl(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr("config.LOG_JSONL", True)
    AgentLog.reset(log_dir=tmp_path, jsonl=True)
    _log_react("Trigger", "ciclo de teste")
    _log_react("Action", "notify_user({'message': 'CA02 71'})")
    _log_react("Observation", '{"action": "notified"}')
    AgentLog.get().record(
        "notify",
        "CA02 71",
        dashboard_kind="notify",
        action="notified",
        process_id="CA02",
    )
    _log_react("Resposta", "CA02 em warning")
    path = AgentLog.get().jsonl_path()
    assert path.is_file()
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    kinds = [row["kind"] for row in rows]
    assert kinds.count("cycle_start") == 1
    assert "trigger" in kinds
    assert "tool_call" in kinds
    assert "tool_result" in kinds
    assert "notify" in kinds
    assert "final_answer" in kinds
    assert "cycle_end" in kinds
    stats = analyze_jsonl(path)
    assert stats["cycles"] == 1
    assert stats["notifies"] == 1
    assert stats["tool_calls"] >= 1


def test_dashboard_deque_still_truncated(tmp_path: Path) -> None:
    AgentLog.reset(log_dir=tmp_path, jsonl=False)
    AgentLog.get().append("Observation", "x" * 800)
    text = AgentLog.get().recent(1)[0]["text"]
    assert len(text) <= 500


def test_reasoning_is_logged_truncated_for_the_dashboard(tmp_path: Path) -> None:
    AgentLog.reset(log_dir=tmp_path, jsonl=False)
    _log_react("Reasoning", "pensei " + ("y" * 800))
    event = AgentLog.get().recent(1)[0]
    assert event["kind"] == "Reasoning"
    assert event["text"].startswith("pensei ")
    assert len(event["text"]) <= 500
    assert event["text"].endswith("...")


def test_log_error_jsonl(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr("config.LOG_JSONL", True)
    AgentLog.reset(log_dir=tmp_path, jsonl=True)
    log_error(RuntimeError("boom"), "unit test")
    rows = [json.loads(line) for line in AgentLog.get().jsonl_path().read_text(encoding="utf-8").splitlines()]
    assert rows[-1]["kind"] == "error"
    assert "boom" in rows[-1]["text"]


def test_metrics_inc_and_text() -> None:
    RuntimeMetrics.reset()
    m = RuntimeMetrics.get()
    m.inc_cycles()
    m.inc_tool_errors()
    m.inc_retries()
    text = m.prometheus_text()
    assert "agent_cycles_total 1" in text
    assert "tool_errors_total 1" in text
    assert "api_retries_total 1" in text
