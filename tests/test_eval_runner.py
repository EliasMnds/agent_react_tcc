"""Runner gold + anti-spam (E6-T2) — sem DeepSeek."""

from __future__ import annotations

import tempfile
from pathlib import Path

from core.metrics import RuntimeMetrics
from evaluation.gold import load_all_gold
from evaluation.runner import build_eval_registry, load_trace, run_actor
from evaluation.scorer import score_scenario


def test_replay_passes_all_gold() -> None:
    scenarios = load_all_gold()
    registry = build_eval_registry()
    with tempfile.TemporaryDirectory() as tmp:
        for scenario in scenarios:
            scored = run_actor(scenario, actor="replay", fp_dir=Path(tmp), registry=registry)
            failed = [c for c in scored["checks"] if not c["ok"]]
            assert scored["passed"], f"{scenario['id']}: {failed}"


def test_eval_replay_increments_cycles() -> None:
    RuntimeMetrics.reset()
    scenarios = {s["id"]: s for s in load_all_gold()}
    scenario = scenarios["CA02_bearing_warning"]
    with tempfile.TemporaryDirectory() as tmp:
        run_actor(scenario, actor="replay", fp_dir=Path(tmp))
    assert RuntimeMetrics.get().agent_cycles_total >= 1


def test_no_duplicate_fails_without_second_notify() -> None:
    scenarios = {s["id"]: s for s in load_all_gold()}
    scenario = scenarios["CA02_no_duplicate"]
    registry = build_eval_registry()
    with tempfile.TemporaryDirectory() as tmp:
        from evaluation.runner import _bootstrap, replay_trace

        sim = _bootstrap(scenario, Path(tmp))
        rows = [r for r in load_trace("CA02_no_duplicate") if r.get("tool") != "notify_user"]
        traces = replay_trace(registry, sim, rows)
        scored = score_scenario(scenario=scenario, sim=sim, traces=traces)
        assert not scored["passed"]
        types_failed = {c["type"] for c in scored["checks"] if not c["ok"]}
        assert "notify" in types_failed or "notify_suppressed" in types_failed
