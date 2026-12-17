"""Carrega perfis YAML de simulação."""

from __future__ import annotations

from pathlib import Path

import yaml

import config
from simulation.models import (
    PlantConfig,
    PlantProcessConfig,
    ScheduledEvent,
    SensorOverride,
    SimulationProfile,
)
from tools.tool1_monitor_process.scenario_engine import normalize_process_id


class ProfileLoader:
    """Resolve perfis declarativos por processo."""

    def __init__(self, profiles_dir: Path | None = None) -> None:
        self._profiles_dir = profiles_dir or (Path(__file__).parent / "profiles")
        self._cache: dict[str, SimulationProfile] = {}

    def _profile_path(self, profile_ref: str) -> Path:
        if "/" in profile_ref:
            process_part, name = profile_ref.split("/", 1)
            return self._profiles_dir / process_part / f"{name}.yaml"
        return self._profiles_dir / f"{profile_ref}.yaml"

    def load(self, profile_ref: str) -> SimulationProfile:
        if profile_ref in self._cache:
            return self._cache[profile_ref]

        path = self._profile_path(profile_ref)
        if not path.is_file():
            return SimulationProfile(name=profile_ref.split("/")[-1])

        raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        overrides: dict[str, SensorOverride] = {}
        for sensor_id, payload in (raw.get("sensor_overrides") or {}).items():
            overrides[sensor_id] = SensorOverride(
                value=float(payload["value"]) if payload.get("value") is not None else None,
                status=payload.get("status"),
                expected_range=payload.get("expected_range"),
                unit=payload.get("unit"),
                sensor_name=payload.get("sensor_name"),
            )

        scheduled_events: list[ScheduledEvent] = []
        for entry in raw.get("scheduled_events") or []:
            sensor_override = None
            override_raw = entry.get("sensor_override")
            if override_raw:
                sensor_override = SensorOverride(
                    value=float(override_raw["value"])
                    if override_raw.get("value") is not None
                    else None,
                    status=override_raw.get("status"),
                    expected_range=override_raw.get("expected_range"),
                    unit=override_raw.get("unit"),
                    sensor_name=override_raw.get("sensor_name"),
                )
            scheduled_events.append(
                ScheduledEvent(
                    at_step=str(entry.get("at_step", "")),
                    event_type=str(entry.get("type", "")),
                    payload=dict(entry.get("payload") or {}),
                    sensor_id=str(entry.get("sensor_id", "")),
                    sensor_override=sensor_override,
                )
            )

        seed_raw = raw.get("seed")
        seed = int(seed_raw) if seed_raw is not None and str(seed_raw).strip() != "" else None
        profile = SimulationProfile(
            name=str(raw.get("name", profile_ref.split("/")[-1])),
            description=str(raw.get("description", "")),
            sensor_overrides=overrides,
            scheduled_events=scheduled_events,
            scenario_start=str(raw.get("scenario_start", "") or ""),
            seed=seed,
        )
        self._cache[profile_ref] = profile
        return profile

    def for_process(self, process_id: str, plant: PlantConfig) -> SimulationProfile:
        pid = normalize_process_id(process_id)
        profile_ref = ""
        for entry in plant.processes:
            if normalize_process_id(entry.process_id) == pid:
                profile_ref = entry.profile or f"{pid}/default"
                break
        if not profile_ref:
            profile_ref = f"{pid}/default"
        return self.load(profile_ref)


BANCA_OPEN_PROFILE = "CA01/banca_open"


def banca_opening_plant(plant: PlantConfig) -> PlantConfig:
    """CA01 no perfil de abertura da demonstração. O pack em disco permanece o da avaliação."""
    return PlantConfig(
        processes=[
            PlantProcessConfig(
                entry.process_id,
                entry.status,
                BANCA_OPEN_PROFILE
                if normalize_process_id(entry.process_id) == "CA01"
                else entry.profile,
            )
            for entry in plant.processes
        ]
    )


def get_profile_loader(profiles_dir: Path | None = None) -> ProfileLoader:
    return ProfileLoader(profiles_dir=profiles_dir)
