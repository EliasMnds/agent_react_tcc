"""Precision/recall de campos FP vs ground truth (E4-T4 / E6-T4)."""

from __future__ import annotations

from typing import Any


def _key(entry: dict[str, Any]) -> tuple[str, str, int]:
    return (
        str(entry.get("section") or ""),
        str(entry.get("field") or ""),
        int(entry.get("row_id") or 0),
    )


def evaluate_fp(actual: dict[str, Any], expected: dict[str, Any]) -> dict[str, Any]:
    actual_fields = list(actual.get("fields") or [])
    expected_fields = list(expected.get("fields") or [])
    actual_map = {_key(e): e for e in actual_fields}
    expected_map = {_key(e): e for e in expected_fields}

    matched: list[str] = []
    missing: list[str] = []
    extra: list[str] = []
    value_mismatch: list[str] = []

    for key, exp in expected_map.items():
        label = f"{key[0]}/{key[1]}#{key[2]}"
        got = actual_map.get(key)
        if got is None:
            missing.append(label)
            continue
        want = str(exp.get("value") or "")
        have = str(got.get("value") or "")
        if want and have != want:
            value_mismatch.append(label)
            continue
        matched.append(label)

    for key in actual_map:
        if key not in expected_map:
            extra.append(f"{key[0]}/{key[1]}#{key[2]}")

    n_exp = len(expected_map) or 1
    n_act = len(actual_map) or 1
    recall = len(matched) / n_exp
    precision = len(matched) / n_act if actual_map else 0.0
    return {
        "precision": precision,
        "recall": recall,
        "matched": matched,
        "missing": missing,
        "extra": extra,
        "value_mismatch": value_mismatch,
        "expected_count": len(expected_map),
        "actual_count": len(actual_map),
    }
