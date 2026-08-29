"""Carrega e valida cenários gold (E6-T1)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[1]
GOLD_DIR = ROOT / "evaluation" / "scenarios" / "gold"
REQUIRED = ("id", "description", "plant", "it_ref", "expectations")
EXPECTATION_TYPES = frozenset(
    {
        "plant_attention",
        "sensor_status",
        "notify",
        "notify_suppressed",
        "tool_called",
        "fp_filled",
        "fp_rows",
        "rag_flatten",
        "step_id",
    }
)


def gold_paths(directory: Path = GOLD_DIR) -> list[Path]:
    return sorted(directory.glob("*.yaml")) + sorted(directory.glob("*.yml"))


def load_gold_file(path: Path) -> dict[str, Any]:
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"{path.name}: YAML deve ser um objeto")
    missing = [key for key in REQUIRED if not data.get(key)]
    if missing:
        raise ValueError(f"{path.name}: faltando {', '.join(missing)}")
    expectations = data.get("expectations") or []
    if not isinstance(expectations, list) or not expectations:
        raise ValueError(f"{path.name}: expectations vazio")
    for idx, exp in enumerate(expectations):
        if not isinstance(exp, dict) or exp.get("type") not in EXPECTATION_TYPES:
            raise ValueError(f"{path.name}: expectation[{idx}] tipo inválido")
    data.setdefault("setup", [])
    data.setdefault("max_ticks", 1)
    data["path"] = str(path)
    return data


def load_all_gold(directory: Path = GOLD_DIR) -> list[dict[str, Any]]:
    files = gold_paths(directory)
    if not files:
        raise FileNotFoundError(f"Nenhum gold YAML em {directory}")
    scenarios = [load_gold_file(path) for path in files]
    ids = [s["id"] for s in scenarios]
    dupes = {i for i in ids if ids.count(i) > 1}
    if dupes:
        raise ValueError(f"ids gold duplicados: {', '.join(sorted(dupes))}")
    return scenarios
