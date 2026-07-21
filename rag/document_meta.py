"""Resolução de metadados de documentos do Processo Ouro (procedimento, tipo, nome)."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path

from rag.procedimento import (
    PROCEDIMENTO_DESCONHECIDO,
    extract_procedimento_from_filename,
    extract_procedimento_from_parent_dir,
    extract_procedimento_from_text,
    normalize_procedimento,
)

DOC_TYPE_RT_FP_PDS = "RT_FP_PDS"
DOC_TYPE_IT = "IT"
DOC_TYPE_UNKNOWN = "DESCONHECIDO"

DOC_RT_FP_PDS_PATTERN = re.compile(r"(?i)DOC[_-]?CA[-\s]?(\d{2})[_-]?RT[_-]?FP[_-]?PDS")
DOC_IT_PATTERN = re.compile(r"(?i)^IT[_-]?CA[-\s]?(\d{2})")
FOLDER_CA_PATTERN = re.compile(r"(?i)^CA(\d{2})$")
SENSOR_ID_PATTERN = re.compile(r"SEN-[A-Z0-9-]+")


@dataclass(frozen=True)
class ProcessInfo:
    procedimento: str
    process_name: str
    equipment: list[str]
    sensor_ids: list[str]


@dataclass(frozen=True)
class DocumentMetadata:
    procedimento: str
    doc_type: str
    process_name: str
    file_name: str


def extract_doc_type(file_path: Path | None) -> str:
    """Infere tipo de documento a partir do nome do arquivo."""
    if file_path is None:
        return DOC_TYPE_UNKNOWN

    stem = file_path.stem
    if DOC_RT_FP_PDS_PATTERN.search(stem):
        return DOC_TYPE_RT_FP_PDS
    if DOC_IT_PATTERN.match(stem):
        return DOC_TYPE_IT
    return DOC_TYPE_UNKNOWN


def it_json_path_for_procedimento(docs_root: Path, procedimento: str) -> Path | None:
    """Retorna caminho do IT_CAxx.json na pasta do processo, se existir."""
    path = docs_root / procedimento / f"IT_{procedimento}.json"
    return path if path.is_file() else None


def it_json_path_from_file(file_path: Path | None, docs_root: Path | None = None) -> Path | None:
    """Localiza IT_CAxx.json a partir do arquivo ou da pasta pai."""
    if file_path is None:
        return None

    procedimento = extract_procedimento_from_parent_dir(file_path)
    if procedimento and docs_root is not None:
        candidate = it_json_path_for_procedimento(docs_root, procedimento)
        if candidate:
            return candidate

    parent = file_path.parent
    for name in (f"IT_{parent.name}.json",):
        candidate = parent / name
        if candidate.is_file():
            return candidate
    return None


def _collect_sensor_ids(data: object, found: set[str]) -> None:
    if isinstance(data, dict):
        for key, value in data.items():
            if key in {"id", "sensor_id"} and isinstance(value, str):
                match = SENSOR_ID_PATTERN.search(value)
                if match:
                    found.add(match.group(0))
            _collect_sensor_ids(value, found)
    elif isinstance(data, list):
        for item in data:
            _collect_sensor_ids(item, found)


def load_process_info(it_json_path: Path | None) -> ProcessInfo | None:
    """Carrega nome do processo, equipamentos e sensores do IT_CAxx.json."""
    if it_json_path is None or not it_json_path.is_file():
        return None

    try:
        data = json.loads(it_json_path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return None

    document = data.get("document", {})
    step_name = str(document.get("step_name", "")).strip()
    step_code = str(document.get("step_code", "")).strip()

    procedimento = PROCEDIMENTO_DESCONHECIDO
    if step_code:
        try:
            procedimento = normalize_procedimento(step_code)
        except ValueError:
            pass
    if procedimento == PROCEDIMENTO_DESCONHECIDO:
        try:
            procedimento = normalize_procedimento(it_json_path.stem)
        except ValueError:
            parent = it_json_path.parent.name
            try:
                procedimento = normalize_procedimento(parent)
            except ValueError:
                return None

    equipment_raw = document.get("equipment", [])
    equipment = [str(item) for item in equipment_raw] if isinstance(equipment_raw, list) else []

    sensor_ids: set[str] = set()
    _collect_sensor_ids(data, sensor_ids)

    return ProcessInfo(
        procedimento=procedimento,
        process_name=step_name or procedimento,
        equipment=equipment,
        sensor_ids=sorted(sensor_ids),
    )


def resolve_document_metadata(
    *,
    file_path: Path | None,
    text: str,
    docs_root: Path | None = None,
) -> DocumentMetadata:
    """Resolve metadados completos de um documento para indexação."""
    procedimento = PROCEDIMENTO_DESCONHECIDO
    if file_path is not None:
        from_parent = extract_procedimento_from_parent_dir(file_path)
        if from_parent:
            procedimento = from_parent
        else:
            from_filename = extract_procedimento_from_filename(file_path)
            if from_filename:
                procedimento = from_filename

    if procedimento == PROCEDIMENTO_DESCONHECIDO:
        from_text = extract_procedimento_from_text(text)
        if from_text:
            procedimento = from_text

    doc_type = extract_doc_type(file_path)
    file_name = file_path.name if file_path else "documento"

    process_name = procedimento
    it_path = it_json_path_from_file(file_path, docs_root)
    process_info = load_process_info(it_path)
    if process_info is not None:
        process_name = process_info.process_name

    return DocumentMetadata(
        procedimento=procedimento,
        doc_type=doc_type,
        process_name=process_name,
        file_name=file_name,
    )


def scan_process_folders(docs_root: Path) -> list[Path]:
    """Lista pastas CAxx sob o diretório de documentos."""
    if not docs_root.is_dir():
        return []
    folders: list[Path] = []
    for child in sorted(docs_root.iterdir()):
        if child.is_dir() and FOLDER_CA_PATTERN.match(child.name):
            folders.append(child)
    return folders
