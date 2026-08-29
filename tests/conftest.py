"""Desliga JSONL e zera métricas fora dos testes de auditoria."""

from __future__ import annotations

import pytest

import config
from core.agent_log import AgentLog
from core.metrics import RuntimeMetrics


@pytest.fixture(autouse=True)
def _e8_quiet_defaults(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(config, "LOG_JSONL", False)
    AgentLog.reset()
    RuntimeMetrics.reset()
    yield
    AgentLog.reset()
    RuntimeMetrics.reset()
