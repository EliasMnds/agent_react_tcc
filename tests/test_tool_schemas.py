"""Snapshots dos schemas OpenAI das tools (E10-T3)."""

from __future__ import annotations

import json
from pathlib import Path

from main import _build_registry

SNAPSHOT_DIR = Path(__file__).resolve().parent / "fixtures" / "tool_schemas"

MIN_ARGS: dict[str, dict] = {
    "monitor_process": {},
    "sensors": {"process_id": "CA01"},
    "consult_manual": {"process_id": "CA01", "query": "passo A.2"},
    "notify_user": {"message": "ok"},
    "ask_user": {"question": "confirma?"},
    "get_current_time": {},
    "get_fp_status": {"process_id": "CA01"},
    "fill_fp_field": {
        "process_id": "CA01",
        "section": "A",
        "field": "Data",
        "value": "12/07/2026",
        "operator_confirmed": True,
    },
    "export_fp": {"process_id": "CA01"},
    "acknowledge_warning": {
        "process_id": "CA02",
        "sensor_id": "SEN-BRT-02",
        "action": "bypass",
        "note": "seguir",
    },
}


def test_openai_schema_snapshots() -> None:
    registry = _build_registry()
    schemas = registry.to_openai_tools()
    assert len(schemas) == 10
    for schema in schemas:
        name = schema["function"]["name"]
        path = SNAPSHOT_DIR / f"{name}.json"
        dumped = json.dumps(schema, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
        assert path.is_file(), f"snapshot em falta: {path.name} (atualize tests/fixtures/tool_schemas/)"
        assert path.read_text(encoding="utf-8") == dumped


def test_input_schema_round_trip() -> None:
    registry = _build_registry()
    for name, kwargs in MIN_ARGS.items():
        tool = registry._tools[name]
        model = tool.args_schema.model_validate(kwargs)
        dumped = model.model_dump()
        again = tool.args_schema.model_validate(dumped)
        assert again.model_dump() == dumped
