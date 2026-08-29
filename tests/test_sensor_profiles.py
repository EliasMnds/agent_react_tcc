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


def test_all_default_profiles_exist(profiles_dir: Path) -> None:
    loader = ProfileLoader(profiles_dir=profiles_dir)
    for index in range(1, 11):
        pid = f"CA{index:02d}"
        profile = loader.load(f"{pid}/default")
        assert profile.name == "default"
        assert profile.description
        assert profile.seed == 1
        assert profile.scenario_start.startswith("2026-")


def test_ca03_oil_overheat_override(profiles_dir: Path) -> None:
    loader = ProfileLoader(profiles_dir=profiles_dir)
    profile = loader.load("CA03/oil_overheat")
    override = profile.sensor_overrides["SEN-CON-02"]
    assert override.value == 68.0
    assert override.status == "warning"


def test_anomaly_profiles_apply_warning() -> None:
    from datetime import datetime

    from simulation.engine import SimulationEngine, inject_for_tests
    from simulation.scenario_runner import plant_for_process_profile, snapshot_eval

    SimulationEngine.reset()
    start = datetime(2026, 7, 12, 6, 0, 0)

    class Clock:
        def now(self) -> datetime:
            return start

    cases = [
        ("CA02", "bearing_overheat", "SEN-BRT-02"),
        ("CA03", "oil_overheat", "SEN-CON-02"),
    ]
    for process_id, profile, sensor_id in cases:
        SimulationEngine.reset()
        plant = plant_for_process_profile(process_id, profile)
        sim = inject_for_tests(now_fn=Clock().now, plant=plant)
        sim.ensure_process(process_id)
        sim.tick_all()
        reading = next(
            r for r in sim.get_sensor_readings(process_id).readings if r.sensor_id == sensor_id
        )
        assert reading.status == "warning", process_id
    SimulationEngine.reset()


def test_profile_determinism_same_clock() -> None:
    from datetime import datetime

    from simulation.engine import SimulationEngine, inject_for_tests
    from simulation.scenario_runner import plant_for_process_profile

    start = datetime(2026, 7, 12, 6, 0, 0)

    class Clock:
        def now(self) -> datetime:
            return start

    plant = plant_for_process_profile("CA02", "bearing_overheat")
    values = []
    for _ in range(2):
        SimulationEngine.reset()
        sim = inject_for_tests(now_fn=Clock().now, plant=plant)
        sim.ensure_process("CA02")
        sim.tick_all()
        brt = next(
            r for r in sim.get_sensor_readings("CA02").readings if r.sensor_id == "SEN-BRT-02"
        )
        values.append((brt.value, brt.status))
    SimulationEngine.reset()
    assert values[0] == values[1]


def test_run_scenario_eval_snapshot() -> None:
    from simulation.scenario_runner import plant_for_process_profile, snapshot_eval

    plant = plant_for_process_profile("CA02", "bearing_overheat")
    payload = snapshot_eval(plant=plant, ticks=1)
    assert payload["monitor"]["processes"][0]["process_id"] == "CA02"
    readings = payload["sensors"]["CA02"]["readings"]
    brt = next(r for r in readings if r["sensor_id"] == "SEN-BRT-02")
    assert brt["status"] == "warning"
