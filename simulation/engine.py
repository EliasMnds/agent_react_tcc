"""
Motor central de simulação: unifica ScenarioEngine, sensores e eventos.

API pública:
  SimulationEngine.get()  — singleton
  tick_all()              — avança IT e sincroniza sensores
  get_monitor_output()    — saída da tool monitor_process
  get_sensor_readings()   — saída da tool sensors
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import datetime
from pathlib import Path
from typing import Callable

from simulation.attention import compute_attention
from simulation.command_queue import SimCommandQueue
from simulation.control import SimCommand, SimCommandResult, execute_command
from simulation.events import EventQueue
from simulation.models import PlantConfig, SensorOverride, SimEvent, serialize_sim_event
from simulation.plant_config import load_plant_config
from simulation.profile_loader import ProfileLoader
from simulation.sensor_catalog import SensorCatalog
from simulation.sensor_exposure import resolve_exposed_sensors
from simulation.sensor_store import SensorStateStore
from simulation.trigger_engine import TriggerEngine
from tools.tool1_monitor_process.scenario_engine import ScenarioEngine, StepSnapshot, normalize_process_id
from tools.tool1_monitor_process.schema import (
    ExpectedSensor,
    FpFieldSpec,
    HandoffPending,
    MonitorProcessOutput,
    OpenWarning,
    PendingEvent,
    ProcessInfo,
)
from tools.tool2_sensors.schema import SensorReading, SensorsOutput


class HandoffNotPending(Exception):
    """Não há passagem de processo esperando confirmação."""


@dataclass
class _PendingHandoff:
    completed_id: str
    next_id: str
    announced: bool = False


class SimulationEngine:
    """Orquestrador da simulação industrial (IT + sensores + eventos)."""

    _instance: SimulationEngine | None = None

    def __init__(
        self,
        *,
        scenario_engine: ScenarioEngine | None = None,
        plant: PlantConfig | None = None,
        catalog: SensorCatalog | None = None,
        profile_loader: ProfileLoader | None = None,
    ) -> None:
        self._scenario = scenario_engine or ScenarioEngine.get()
        self.plant = plant or load_plant_config()
        self._catalog = catalog or SensorCatalog()
        self._profiles = profile_loader or ProfileLoader()
        self._sensor_store = SensorStateStore(self._catalog)
        self._events = EventQueue()
        self._command_queue = SimCommandQueue()
        self._trigger_engine = TriggerEngine()
        self._enriched_snapshots: dict[str, StepSnapshot] = {}
        self._handoff: _PendingHandoff | None = None
        self._bypassed: dict[str, set[str]] = {}

    @classmethod
    def get(cls) -> SimulationEngine:
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    @classmethod
    def reset(cls) -> None:
        ScenarioEngine.reset()
        if cls._instance is not None:
            cls._instance._trigger_engine.reset()
        cls._instance = None

    @property
    def scenario(self) -> ScenarioEngine:
        return self._scenario

    def now(self) -> datetime:
        return self._scenario.now()

    def ensure_process(self, process_id: str, status: str = "active") -> None:
        self._scenario.ensure_process(process_id, status)

    def _config_status(self, process_id: str) -> str:
        pid = normalize_process_id(process_id)
        for entry in self.plant.processes:
            if normalize_process_id(entry.process_id) == pid:
                return entry.status
        return "active"

    def ensure_configured(self, process_id: str) -> None:
        """Garante o processo com o status da planta, sem tirá-lo da fila."""
        self.ensure_process(process_id, self._config_status(process_id))

    def _profile_for(self, process_id: str):
        return self._profiles.for_process(process_id, self.plant)

    def _enrich_and_sync(self, snapshot: StepSnapshot) -> StepSnapshot:
        profile = self._profile_for(snapshot.process_id)
        exposed = resolve_exposed_sensors(snapshot, self._catalog)
        enriched = replace(snapshot, expected_sensors=exposed)
        self._sensor_store.sync_process(
            enriched,
            profile=profile,
            exposed_sensors=exposed,
        )
        self._enriched_snapshots[snapshot.process_id] = enriched
        return enriched

    def tick_all(self) -> None:
        self.process_pending_commands()
        self._sync_all_sensors()
        for pid in self._scenario.active_process_ids():
            if self.warning_holds(pid):
                continue
            self._scenario.tick(pid)
        self._refresh_handoff()
        self._sync_all_sensors()
        self._trigger_engine.evaluate(self)
        self.refresh_pace()

    def enqueue_command(self, cmd: SimCommand) -> None:
        self._command_queue.push(cmd)

    def process_pending_commands(self) -> list[SimCommandResult]:
        results: list[SimCommandResult] = []
        for cmd in self._command_queue.drain():
            results.append(execute_command(cmd, self))
        return results

    def set_sensor(
        self,
        process_id: str,
        sensor_id: str,
        value: float,
        status: str = "normal",
    ) -> None:
        pid = normalize_process_id(process_id)
        self.ensure_configured(pid)
        self._sensor_store.apply_runtime_override(
            pid,
            sensor_id,
            SensorOverride(value=value, status=status),
        )
        self._resync_process(pid)

    def inject_event(
        self,
        process_id: str,
        event_type: str,
        payload: dict,
    ) -> None:
        pid = normalize_process_id(process_id)
        self.ensure_configured(pid)
        self._events.push(
            SimEvent(
                process_id=pid,
                event_type=event_type,
                payload={**payload, "source": payload.get("source", "manual")},
                created_at=self.now().isoformat(timespec="seconds"),
            )
        )

    def advance_time(self, minutes: float, process_id: str | None = None) -> None:
        self._scenario.advance_time(minutes)
        targets = [process_id] if process_id else self._scenario.active_process_ids()
        ready: list[str] = []
        for pid in targets:
            if not pid:
                continue
            try:
                self.ensure_configured(pid)
            except FileNotFoundError:
                continue
            ready.append(normalize_process_id(pid))
        self._sync_all_sensors()
        for pid in ready:
            if self.warning_holds(pid):
                continue
            self._scenario.tick(pid)
        self._refresh_handoff()
        self._sync_all_sensors()
        self._trigger_engine.evaluate(self)
        self.refresh_pace()

    def refresh_pace(self) -> None:
        """Reprograma o ×1 do relógio: passo que já cumpriu o típico só espera o próximo ciclo.

        Passos retidos por warning continuam acelerados.
        """
        held = {
            pid for pid in self._scenario.active_process_ids() if self.warning_holds(pid)
        }
        self._scenario.refresh_slow_at(held)

    def set_ask_pending(self, pending: bool) -> None:
        """Pergunta HITL pendente: o tempo corre a ×1 até a resposta."""
        self._scenario.set_time_hold(pending)

    def effective_time_scale(self) -> float:
        return self._scenario.effective_time_scale()

    def time_pace(self) -> str:
        return self._scenario.time_pace()

    def warning_holds(self, process_id: str) -> bool:
        """Warning em aberto segura o passo. Critical e bypass não seguram."""
        pid = normalize_process_id(process_id)
        if self._scenario.runtime_status(pid) != "active":
            return False
        return any(item.disposition == "open" for item in self._warning_items(pid))

    def acknowledge_warning(
        self,
        process_id: str,
        sensor_id: str,
        action: str,
        note: str = "",
    ) -> dict[str, str]:
        """Registra a decisão do operador. Não escolhe resolve nem bypass."""
        pid = normalize_process_id(process_id)
        if action not in {"resolve", "bypass"}:
            raise ValueError("action deve ser resolve ou bypass.")
        self.ensure_configured(pid)
        self._resync_process(pid)
        reading = self._sensor_store.get_reading(pid, sensor_id)
        if reading is None or reading.status != "warning":
            raise ValueError(f"{pid}/{sensor_id} não está em warning.")
        if action == "resolve":
            self._sensor_store.resolve_sensor(pid, sensor_id)
            self._bypassed.get(pid, set()).discard(sensor_id)
        else:
            self._bypassed.setdefault(pid, set()).add(sensor_id)
        self._resync_process(pid)
        return {
            "process_id": pid,
            "sensor_id": sensor_id,
            "action": action,
            "note": note,
        }

    def confirm_handoff(self) -> HandoffPending:
        """Inicia o próximo processo da cadeia. Falha se não houver passagem pendente."""
        self._refresh_handoff()
        if self._handoff is None:
            raise HandoffNotPending("Nenhuma passagem pendente.")
        pending = self._handoff_view()
        assert pending is not None
        self._scenario.activate(self._handoff.next_id)
        self._handoff = None
        self._sync_all_sensors()
        self._trigger_engine.evaluate(self)
        self.refresh_pace()
        return pending

    def place_on_chain(self, process_id: str) -> None:
        """Conclui os anteriores e deixa `process_id` em execução.

        Usado para posicionar a avaliação num processo que não é o primeiro da cadeia.
        """
        target = normalize_process_id(process_id)
        found = False
        for entry in self.plant.processes:
            pid = normalize_process_id(entry.process_id)
            if entry.status == "idle":
                continue
            if pid == target:
                self._scenario.activate(pid)
                found = True
                break
            self._scenario.retire(pid)
        if not found:
            raise KeyError(f"Processo {target} não está na cadeia")
        self._handoff = None
        self._sync_all_sensors()
        self._trigger_engine.evaluate(self)
        self.refresh_pace()

    def _chain_ids(self) -> list[str]:
        return [normalize_process_id(entry.process_id) for entry in self.plant.processes]

    def _refresh_handoff(self) -> None:
        completed: str | None = None
        nxt: str | None = None
        for pid in self._chain_ids():
            status = self._scenario.runtime_status(pid)
            if status is None or status == "idle":
                continue
            if status == "active":
                self._handoff = None
                return
            if status == "finished":
                completed = pid
                continue
            if status == "queued":
                nxt = pid
                break
        if completed and nxt:
            if (
                self._handoff is not None
                and self._handoff.completed_id == completed
                and self._handoff.next_id == nxt
            ):
                return
            self._handoff = _PendingHandoff(completed_id=completed, next_id=nxt)
            return
        self._handoff = None

    def _handoff_view(self) -> HandoffPending | None:
        if self._handoff is None:
            return None
        return HandoffPending(
            completed_process_id=self._handoff.completed_id,
            completed_name=self._scenario.process_name(self._handoff.completed_id),
            next_process_id=self._handoff.next_id,
            next_name=self._scenario.process_name(self._handoff.next_id),
        )

    def get_control_status(self, process_id: str) -> dict:
        pid = normalize_process_id(process_id)
        self.ensure_configured(pid)
        snapshot = self._get_enriched_snapshot(pid)
        if snapshot is None:
            return {"process_id": pid, "error": "snapshot indisponível"}
        info = self._snapshot_to_process_info(snapshot)
        sensors = self.get_sensor_readings(pid)
        return {
            "process_id": pid,
            "name": snapshot.name,
            "status": snapshot.status,
            "current_step_id": snapshot.current_step_id,
            "current_step_name": snapshot.current_step_name,
            "elapsed_minutes": snapshot.elapsed_minutes,
            "elapsed_in_step_minutes": snapshot.elapsed_in_step_minutes,
            "trigger_type": snapshot.trigger_type,
            "pending_events_count": len(self._events.pending(pid)),
            "needs_attention": info.needs_attention,
            "attention_reason": info.attention_reason,
            "sensors": [
                {
                    "sensor_id": reading.sensor_id,
                    "value": reading.value,
                    "status": reading.status,
                }
                for reading in sensors.readings
            ],
        }

    def get_plant_status(self) -> dict:
        """Resumo curto dos processos da planta (demo / sim status)."""
        rows: list[dict] = []
        for entry in self.plant.processes:
            try:
                self.ensure_process(entry.process_id, entry.status)
            except FileNotFoundError:
                rows.append(
                    {
                        "process_id": entry.process_id,
                        "error": f"IT não encontrada para {entry.process_id}",
                    }
                )
                continue
            snapshot = self._get_enriched_snapshot(entry.process_id)
            if snapshot is None:
                continue
            info = self._snapshot_to_process_info(snapshot)
            rows.append(
                {
                    "process_id": info.process_id,
                    "name": info.name,
                    "status": info.status,
                    "current_step_id": info.current_step_id,
                    "needs_attention": info.needs_attention,
                    "attention_reason": info.attention_reason,
                }
            )
        return {"count": len(rows), "processes": rows}

    def _resync_process(self, process_id: str) -> None:
        pid = normalize_process_id(process_id)
        try:
            snapshot = self._scenario.get_step_snapshot(pid)
        except (FileNotFoundError, KeyError, ValueError):
            return
        self._enrich_and_sync(snapshot)

    def _sync_all_sensors(self) -> None:
        for entry in self.plant.processes:
            try:
                snapshot = self._scenario.get_step_snapshot(entry.process_id)
            except (FileNotFoundError, KeyError, ValueError):
                continue
            self._enrich_and_sync(snapshot)

    def get_pending_events(self, process_id: str | None = None) -> list[SimEvent]:
        return self._events.pending(process_id)

    def _get_enriched_snapshot(self, process_id: str) -> StepSnapshot | None:
        pid = normalize_process_id(process_id)
        if pid in self._enriched_snapshots:
            cached = self._enriched_snapshots[pid]
            elapsed_minutes, elapsed_in_step, overdue = self._scenario.current_timing(pid)
            return replace(
                cached,
                elapsed_minutes=elapsed_minutes,
                elapsed_in_step_minutes=elapsed_in_step,
                step_overdue=overdue,
            )
        try:
            snapshot = self._scenario.get_step_snapshot(pid)
        except (FileNotFoundError, KeyError, ValueError):
            return None
        return self._enrich_and_sync(snapshot)

    def _snapshot_to_process_info(self, snapshot: StepSnapshot) -> ProcessInfo:
        pending_raw = self._events.pending(snapshot.process_id)
        pending = [PendingEvent(**serialize_sim_event(event)) for event in pending_raw]
        expected_ids = [
            sensor["id"] for sensor in snapshot.expected_sensors if sensor.get("id")
        ]
        readings = self._sensor_store.get_readings(snapshot.process_id, expected_ids)
        needs_attention, attention_reason = compute_attention(
            snapshot,
            pending_events=pending_raw,
            readings=readings,
        )
        warnings = self._warning_items(snapshot.process_id, readings)
        step_held = snapshot.status == "active" and any(
            item.disposition == "open" for item in warnings
        )
        return ProcessInfo(
            process_id=snapshot.process_id,
            name=snapshot.name,
            status=snapshot.status,
            current_stage=snapshot.current_stage,
            started_at=snapshot.started_at,
            elapsed_minutes=snapshot.elapsed_minutes,
            current_step_id=snapshot.current_step_id,
            current_step_name=snapshot.current_step_name,
            sequence_id=snapshot.sequence_id,
            sequence_name=snapshot.sequence_name,
            elapsed_in_step_minutes=snapshot.elapsed_in_step_minutes,
            duration_typical_minutes=snapshot.duration_typical_minutes,
            duration_alert_threshold_minutes=snapshot.duration_alert_threshold_minutes,
            step_overdue=snapshot.step_overdue,
            trigger_type=snapshot.trigger_type,
            expected_sensors=[
                ExpectedSensor(**sensor) for sensor in snapshot.expected_sensors
            ],
            checks_summary=snapshot.checks_summary,
            fp_fields_current_step=[
                FpFieldSpec(**spec) for spec in snapshot.fp_fields
            ],
            step_advanced=snapshot.step_advanced,
            previous_step_id=snapshot.previous_step_id,
            pending_events=pending,
            needs_attention=needs_attention,
            attention_reason=attention_reason,
            step_held=step_held,
            warnings=warnings,
        )

    def _warning_items(
        self,
        process_id: str,
        readings: list | None = None,
    ) -> list[OpenWarning]:
        pid = normalize_process_id(process_id)
        if readings is None:
            readings = self._sensor_store.all_readings(pid)
        bypassed = self._bypassed.get(pid, set())
        items: list[OpenWarning] = []
        for reading in readings:
            if reading.status != "warning":
                continue
            items.append(
                OpenWarning(
                    sensor_id=reading.sensor_id,
                    sensor_name=reading.sensor_name,
                    value=reading.value,
                    unit=reading.unit,
                    disposition="bypassed" if reading.sensor_id in bypassed else "open",
                )
            )
        return items

    def get_monitor_output(
        self,
        process_id: str | None = None,
        *,
        announce_handoff: bool = False,
    ) -> MonitorProcessOutput:
        selected = self.plant.processes
        if process_id:
            target = normalize_process_id(process_id)
            selected = [
                entry
                for entry in self.plant.processes
                if normalize_process_id(entry.process_id) == target
            ]

        processes: list[ProcessInfo] = []
        for entry in selected:
            try:
                self.ensure_process(entry.process_id, entry.status)
            except FileNotFoundError:
                continue
            enriched = self._get_enriched_snapshot(entry.process_id)
            if enriched is None:
                continue
            processes.append(self._snapshot_to_process_info(enriched))

        self._refresh_handoff()
        self._announce_handoff(processes, consume=announce_handoff)
        self.refresh_pace()
        return MonitorProcessOutput(processes=processes, handoff=self._handoff_view())

    def _announce_handoff(self, processes: list[ProcessInfo], *, consume: bool) -> None:
        if not consume or self._handoff is None or self._handoff.announced:
            return
        completed = self._handoff.completed_id
        target = next((info for info in processes if info.process_id == completed), None)
        if target is None:
            return
        target.needs_attention = True
        target.attention_reason = "handoff_ready"
        self._handoff.announced = True

    def get_sensor_readings(self, process_id: str) -> SensorsOutput:
        pid = normalize_process_id(process_id)
        enriched = self._get_enriched_snapshot(pid)
        if enriched is None:
            return SensorsOutput(process_id=pid, readings=[])

        expected_ids = [
            sensor["id"] for sensor in enriched.expected_sensors if sensor.get("id")
        ]
        runtime_readings = self._sensor_store.get_readings(pid, expected_ids)

        return SensorsOutput(
            process_id=pid,
            readings=[
                SensorReading(
                    sensor_id=reading.sensor_id,
                    sensor_name=reading.sensor_name,
                    value=reading.value,
                    unit=reading.unit,
                    expected_range=reading.expected_range,
                    status=reading.status,
                )
                for reading in runtime_readings
            ],
        )


def inject_for_tests(
    *,
    now_fn: Callable[[], datetime] | None = None,
    plant: PlantConfig | None = None,
    profiles_dir: Path | None = None,
) -> SimulationEngine:
    """Substitui singleton para testes com relógio ou planta fixos."""
    ScenarioEngine.reset()
    if now_fn is not None:
        scenario = ScenarioEngine(now_fn=now_fn)
        ScenarioEngine._instance = scenario
    else:
        scenario = ScenarioEngine.get()
    SimulationEngine._instance = SimulationEngine(
        scenario_engine=scenario,
        plant=plant,
        profile_loader=ProfileLoader(profiles_dir=profiles_dir),
    )
    return SimulationEngine._instance
