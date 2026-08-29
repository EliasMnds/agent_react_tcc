"""Baseline de regras vs replay (E6-T3)."""

from __future__ import annotations

import tempfile
from pathlib import Path

from evaluation.gold import load_all_gold
from evaluation.runner import build_eval_registry, run_actor


def test_rules_fail_no_duplicate() -> None:
    scenario = next(s for s in load_all_gold() if s["id"] == "CA02_no_duplicate")
    registry = build_eval_registry()
    with tempfile.TemporaryDirectory() as tmp:
        scored = run_actor(scenario, actor="rules", fp_dir=Path(tmp), registry=registry)
        suppressed = [c for c in scored["checks"] if c["type"] == "notify_suppressed"]
        assert suppressed
        assert not suppressed[0]["ok"]


def test_rules_skip_fp_and_rag() -> None:
    registry = build_eval_registry()
    with tempfile.TemporaryDirectory() as tmp:
        fp_dir = Path(tmp)
        fp = next(s for s in load_all_gold() if s["id"] == "CA01_fp_auto")
        rag = next(s for s in load_all_gold() if s["id"] == "CA01_manual_a2")
        fp_score = run_actor(fp, actor="rules", fp_dir=fp_dir, registry=registry)
        rag_score = run_actor(rag, actor="rules", fp_dir=fp_dir, registry=registry)
        fp_checks = [c for c in fp_score["checks"] if c["type"] == "fp_filled"]
        assert fp_checks and not fp_checks[0]["ok"]
        rag_checks = [c for c in rag_score["checks"] if c["type"] == "rag_flatten"]
        assert rag_checks and rag_checks[0]["ok"]
