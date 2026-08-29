"""Carrega configuração inicial da planta simulada."""

from __future__ import annotations

import json
import os
from pathlib import Path

import config
from simulation.models import PlantConfig, PlantProcessConfig
from tools.tool1_monitor_process.scenario_engine import normalize_process_id


def resolve_plant_config_path(spec: str | None = None) -> Path:
    """
    Resolve JSON da planta.

    Aceita caminho absoluto/relativo, nome de arquivo em bootstrap/,
    ou atalho 'banca' → plant_config.banca.json.
    """
    raw = (spec or os.getenv("PLANT_CONFIG") or "").strip()
    bootstrap = config.SIMULATION_BOOTSTRAP_DIR
    default = bootstrap / "plant_config.json"
    if not raw:
        return default

    path = Path(raw)
    if path.is_file():
        return path.resolve()

    in_bootstrap = bootstrap / raw
    if in_bootstrap.is_file():
        return in_bootstrap.resolve()

    alias = raw.lower().removesuffix(".json")
    if alias.startswith("plant_config."):
        alias = alias.removeprefix("plant_config.")
    named = bootstrap / f"plant_config.{alias}.json"
    if named.is_file():
        return named.resolve()

    bare = bootstrap / f"{raw}.json"
    if bare.is_file():
        return bare.resolve()

    return default


def load_plant_config(path: Path | None = None) -> PlantConfig:
    config_path = path or resolve_plant_config_path()
    raw = json.loads(config_path.read_text(encoding="utf-8"))
    processes = []
    for entry in raw.get("processes", []):
        pid = normalize_process_id(entry["process_id"])
        profile = entry.get("profile") or f"{pid}/default"
        processes.append(
            PlantProcessConfig(
                process_id=pid,
                status=entry.get("status", "active"),
                profile=profile,
            )
        )
    return PlantConfig(processes=processes)
