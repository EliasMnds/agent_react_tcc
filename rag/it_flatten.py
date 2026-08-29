"""Flatten determinístico: um chunk de texto por passo IT."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterator

from rag.document_meta import DOC_TYPE_IT
from rag.procedimento import normalize_procedimento


@dataclass(frozen=True)
class StepChunk:
    text: str
    procedimento: str
    process_name: str
    step_id: str
    step_name: str
    file_name: str
    file_path: Path


def _sensor_line(sensor: dict[str, Any]) -> str:
    sid = sensor.get("id") or sensor.get("sensor_id") or ""
    role = sensor.get("role") or ""
    variable = sensor.get("variable") or ""
    threshold = sensor.get("threshold") or sensor.get("decision_threshold") or ""
    parts = [str(sid)]
    if role:
        parts.append(f"({role})")
    if variable:
        parts.append(variable)
    if threshold:
        parts.append(f"limiar {threshold}")
    return " ".join(parts).strip()


def _check_line(check: dict[str, Any]) -> str:
    item = check.get("item") or ""
    expected = check.get("expected") or ""
    if expected:
        return f"{item}: {expected}"
    return str(item)


def _fp_line(field: dict[str, Any]) -> str:
    section = field.get("section") or ""
    name = field.get("field") or ""
    fill_type = field.get("fill_type") or ""
    trigger = field.get("fill_trigger") or ""
    return f"seção {section} / {name} ({fill_type}, {trigger})".strip()


def flatten_step(
    *,
    procedimento: str,
    process_name: str,
    file_name: str,
    file_path: Path,
    sequence_id: str,
    sequence_name: str,
    step: dict[str, Any],
) -> StepChunk:
    step_id = str(step.get("id") or "")
    step_name = str(step.get("name") or "")
    trigger = step.get("trigger") or {}
    sensors = step.get("sensors") or []
    checks = step.get("checks") or []
    fp_fields = step.get("fp_fields") or []
    actions = step.get("actions") or []

    lines = [
        f"{procedimento} — {process_name}",
        f"Sequência {sequence_id} — {sequence_name}",
        f"Passo {step_id} — {step_name}",
    ]
    if trigger:
        ttype = trigger.get("type") or ""
        tdesc = trigger.get("description") or ""
        lines.append(f"Gatilho: {ttype} {tdesc}".strip())
        if trigger.get("sensor_id"):
            lines.append(f"Sensor do gatilho: {trigger['sensor_id']}")
    if sensors:
        lines.append("Sensores: " + "; ".join(_sensor_line(s) for s in sensors if isinstance(s, dict)))
    if actions:
        texts = [a.get("text") for a in actions if isinstance(a, dict) and a.get("text")]
        if texts:
            lines.append("Ações: " + "; ".join(str(t) for t in texts[:6]))
    if checks:
        lines.append("Checks: " + "; ".join(_check_line(c) for c in checks if isinstance(c, dict)))
    if fp_fields:
        lines.append("FP: " + "; ".join(_fp_line(f) for f in fp_fields if isinstance(f, dict)))

    return StepChunk(
        text="\n".join(lines),
        procedimento=procedimento,
        process_name=process_name,
        step_id=step_id,
        step_name=step_name,
        file_name=file_name,
        file_path=file_path,
    )


def iter_it_steps(data: dict[str, Any]) -> Iterator[tuple[str, str, dict[str, Any]]]:
    for sequence in data.get("sequences") or []:
        if not isinstance(sequence, dict):
            continue
        seq_id = str(sequence.get("id") or "")
        seq_name = str(sequence.get("name") or "")
        for step in sequence.get("steps") or []:
            if isinstance(step, dict):
                yield seq_id, seq_name, step


def flatten_it_json(path: Path) -> list[StepChunk]:
    data = json.loads(path.read_text(encoding="utf-8"))
    document = data.get("document") or {}
    process_name = str(document.get("step_name") or path.stem)
    try:
        procedimento = normalize_procedimento(document.get("step_code") or path.stem)
    except ValueError:
        procedimento = path.parent.name.upper()
    chunks: list[StepChunk] = []
    for seq_id, seq_name, step in iter_it_steps(data):
        chunks.append(
            flatten_step(
                procedimento=procedimento,
                process_name=process_name,
                file_name=path.name,
                file_path=path,
                sequence_id=seq_id,
                sequence_name=seq_name,
                step=step,
            )
        )
    return chunks


def flatten_docs_dir(docs_dir: Path) -> list[StepChunk]:
    chunks: list[StepChunk] = []
    for path in sorted(docs_dir.glob("**/IT_CA*.json")):
        chunks.extend(flatten_it_json(path))
    return chunks


def chunk_by_step_id(chunks: list[StepChunk], step_id: str) -> StepChunk | None:
    for chunk in chunks:
        if chunk.step_id == step_id:
            return chunk
    return None


def format_citation(*, file_name: str, step_id: str = "") -> str:
    """Citação curta para observation e fala do agente (ex.: IT_CA01.json · A.2)."""
    name = (file_name or "").strip() or "desconhecido"
    step = (step_id or "").strip()
    if step:
        return f"{name} · {step}"
    return name


def truncate_chunk_text(text: str, limit: int = 200) -> str:
    cleaned = (text or "").strip()
    if len(cleaned) <= limit:
        return cleaned
    return cleaned[: limit - 3].rstrip() + "..."
