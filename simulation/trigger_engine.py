"""Avalia gatilhos IT e perfis YAML, emitindo eventos simulados."""

from __future__ import annotations

import re
from dataclasses import replace
from typing import TYPE_CHECKING

from simulation.models import SimEvent, SimulationProfile

if TYPE_CHECKING:
    from simulation.engine import SimulationEngine


class TriggerEngine:
    """Avalia gatilhos por processo e popula a EventQueue."""

    def __init__(self) -> None:
        self._fired_keys: set[str] = set()
        self._last_step_id: dict[str, str] = {}
        self._last_sensor_status: dict[str, str] = {}

    def reset(self) -> None:
        self._fired_keys.clear()
        self._last_step_id.clear()
        self._last_sensor_status.clear()

    def evaluate(self, engine: SimulationEngine) -> None:
        for entry in engine.plant.processes:
            if engine.scenario.runtime_status(entry.process_id) != "active":
                continue
            self._evaluate_process(engine, entry.process_id)

    def _evaluate_process(self, engine: SimulationEngine, process_id: str) -> None:
        scenario = engine.scenario
        current_step_id = scenario.get_current_step_id(process_id)
        if not current_step_id:
            return

        profile = engine._profile_for(process_id)
        current_step = scenario.get_current_step(process_id)
        trigger = current_step.get("trigger") or {}
        now_iso = engine.now().isoformat(timespec="seconds")

        self._evaluate_step_completion(
            engine,
            process_id,
            current_step_id,
            current_step,
            now_iso,
        )
        self._evaluate_fixed_time(
            engine,
            process_id,
            current_step_id,
            trigger,
            now_iso,
        )
        self._evaluate_scheduled_events(
            engine,
            process_id,
            current_step_id,
            profile,
            now_iso,
        )
        self._evaluate_vehicle_event_fallback(
            engine,
            process_id,
            current_step_id,
            trigger,
            profile,
            now_iso,
        )
        self._evaluate_sensor_status_transitions(
            engine,
            process_id,
            current_step_id,
            profile,
            now_iso,
        )

    def _emit(
        self,
        engine: SimulationEngine,
        *,
        process_id: str,
        event_type: str,
        payload: dict,
        created_at: str,
        dedup_key: str,
    ) -> None:
        if dedup_key in self._fired_keys:
            return
        self._fired_keys.add(dedup_key)
        engine._events.push(
            SimEvent(
                process_id=process_id,
                event_type=event_type,
                payload=payload,
                created_at=created_at,
            )
        )

    def _evaluate_step_completion(
        self,
        engine: SimulationEngine,
        process_id: str,
        current_step_id: str,
        current_step: dict,
        now_iso: str,
    ) -> None:
        previous = self._last_step_id.get(process_id)
        if previous and previous != current_step_id:
            trigger = current_step.get("trigger") or {}
            dedup_key = f"{process_id}:step_completion:{previous}->{current_step_id}"
            self._emit(
                engine,
                process_id=process_id,
                event_type="step_completion",
                payload={
                    "previous_step_id": previous,
                    "current_step_id": current_step_id,
                    "description": trigger.get("description", ""),
                    "prerequisite": trigger.get("prerequisite", previous),
                },
                created_at=now_iso,
                dedup_key=dedup_key,
            )
        self._last_step_id[process_id] = current_step_id

    def _evaluate_fixed_time(
        self,
        engine: SimulationEngine,
        process_id: str,
        current_step_id: str,
        trigger: dict,
        now_iso: str,
    ) -> None:
        if trigger.get("type") != "fixed_time":
            return
        scheduled_time = _parse_fixed_time(trigger.get("example", ""))
        dedup_key = f"{process_id}:fixed_time:{current_step_id}"
        self._emit(
            engine,
            process_id=process_id,
            event_type="fixed_time",
            payload={
                "step_id": current_step_id,
                "description": trigger.get("description", ""),
                "scheduled_time": scheduled_time,
                "process_started_at": engine.scenario.get_process_started_at(process_id),
            },
            created_at=now_iso,
            dedup_key=dedup_key,
        )

    def _evaluate_scheduled_events(
        self,
        engine: SimulationEngine,
        process_id: str,
        current_step_id: str,
        profile: SimulationProfile,
        now_iso: str,
    ) -> None:
        resync_needed = False

        for scheduled in profile.scheduled_events:
            if scheduled.at_step != current_step_id:
                continue

            if scheduled.event_type == "vehicle_event":
                vehicle_number = scheduled.payload.get("vehicle_number", "default")
                dedup_key = f"{process_id}:vehicle_event:{current_step_id}:{vehicle_number}"
                self._emit(
                    engine,
                    process_id=process_id,
                    event_type="vehicle_event",
                    payload={
                        "step_id": current_step_id,
                        **scheduled.payload,
                    },
                    created_at=now_iso,
                    dedup_key=dedup_key,
                )
            elif scheduled.event_type == "sensor_alert":
                if scheduled.sensor_override and scheduled.sensor_id:
                    engine._sensor_store.apply_runtime_override(
                        process_id,
                        scheduled.sensor_id,
                        scheduled.sensor_override,
                    )
                    resync_needed = True
                dedup_key = f"{process_id}:sensor_alert:{scheduled.sensor_id}:{current_step_id}"
                payload = {
                    "step_id": current_step_id,
                    "sensor_id": scheduled.sensor_id,
                    **scheduled.payload,
                }
                if scheduled.sensor_override:
                    if scheduled.sensor_override.status:
                        payload["status"] = scheduled.sensor_override.status
                    if scheduled.sensor_override.value is not None:
                        payload["value"] = scheduled.sensor_override.value
                self._emit(
                    engine,
                    process_id=process_id,
                    event_type="sensor_alert",
                    payload=payload,
                    created_at=now_iso,
                    dedup_key=dedup_key,
                )

        if resync_needed:
            self._resync_process(engine, process_id)

    def _evaluate_vehicle_event_fallback(
        self,
        engine: SimulationEngine,
        process_id: str,
        current_step_id: str,
        trigger: dict,
        profile: SimulationProfile,
        now_iso: str,
    ) -> None:
        if trigger.get("type") != "vehicle_event":
            return
        profile_has_event = any(
            event.at_step == current_step_id and event.event_type == "vehicle_event"
            for event in profile.scheduled_events
        )
        if profile_has_event:
            return
        dedup_key = f"{process_id}:vehicle_event:{current_step_id}:default"
        self._emit(
            engine,
            process_id=process_id,
            event_type="vehicle_event",
            payload={
                "step_id": current_step_id,
                "description": trigger.get("description", ""),
            },
            created_at=now_iso,
            dedup_key=dedup_key,
        )

    def _evaluate_sensor_status_transitions(
        self,
        engine: SimulationEngine,
        process_id: str,
        current_step_id: str,
        profile: SimulationProfile,
        now_iso: str,
    ) -> None:
        if profile.sensor_overrides:
            for sensor_id, override in profile.sensor_overrides.items():
                if override.status not in {"warning", "critical"}:
                    continue
                status_key = f"{process_id}:{sensor_id}:{override.status}"
                if status_key in self._last_sensor_status:
                    continue
                reading = engine._sensor_store.get_reading(process_id, sensor_id)
                if reading and reading.status in {"warning", "critical"}:
                    self._last_sensor_status[status_key] = reading.status
                    dedup_key = f"{process_id}:sensor_alert:{sensor_id}:{current_step_id}:transition"
                    self._emit(
                        engine,
                        process_id=process_id,
                        event_type="sensor_alert",
                        payload={
                            "step_id": current_step_id,
                            "sensor_id": sensor_id,
                            "status": reading.status,
                            "value": reading.value,
                            "source": "profile_override",
                        },
                        created_at=now_iso,
                        dedup_key=dedup_key,
                    )

    def _resync_process(self, engine: SimulationEngine, process_id: str) -> None:
        try:
            snapshot = engine.scenario.get_step_snapshot(process_id)
        except (FileNotFoundError, KeyError, ValueError):
            return
        # O alerta do mesmo tick não pode apagar a passagem que o monitor ainda vai ler.
        cached = engine._enriched_snapshots.get(snapshot.process_id)
        if (
            cached is not None
            and cached.step_advanced
            and cached.current_step_id == snapshot.current_step_id
        ):
            snapshot = replace(
                snapshot,
                step_advanced=True,
                previous_step_id=cached.previous_step_id,
            )
        engine._enrich_and_sync(snapshot)


def _parse_fixed_time(example: str) -> str:
    if not example:
        return ""
    match = re.search(r"(\d{1,2})h(\d{2})", example)
    if match:
        return f"{int(match.group(1)):02d}:{match.group(2)}"
    return example
