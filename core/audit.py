"""Análise e exportação do JSONL de auditoria (E8)."""

from __future__ import annotations

import html
import json
from pathlib import Path
from typing import Any


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        return []
    rows: list[dict[str, Any]] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        rows.append(json.loads(stripped))
    return rows


def events_for_cycle(rows: list[dict[str, Any]], cycle_id: int) -> list[dict[str, Any]]:
    return [row for row in rows if int(row.get("cycle_id") or 0) == cycle_id]


def analyze_jsonl(path: Path) -> dict[str, Any]:
    rows = load_jsonl(path)
    cycle_ids = {int(r["cycle_id"]) for r in rows if r.get("cycle_id")}
    durations = [
        float(r["duration_ms"])
        for r in rows
        if r.get("kind") == "cycle_end" and r.get("duration_ms") is not None
    ]
    tools = [r for r in rows if r.get("kind") == "tool_call"]
    return {
        "path": str(path),
        "events": len(rows),
        "cycles": len(cycle_ids),
        "tool_calls": len(tools),
        "notifies": sum(1 for r in rows if r.get("kind") == "notify"),
        "ask_user": sum(1 for r in rows if r.get("kind") == "ask_user"),
        "errors": sum(1 for r in rows if r.get("kind") == "error"),
        "duration_ms_avg": (sum(durations) / len(durations)) if durations else None,
    }


def eval_trace_to_audit(
    rows: list[dict[str, Any]],
    *,
    cycle_id: int = 1,
    trigger: str = "Novo ciclo de monitoramento (fixture CA02 bearing warning).",
    final_answer: str = "CA02 em atenção: temperatura de mancal 71 °C (warning).",
) -> list[dict[str, Any]]:
    """Converte replay E6 (tool/args) no schema JSONL do agente."""
    events: list[dict[str, Any]] = [
        {"cycle_id": cycle_id, "kind": "cycle_start", "text": trigger},
        {"cycle_id": cycle_id, "kind": "trigger", "text": trigger},
    ]
    for row in rows:
        tool = str(row.get("tool") or "")
        if not tool or tool == "__tick__":
            continue
        args = row.get("args") if isinstance(row.get("args"), dict) else {}
        events.append(
            {
                "cycle_id": cycle_id,
                "kind": "tool_call",
                "tool": tool,
                "text": f"{tool}({args})",
            }
        )
        if tool == "notify_user":
            events.append(
                {
                    "cycle_id": cycle_id,
                    "kind": "notify",
                    "text": str(args.get("message") or ""),
                    "level": args.get("level") or "",
                    "process_id": args.get("process_id") or "",
                    "action": "notified",
                }
            )
        events.append(
            {
                "cycle_id": cycle_id,
                "kind": "tool_result",
                "tool": tool,
                "text": "ok",
            }
        )
    events.append(
        {
            "cycle_id": cycle_id,
            "kind": "final_answer",
            "text": final_answer,
        }
    )
    events.append({"cycle_id": cycle_id, "kind": "cycle_end", "duration_ms": 0, "tokens": None})
    return events


def render_trace_html(events: list[dict[str, Any]], *, title: str = "Trace ReAct") -> str:
    if not events:
        body = "<p>Nenhum evento neste ciclo.</p>"
        cycle_label = "?"
    else:
        cycle_label = str(events[0].get("cycle_id") or "?")
        blocks: list[str] = []
        for event in events:
            kind = html.escape(str(event.get("kind") or ""))
            text = html.escape(str(event.get("text") or ""))
            extra = ""
            tool = event.get("tool")
            if tool:
                extra += f'<div class="meta">tool: {html.escape(str(tool))}</div>'
            if event.get("kind") == "cycle_end":
                extra += (
                    f'<div class="meta">duration_ms: {html.escape(str(event.get("duration_ms")))}'
                    f" · tokens: {html.escape(str(event.get('tokens')))}</div>"
                )
            blocks.append(
                f'<section class="step {kind}">'
                f"<h2>{kind}</h2>"
                f"<pre>{text}</pre>"
                f"{extra}</section>"
            )
        body = "\n".join(blocks)
    return f"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
  <meta charset="utf-8">
  <title>{html.escape(title)} · ciclo {html.escape(cycle_label)}</title>
  <style>
    body {{ font-family: "Segoe UI", system-ui, sans-serif; background: #0e1116;
           color: #e8eef7; margin: 0; padding: 1.5rem; max-width: 52rem; }}
    h1 {{ font-size: 1.2rem; }}
    .step {{ background: #161b22; border: 1px solid #2b3545; border-radius: 8px;
             padding: 0.8rem 1rem; margin: 0.7rem 0; }}
    h2 {{ margin: 0 0 0.4rem; font-size: 0.8rem; text-transform: uppercase;
          letter-spacing: 0.06em; color: #5b9fd6; }}
    pre {{ white-space: pre-wrap; margin: 0; font-size: 0.92rem; }}
    .meta {{ color: #8b98a8; font-size: 0.85rem; margin-top: 0.35rem; }}
    .notify h2, .error h2 {{ color: #e6a817; }}
    .final_answer h2 {{ color: #3dcc8c; }}
  </style>
</head>
<body>
  <h1>{html.escape(title)} — ciclo {html.escape(cycle_label)}</h1>
  {body}
</body>
</html>
"""
