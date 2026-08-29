"""Catálogo de sensores indexado a partir dos ITs e bootstrap."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import config
from simulation.models import SensorCatalogEntry, SensorDefault, StepSensorContext
from simulation.step_context import build_step_sensor_context, collect_step_sensor_texts
from tools.tool1_monitor_process.scenario_engine import CENARIOS_DIR, normalize_process_id


class SensorCatalog:
    """Index IT-first de metadados e defaults de sensores."""

    def __init__(
        self,
        *,
        scenarios_dir: Path | None = None,
        defaults_path: Path | None = None,
    ) -> None:
        self._scenarios_dir = scenarios_dir or CENARIOS_DIR
        self._defaults_path = defaults_path or (
            config.SIMULATION_BOOTSTRAP_DIR / "sensor_defaults.json"
        )
        self._entries: dict[str, SensorCatalogEntry] | None = None
        self._defaults: dict[str, SensorDefault] | None = None
        self._process_sensor_ids: dict[str, list[str]] | None = None
        self._step_contexts: dict[tuple[str, str, str], StepSensorContext] | None = None

    def _load_defaults(self) -> dict[str, SensorDefault]:
        if self._defaults is not None:
            return self._defaults

        raw = json.loads(self._defaults_path.read_text(encoding="utf-8"))
        defaults: dict[str, SensorDefault] = {}
        for sensor_id, payload in raw.items():
            if sensor_id.startswith("_"):
                continue
            defaults[sensor_id] = SensorDefault(
                process_id=payload["process_id"],
                sensor_name=payload["sensor_name"],
                value=float(payload["value"]),
                unit=payload.get("unit", ""),
                expected_range=payload.get("expected_range", ""),
                status=payload.get("status", "normal"),
            )
        self._defaults = defaults
        return defaults

    def _build_index(self) -> dict[str, SensorCatalogEntry]:
        defaults = self._load_defaults()
        entries: dict[str, SensorCatalogEntry] = {}
        process_ids: dict[str, list[str]] = {}
        step_contexts: dict[tuple[str, str, str], StepSensorContext] = {}

        for path in sorted(self._scenarios_dir.glob("IT_CA*.json")):
            process_id = normalize_process_id(path.stem.replace("IT_", ""))
            data = json.loads(path.read_text(encoding="utf-8"))
            process_sensor_list: list[str] = []

            for sequence in data.get("sequences", []):
                for step in sequence.get("steps", []):
                    step_id = str(step.get("id", ""))
                    checks = step.get("checks") or []
                    for sensor in step.get("sensors") or []:
                        sensor_id = sensor.get("id", "")
                        if not sensor_id:
                            continue

                        if sensor_id not in process_sensor_list:
                            process_sensor_list.append(sensor_id)

                        step_contexts[(process_id, step_id, sensor_id)] = (
                            build_step_sensor_context(
                                process_id=process_id,
                                step_id=step_id,
                                sensor=sensor,
                                checks=checks,
                            )
                        )

                        texts = collect_step_sensor_texts(sensor, checks)
                        if sensor_id in entries:
                            entry = entries[sensor_id]
                            merged = list(entry.thresholds_text)
                            for text in texts:
                                if text not in merged:
                                    merged.append(text)
                            entries[sensor_id] = SensorCatalogEntry(
                                sensor_id=sensor_id,
                                process_id=entry.process_id,
                                variable=entry.variable or str(sensor.get("variable", "")),
                                role=entry.role or str(sensor.get("role", "")),
                                thresholds_text=merged,
                                default=entry.default,
                            )
                        else:
                            entries[sensor_id] = SensorCatalogEntry(
                                sensor_id=sensor_id,
                                process_id=process_id,
                                variable=str(sensor.get("variable", "")),
                                role=str(sensor.get("role", "")),
                                thresholds_text=texts,
                                default=defaults.get(sensor_id),
                            )

            process_ids[process_id] = process_sensor_list

        for sensor_id, default in defaults.items():
            if sensor_id not in entries:
                entries[sensor_id] = SensorCatalogEntry(
                    sensor_id=sensor_id,
                    process_id=default.process_id,
                    variable=default.sensor_name,
                    thresholds_text=[],
                    default=default,
                )
            pid = normalize_process_id(default.process_id)
            sensor_list = process_ids.setdefault(pid, [])
            if sensor_id not in sensor_list:
                sensor_list.append(sensor_id)

        self._process_sensor_ids = process_ids
        self._step_contexts = step_contexts
        return entries

    def _ensure_loaded(self) -> None:
        if self._entries is None:
            self._entries = self._build_index()

    @property
    def entries(self) -> dict[str, SensorCatalogEntry]:
        self._ensure_loaded()
        assert self._entries is not None
        return self._entries

    def get(self, sensor_id: str) -> SensorCatalogEntry | None:
        return self.entries.get(sensor_id)

    def get_process_sensor_ids(self, process_id: str) -> list[str]:
        self._ensure_loaded()
        assert self._process_sensor_ids is not None
        pid = normalize_process_id(process_id)
        return list(self._process_sensor_ids.get(pid, []))

    def get_step_context(
        self,
        process_id: str,
        step_id: str,
        sensor_id: str,
    ) -> StepSensorContext | None:
        self._ensure_loaded()
        assert self._step_contexts is not None
        return self._step_contexts.get(
            (normalize_process_id(process_id), step_id, sensor_id)
        )
