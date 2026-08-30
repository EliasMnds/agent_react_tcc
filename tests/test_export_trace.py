"""Export HTML do JSONL (E8-T2) — fixture CA02, sem DeepSeek."""

from __future__ import annotations

from pathlib import Path

from core.audit import (
    eval_trace_to_audit,
    events_for_cycle,
    load_jsonl,
    render_trace_html,
)
from evaluation.runner import load_trace

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE_JSONL = ROOT / "docs" / "examples" / "agent_ca02_warning.jsonl"
EXAMPLE_HTML = ROOT / "docs" / "examples" / "trace_CA02_warning.html"
EXAMPLE_CA01_JSONL = ROOT / "docs" / "examples" / "agent_ca01_fp_auto.jsonl"
EXAMPLE_CA01_HTML = ROOT / "docs" / "examples" / "trace_CA01_fp.html"


def test_export_from_eval_fixture() -> None:
    rows = load_trace("CA02_bearing_warning")
    events = eval_trace_to_audit(rows)
    html = render_trace_html(events, title="CA02 warning")
    assert "CA02" in html
    assert "notify" in html
    assert "<!DOCTYPE html>" in html
    assert "cdn." not in html.lower()


def test_committed_example_html() -> None:
    assert EXAMPLE_JSONL.is_file()
    assert EXAMPLE_HTML.is_file()
    html = EXAMPLE_HTML.read_text(encoding="utf-8")
    assert "CA02" in html
    assert "notify" in html
    events = events_for_cycle(load_jsonl(EXAMPLE_JSONL), 1)
    assert any(e.get("kind") == "notify" for e in events)


def test_committed_ca01_fp_html() -> None:
    assert EXAMPLE_CA01_JSONL.is_file()
    assert EXAMPLE_CA01_HTML.is_file()
    html = EXAMPLE_CA01_HTML.read_text(encoding="utf-8")
    assert "fill_fp_field" in html
    assert "CA01" in html
    events = events_for_cycle(load_jsonl(EXAMPLE_CA01_JSONL), 1)
    assert any(e.get("tool") == "fill_fp_field" for e in events)
