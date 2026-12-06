"""Desliga JSONL, zera métricas e aplica markers E10."""

from __future__ import annotations

from pathlib import Path

import pytest

import config
from core.agent_control import AgentControl
from core.agent_log import AgentLog
from core.metrics import RuntimeMetrics

_UNIT = frozenset(
    {
        "test_threshold_parser.py",
        "test_agent_state.py",
        "test_corpus_manifest.py",
        "test_it_flatten.py",
        "test_audit_log.py",
        "test_export_trace.py",
        "test_tool_schemas.py",
        "test_error_handling.py",
        "test_tools_registry.py",
        "test_get_current_time.py",
        "test_agent_control.py",
    }
)
_EVALUATION = frozenset(
    {
        "test_eval_gold.py",
        "test_eval_runner.py",
        "test_eval_live.py",
        "test_eval_rag.py",
        "test_rule_agent.py",
        "test_fp_metrics.py",
        "test_all_scenarios_load.py",
    }
)
_LIVE = frozenset({"test_deepseek_live.py"})


def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    for item in items:
        name = Path(str(item.fspath)).name
        if name in _LIVE:
            item.add_marker(pytest.mark.live_llm)
        elif name in _EVALUATION:
            item.add_marker(pytest.mark.evaluation)
        elif name in _UNIT:
            item.add_marker(pytest.mark.unit)
        else:
            item.add_marker(pytest.mark.integration)


@pytest.fixture(autouse=True)
def _e8_quiet_defaults(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(config, "LOG_JSONL", False)
    AgentLog.reset()
    AgentControl.reset()
    RuntimeMetrics.reset()
    yield
    AgentLog.reset()
    AgentControl.reset()
    RuntimeMetrics.reset()
