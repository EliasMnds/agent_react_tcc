"""Testes de perfis YAML de simulação (E1-T2)."""

from __future__ import annotations

from pathlib import Path

import pytest

from simulation.models import PlantConfig, PlantProcessConfig
from simulation.profile_loader import ProfileLoader


@pytest.fixture
def profiles_dir() -> Path:
    return Path(__file__).resolve().parents[1] / "simulation" / "profiles"


def test_load_bearing_overheat_profile(profiles_dir: Path) -> None:
    loader = ProfileLoader(profiles_dir=profiles_dir)
    profile = loader.load("CA02/bearing_overheat")
    assert profile.name == "bearing_overheat"
    assert "SEN-BRT-02" in profile.sensor_overrides
    override = profile.sensor_overrides["SEN-BRT-02"]
    assert override.value == 71.0
    assert override.status == "warning"


def test_for_process_uses_plant_config_profile(profiles_dir: Path) -> None:
    loader = ProfileLoader(profiles_dir=profiles_dir)
    plant = PlantConfig(
        processes=[
            PlantProcessConfig(process_id="CA02", status="active", profile="CA02/bearing_overheat"),
        ]
    )
    profile = loader.for_process("CA02", plant)
    assert profile.sensor_overrides["SEN-BRT-02"].status == "warning"


def test_missing_profile_returns_empty_overrides(profiles_dir: Path) -> None:
    loader = ProfileLoader(profiles_dir=profiles_dir)
    profile = loader.load("CA99/nonexistent")
    assert profile.sensor_overrides == {}
