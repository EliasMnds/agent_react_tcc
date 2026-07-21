"""Catálogo-resumo do corpus RAG para o reasoning do agente."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from rag.config import get_settings
from rag.document_meta import (
    DOC_TYPE_IT,
    DOC_TYPE_RT_FP_PDS,
    load_process_info,
    scan_process_folders,
)

CORPUS_CATALOG_FILENAME = "corpus_catalog.json"

DOC_TYPE_SUMMARIES = {
    DOC_TYPE_RT_FP_PDS: (
        "RT (Roteiro de Processo): objetivo, pré-requisitos, sequência operacional "
        "em macro-etapas e parâmetros de controle. "
        "FP (Folha de Processo): formulário de campo com checklist pré-início, "
        "log de recebimento, controle, VCQ e notas do turno. "
        "PDS (Painel de Dados de Sensores): sensores automáticos com faixas normal/alerta/crítico, "
        "ações e fonte SCADA/LIMS."
    ),
    DOC_TYPE_IT: (
        "IT (Instrução de Trabalho v2.0): manual de execução detalhado com sequências A–F, "
        "micro-passos numerados, gatilhos, durações (min/típico/máx), sensores por passo, "
        "ações, verificações e campos da FP a preencher."
    ),
}


def corpus_catalog_path(chroma_path: Path) -> Path:
    return chroma_path / CORPUS_CATALOG_FILENAME


def _expected_files(procedimento: str) -> dict[str, str]:
    return {
        DOC_TYPE_RT_FP_PDS: f"DOC_{procedimento}_RT_FP_PDS.pdf",
        DOC_TYPE_IT: f"IT_{procedimento}.pdf",
    }


def _build_doc_summary(
    *,
    doc_type: str,
    process_name: str,
    sensor_ids: list[str],
    equipment: list[str],
) -> str:
    base = DOC_TYPE_SUMMARIES.get(doc_type, "Documento operacional do processo.")
    parts = [f"{base} Processo: {process_name}."]
    if sensor_ids and doc_type in {DOC_TYPE_RT_FP_PDS, DOC_TYPE_IT}:
        parts.append(f"Sensores referenciados: {', '.join(sensor_ids[:8])}.")
    if equipment:
        parts.append(f"Equipamentos: {', '.join(equipment[:4])}.")
    return " ".join(parts)


def build_corpus_catalog(docs_root: Path, indexed_files: list[Path] | None = None) -> dict[str, Any]:
    """Monta catálogo por CAxx a partir das pastas e arquivos indexados."""
    indexed_by_proc: dict[str, dict[str, str]] = {}
    if indexed_files:
        for file_path in indexed_files:
            for part in file_path.parts:
                if part.upper().startswith("CA") and len(part) == 4 and part[2:].isdigit():
                    proc = part.upper()
                    indexed_by_proc.setdefault(proc, {})[file_path.name] = file_path.name
                    break

    catalog: dict[str, Any] = {}
    for folder in scan_process_folders(docs_root):
        procedimento = folder.name.upper()
        it_path = folder / f"IT_{procedimento}.json"
        process_info = load_process_info(it_path if it_path.is_file() else None)

        process_name = process_info.process_name if process_info else procedimento
        sensor_ids = process_info.sensor_ids if process_info else []
        equipment = process_info.equipment if process_info else []

        documents: list[dict[str, str]] = []
        expected = _expected_files(procedimento)
        proc_indexed = indexed_by_proc.get(procedimento, {})

        for doc_type, default_file in expected.items():
            actual_file = default_file
            for indexed_name in proc_indexed:
                upper_name = indexed_name.upper()
                if doc_type == DOC_TYPE_RT_FP_PDS and "RT_FP_PDS" in upper_name:
                    actual_file = indexed_name
                    break
                if doc_type == DOC_TYPE_IT and upper_name.startswith("IT_"):
                    actual_file = indexed_name
                    break

            documents.append(
                {
                    "doc_type": doc_type,
                    "file": actual_file,
                    "summary": _build_doc_summary(
                        doc_type=doc_type,
                        process_name=process_name,
                        sensor_ids=sensor_ids,
                        equipment=equipment,
                    ),
                }
            )

        catalog[procedimento] = {
            "process_name": process_name,
            "documents": documents,
        }

    return catalog


def save_corpus_catalog(chroma_path: Path, catalog: dict[str, Any]) -> None:
    chroma_path.mkdir(parents=True, exist_ok=True)
    corpus_catalog_path(chroma_path).write_text(
        json.dumps(catalog, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def load_corpus_catalog(chroma_path: Path | None = None) -> dict[str, Any]:
    settings = get_settings()
    path = corpus_catalog_path(chroma_path or settings.chroma_path)
    if not path.is_file():
        return {}

    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return {}

    return data if isinstance(data, dict) else {}


def format_catalog_for_prompt(catalog: dict[str, Any]) -> str:
    """Formata catálogo compacto para injeção no system prompt."""
    if not catalog:
        return ""

    lines = [
        "Base de conhecimento disponível via consult_manual (documentos indexados no RAG):",
    ]
    for procedimento in sorted(catalog):
        entry = catalog[procedimento]
        if not isinstance(entry, dict):
            continue
        process_name = entry.get("process_name", procedimento)
        docs = entry.get("documents", [])
        doc_bits: list[str] = []
        for doc in docs:
            if not isinstance(doc, dict):
                continue
            doc_type = doc.get("doc_type", "?")
            short = {
                DOC_TYPE_RT_FP_PDS: "RT+FP+PDS (roteiro, folha de campo, sensores)",
                DOC_TYPE_IT: "IT (passo a passo A–F)",
            }.get(doc_type, doc_type)
            doc_bits.append(short)
        joined = " + ".join(doc_bits) if doc_bits else "sem documentos catalogados"
        lines.append(f"- {procedimento} ({process_name}): {joined}")

    lines.append(
        "Use consult_manual para detalhes dos manuais RT/FP/PDS/IT. "
        "O roteiro operacional em tempo real vem de monitor_process. "
        "Use get_current_time para horário absoluto comparável a started_at. "
        "Use get_fp_status, fill_fp_field e export_fp para preenchimento e exportação da Folha de Processo."
    )
    return "\n".join(lines)
