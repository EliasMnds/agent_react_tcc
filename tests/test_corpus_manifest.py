"""Manifesto SHA256 do corpus IT JSON (E5-T1)."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from corpus_manifest import PROCESS_IDS, check_manifest, load_manifest, sha256_file  # noqa: E402


def test_corpus_manifest_check_passes() -> None:
    errors = check_manifest()
    assert errors == []


def test_ten_it_hashes_match_files() -> None:
    manifest = load_manifest()
    entries = {e["process_id"]: e for e in manifest["entries"]}
    assert set(entries) == set(PROCESS_IDS)
    for process_id in PROCESS_IDS:
        rel = entries[process_id]["it_json"]["path"]
        expected = entries[process_id]["it_json"]["sha256"]
        actual = sha256_file(ROOT / rel)
        assert actual == expected
        for key in ("rt_fp_pds_pdf", "it_pdf"):
            meta = entries[process_id][key]
            if meta["status"] == "presente":
                assert (ROOT / meta["path"]).is_file()
                assert sha256_file(ROOT / meta["path"]) == meta["sha256"]
            else:
                assert meta["status"] == "ausente"
