"""Carrega configuração inicial da planta simulada."""

from __future__ import annotations

import json
from pathlib import Path

import config
from simulation.models import PlantConfig, PlantProcessConfig
from tools.tool1_monitor_process.scenario_engine import normalize_process_id


def load_plant_config(path: Path | None = None) -> PlantConfig:
    config_path = path or (config.SIMULATION_BOOTSTRAP_DIR / "plant_config.json")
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
