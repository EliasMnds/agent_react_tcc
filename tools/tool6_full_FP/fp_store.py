"""Estado e persistência da Folha de Processo (FP) por processo."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

import config
from tools.tool1_monitor_process.scenario_engine import ScenarioEngine, normalize_process_id


@dataclass
class FpFieldEntry:
    section: str
    field: str
    value: str
    row_id: int = 0
    filled_at: str = ""
    step_id: str = ""
    fill_type: str = ""
    confirmed: bool = True


@dataclass
class FpProcessState:
    process_id: str
    started_at: str = ""
    fields: list[FpFieldEntry] = field(default_factory=list)


def _field_key(section: str, field_name: str, row_id: int) -> tuple[str, str, int]:
    return (section, field_name, row_id)


def _spec_to_dict(spec: dict[str, Any]) -> dict[str, Any]:
    return {
        "section": spec.get("section", ""),
        "field": spec.get("field", ""),
        "fill_type": spec.get("fill_type", ""),
        "fill_trigger": spec.get("fill_trigger", ""),
        "fill_trigger_description": spec.get("fill_trigger_description", ""),
        "format": spec.get("format"),
        "condition": spec.get("condition"),
    }


class FpStore:
    """Singleton que mantém FP preenchidas por process_id."""

    _instance: FpStore | None = None

    def __init__(self, output_dir: Path | None = None) -> None:
        self._output_dir = output_dir or config.FP_OUTPUT_DIR
        self._states: dict[str, FpProcessState] = {}

    @classmethod
    def get(cls) -> FpStore:
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    @classmethod
    def reset(cls) -> None:
        cls._instance = None

    def _ensure_state(self, process_id: str) -> FpProcessState:
        pid = normalize_process_id(process_id)
        if pid not in self._states:
            started = ScenarioEngine.get().now().isoformat(timespec="seconds")
            loaded = self._load_from_disk(pid)
            if loaded is not None:
                self._states[pid] = loaded
            else:
                self._states[pid] = FpProcessState(process_id=pid, started_at=started)
        return self._states[pid]

    def _json_path(self, process_id: str) -> Path:
        pid = normalize_process_id(process_id)
        return self._output_dir / f"{pid}.json"

    def _load_from_disk(self, process_id: str) -> FpProcessState | None:
        path = self._json_path(process_id)
        if not path.exists():
            return None
        data = json.loads(path.read_text(encoding="utf-8"))
        fields = [FpFieldEntry(**entry) for entry in data.get("fields", [])]
        return FpProcessState(
            process_id=data.get("process_id", process_id),
            started_at=data.get("started_at", ""),
            fields=fields,
        )

    def _persist(self, process_id: str) -> None:
        state = self._ensure_state(process_id)
        self._output_dir.mkdir(parents=True, exist_ok=True)
        payload = {
            "process_id": state.process_id,
            "started_at": state.started_at,
            "fields": [asdict(entry) for entry in state.fields],
        }
        self._json_path(process_id).write_text(
            json.dumps(payload, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    def _find_entry(
        self, state: FpProcessState, section: str, field_name: str, row_id: int
    ) -> FpFieldEntry | None:
        for entry in state.fields:
            if entry.section == section and entry.field == field_name and entry.row_id == row_id:
                return entry
        return None

    def get_status(
        self,
        process_id: str,
        step_id: str,
        fp_fields: list[dict[str, Any]],
    ) -> dict[str, Any]:
        state = self._ensure_state(process_id)
        filled: list[dict[str, Any]] = []
        pending: list[dict[str, Any]] = []

        filled_keys = {
            _field_key(e.section, e.field, e.row_id) for e in state.fields
        }

        section_d = [e for e in state.fields if e.section == "D"]
        d_row_ids = [e.row_id for e in section_d if e.row_id > 0]
        next_row_id = (max(d_row_ids) + 1) if d_row_ids else 1
        section_d_rows: dict[int, dict[str, str]] = {}
        for entry in section_d:
            rid = entry.row_id if entry.row_id > 0 else 0
            section_d_rows.setdefault(rid, {})[entry.field] = entry.value

        for spec in fp_fields:
            spec_dict = _spec_to_dict(spec)
            is_section_d = spec_dict["section"] == "D"
            rid = next_row_id if is_section_d else 0
            key = _field_key(spec_dict["section"], spec_dict["field"], rid)
            key_zero = _field_key(spec_dict["section"], spec_dict["field"], 0)
            if key in filled_keys or (not is_section_d and key_zero in filled_keys):
                entry = self._find_entry(
                    state,
                    spec_dict["section"],
                    spec_dict["field"],
                    rid if is_section_d else 0,
                )
                if entry:
                    filled.append({**spec_dict, "value": entry.value, "row_id": entry.row_id})
            else:
                pending.append({**spec_dict, "row_id": rid})

        all_filled = [
            {
                "section": e.section,
                "field": e.field,
                "value": e.value,
                "row_id": e.row_id,
                "filled_at": e.filled_at,
                "step_id": e.step_id,
                "fill_type": e.fill_type,
            }
            for e in state.fields
        ]

        return {
            "process_id": normalize_process_id(process_id),
            "current_step_id": step_id,
            "filled_count": len(state.fields),
            "pending_count": len(pending),
            "filled_fields": all_filled,
            "pending_fields": pending,
            "filled_current_step": filled,
            "next_row_id": next_row_id,
            "section_d_rows": [
                {"row_id": rid, "fields": fields}
                for rid, fields in sorted(section_d_rows.items())
                if rid > 0
            ],
        }

    def fill_field(
        self,
        process_id: str,
        section: str,
        field_name: str,
        value: str,
        *,
        operator_confirmed: bool,
        row_id: int = 0,
        step_id: str = "",
        fill_type: str = "",
        source: str = "",
    ) -> dict[str, Any]:
        if not operator_confirmed:
            raise ValueError("Confirme com ask_user antes de preencher.")

        state = self._ensure_state(process_id)
        existing = self._find_entry(state, section, field_name, row_id)
        if existing is not None:
            existing.value = value
            existing.filled_at = ScenarioEngine.get().now().isoformat(timespec="seconds")
            existing.step_id = step_id
            existing.fill_type = fill_type
            existing.confirmed = True
        else:
            state.fields.append(
                FpFieldEntry(
                    section=section,
                    field=field_name,
                    value=value,
                    row_id=row_id,
                    filled_at=ScenarioEngine.get().now().isoformat(timespec="seconds"),
                    step_id=step_id,
                    fill_type=fill_type,
                    confirmed=True,
                )
            )

        self._persist(process_id)
        return {
            "process_id": normalize_process_id(process_id),
            "section": section,
            "field": field_name,
            "value": value,
            "row_id": row_id,
            "filled_count": len(state.fields),
            "source": source,
        }

    def export(self, process_id: str) -> tuple[Path, Path]:
        from tools.tool6_full_FP.pdf_export import write_fp_pdf

        state = self._ensure_state(process_id)
        self._persist(process_id)
        json_path = self._json_path(process_id)
        pdf_path = self._output_dir / f"{normalize_process_id(process_id)}.pdf"
        payload = {
            "process_id": state.process_id,
            "started_at": state.started_at,
            "fields": [asdict(entry) for entry in state.fields],
        }
        write_fp_pdf(payload, pdf_path)
        return json_path, pdf_path

    def to_dict(self, process_id: str) -> dict[str, Any]:
        state = self._ensure_state(process_id)
        return {
            "process_id": state.process_id,
            "started_at": state.started_at,
            "fields": [asdict(entry) for entry in state.fields],
        }

    def needs_date_update(self, process_id: str) -> bool:
        """Verifica se os campos de data precisam ser atualizados."""
        from tools.tool1_monitor_process.scenario_engine import ScenarioEngine
        
        state = self._ensure_state(process_id)
        current_date = ScenarioEngine.get().now().strftime("%d/%m/%Y")
        
        for entry in state.fields:
            if entry.field == "Data" and entry.section == "A":
                stored_date = entry.value
                if stored_date != current_date:
                    return True
        return False
