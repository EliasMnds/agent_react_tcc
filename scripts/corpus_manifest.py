#!/usr/bin/env python3
"""Gera e valida o manifesto SHA256 do corpus RAG (IT JSON)."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import date
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

MANIFEST_PATH = ROOT / "data" / "CORPUS_MANIFEST.json"
DOCS_DIR = ROOT / "data" / "processo_ouro"
PROCESS_IDS = [f"CA{i:02d}" for i in range(1, 11)]
NOTE = "PDFs não versionados; RAG MVP = IT JSON."


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(65536), b""):
            digest.update(block)
    return digest.hexdigest()


def _rel(path: Path) -> str:
    return path.relative_to(ROOT).as_posix()


def _pdf_entry(folder: Path, filename: str) -> dict[str, str]:
    path = folder / filename
    if path.is_file():
        return {
            "status": "presente",
            "path": _rel(path),
            "sha256": sha256_file(path),
        }
    return {"status": "ausente"}


def build_manifest() -> dict[str, Any]:
    entries: list[dict[str, Any]] = []
    for process_id in PROCESS_IDS:
        folder = DOCS_DIR / process_id
        it_path = folder / f"IT_{process_id}.json"
        if not it_path.is_file():
            raise FileNotFoundError(f"IT JSON ausente: {_rel(it_path)}")
        entries.append(
            {
                "process_id": process_id,
                "it_json": {
                    "path": _rel(it_path),
                    "sha256": sha256_file(it_path),
                },
                "rt_fp_pds_pdf": _pdf_entry(folder, f"DOC_{process_id}_RT_FP_PDS.pdf"),
                "it_pdf": _pdf_entry(folder, f"IT_{process_id}.pdf"),
                "note": NOTE,
            }
        )
    return {
        "note": NOTE,
        "generated_at": date.today().isoformat(),
        "entries": entries,
    }


def load_manifest(path: Path = MANIFEST_PATH) -> dict[str, Any]:
    if not path.is_file():
        raise FileNotFoundError(f"Manifesto não encontrado: {_rel(path)}")
    return json.loads(path.read_text(encoding="utf-8"))


def write_manifest(path: Path = MANIFEST_PATH) -> dict[str, Any]:
    manifest = build_manifest()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return manifest


def check_manifest(path: Path = MANIFEST_PATH) -> list[str]:
    manifest = load_manifest(path)
    errors: list[str] = []
    entries = manifest.get("entries") or []
    found = {str(entry.get("process_id")): entry for entry in entries if isinstance(entry, dict)}

    for process_id in PROCESS_IDS:
        entry = found.get(process_id)
        if entry is None:
            errors.append(f"{process_id}: entrada ausente no manifesto")
            continue
        it_meta = entry.get("it_json") or {}
        rel = it_meta.get("path")
        expected = it_meta.get("sha256")
        if not rel or not expected:
            errors.append(f"{process_id}: it_json incompleto no manifesto")
            continue
        it_path = ROOT / str(rel)
        if not it_path.is_file():
            errors.append(f"{process_id}: arquivo ausente ({rel})")
            continue
        actual = sha256_file(it_path)
        if actual != expected:
            errors.append(f"{process_id}: SHA256 divergente ({rel})")

        for key in ("rt_fp_pds_pdf", "it_pdf"):
            pdf_meta = entry.get(key) or {}
            status = pdf_meta.get("status")
            if status == "presente":
                pdf_rel = pdf_meta.get("path")
                pdf_hash = pdf_meta.get("sha256")
                pdf_path = ROOT / str(pdf_rel) if pdf_rel else None
                if pdf_path is None or not pdf_path.is_file():
                    errors.append(f"{process_id}: {key} marcado presente mas arquivo ausente")
                elif pdf_hash and sha256_file(pdf_path) != pdf_hash:
                    errors.append(f"{process_id}: {key} SHA256 divergente")
            elif status not in {"ausente", "presente"}:
                errors.append(f"{process_id}: {key} status inválido ({status!r})")

    extra = set(found) - set(PROCESS_IDS)
    if extra:
        errors.append(f"entradas extras no manifesto: {', '.join(sorted(extra))}")
    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description="Manifesto SHA256 do corpus RAG (IT JSON).")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--check", action="store_true", help="Valida hashes no repo (padrão).")
    group.add_argument("--write", action="store_true", help="Regenera data/CORPUS_MANIFEST.json.")
    args = parser.parse_args()

    try:
        if args.write:
            manifest = write_manifest()
            print(f"Manifesto gravado: {_rel(MANIFEST_PATH)} ({len(manifest['entries'])} processos)")
            return 0
        errors = check_manifest()
    except (FileNotFoundError, json.JSONDecodeError, OSError) as exc:
        print(f"Erro: {exc}", file=sys.stderr)
        return 1

    if errors:
        print("Manifesto inválido:", file=sys.stderr)
        for item in errors:
            print(f"  - {item}", file=sys.stderr)
        return 1

    print(f"OK: {len(PROCESS_IDS)} ITs conferidos em {_rel(MANIFEST_PATH)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
