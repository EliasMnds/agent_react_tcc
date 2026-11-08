"""Motor de cenário: carrega ITs de CENARIOS_0_10 e avança passos por tempo."""

from __future__ import annotations

import json
import re
import threading
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Callable

import config
from tools.tool1_monitor_process.schema import (
    ProcessRoadmap,
    RoadmapAction,
    RoadmapDuration,
    RoadmapSensor,
    RoadmapSequence,
    RoadmapStep,
    RoadmapTrigger,
)

CENARIOS_DIR = Path(__file__).parents[2] / "CENARIOS_0_10"


def normalize_process_id(process_id: str) -> str:
    """CA-01, ca01 -> CA01."""
    cleaned = re.sub(r"[^A-Za-z0-9]", "", process_id.upper())
    if cleaned.startswith("CA") and len(cleaned) > 2:
        digits = cleaned[2:]
        return f"CA{digits.zfill(2)}"
    return cleaned


def _scenario_path(process_id: str) -> Path:
    pid = normalize_process_id(process_id)
    return CENARIOS_DIR / f"IT_{pid}.json"


@dataclass
class FlatStep:
    step: dict[str, Any]
    sequence_id: str
    sequence_name: str


@dataclass
class ProcessRuntimeState:
    step_index: int = 0
    step_started_at: datetime = field(default_factory=datetime.now)
    process_started_at: datetime = field(default_factory=datetime.now)
    status: str = "active"
    last_snapshot_step_id: str = ""
    completed_step_id: str = ""
    clock_started: bool = False
    finished_at: datetime | None = None


class AcceleratedClock:
    """Relógio de cenário: escala tempo real para minutos simulados do IT.

    A escala é variável e contínua (nunca há salto no relógio ao trocá-la):
      - ``base_scale``: velocidade normal acelerada (ex.: 12).
      - ``hold``: enquanto verdadeiro, o tempo corre a ×1 (ex.: pergunta HITL pendente).
      - ``slow_at``: instante de cenário a partir do qual o tempo corre a ×1
        (ex.: o passo já cumpriu o tempo típico e só espera o próximo ciclo do agente).
        A troca ocorre exatamente nesse instante, mesmo sem ninguém consultando o relógio.

    O relógio é linear por trechos a partir de uma âncora (parede, cenário); toda
    mudança de configuração re-ancora no instante atual.
    """

    PACE_NORMAL = "normal"
    PACE_ASK = "ask"
    PACE_STEP_DONE = "step_done"

    def __init__(
        self,
        scale: float,
        scenario_start: datetime | None = None,
        wall_start: datetime | None = None,
    ) -> None:
        self._base_scale = float(scale)
        self._anchor_wall = wall_start or datetime.now()
        self._anchor_scenario = scenario_start or self._anchor_wall
        self._wall_now: datetime | None = None
        self._hold = False
        self._slow_at: datetime | None = None
        self._lock = threading.RLock()

    # -- instante de parede ---------------------------------------------------

    def set_wall_now(self, wall_now: datetime | None) -> None:
        """Fixa instante de parede (útil em testes). None restaura datetime.now()."""
        with self._lock:
            self._wall_now = wall_now

    def _wall(self) -> datetime:
        return self._wall_now if self._wall_now is not None else datetime.now()

    # -- projeção -------------------------------------------------------------

    def _project(self, wall: datetime) -> datetime:
        """Instante de cenário correspondente a `wall`, dada a configuração atual."""
        wall_min = (wall - self._anchor_wall).total_seconds() / 60
        if wall_min <= 0:
            return self._anchor_scenario
        if self._hold:
            return self._anchor_scenario + timedelta(minutes=wall_min)
        slow_at = self._slow_at
        if slow_at is None:
            return self._anchor_scenario + timedelta(minutes=wall_min * self._base_scale)
        scenario_to_cap_min = (slow_at - self._anchor_scenario).total_seconds() / 60
        if scenario_to_cap_min <= 0:
            return self._anchor_scenario + timedelta(minutes=wall_min)
        wall_to_cap_min = scenario_to_cap_min / self._base_scale
        if wall_min <= wall_to_cap_min:
            return self._anchor_scenario + timedelta(minutes=wall_min * self._base_scale)
        return slow_at + timedelta(minutes=wall_min - wall_to_cap_min)

    def _reanchor(self) -> None:
        wall = self._wall()
        self._anchor_scenario = self._project(wall)
        self._anchor_wall = wall

    def now(self) -> datetime:
        with self._lock:
            return self._project(self._wall())

    # -- controle de velocidade ----------------------------------------------

    def set_hold(self, hold: bool) -> None:
        """Liga/desliga o tempo normal (×1) por decisão pendente do operador."""
        with self._lock:
            hold = bool(hold)
            if hold == self._hold:
                return
            self._reanchor()
            self._hold = hold

    def set_slow_at(self, slow_at: datetime | None) -> None:
        """Define o instante de cenário em que o tempo passa a ×1. None volta à escala base."""
        with self._lock:
            if slow_at == self._slow_at:
                return
            self._reanchor()
            self._slow_at = slow_at

    @property
    def hold(self) -> bool:
        with self._lock:
            return self._hold

    @property
    def slow_at(self) -> datetime | None:
        with self._lock:
            return self._slow_at

    @property
    def base_scale(self) -> float:
        return self._base_scale

    def pace(self) -> str:
        """Motivo da velocidade atual: 'ask' | 'step_done' | 'normal'."""
        with self._lock:
            if self._hold:
                return self.PACE_ASK
            if self._slow_at is not None and self._project(self._wall()) >= self._slow_at:
                return self.PACE_STEP_DONE
            return self.PACE_NORMAL

    def effective_scale(self) -> float:
        """Minutos de cenário por minuto real neste instante."""
        return self._base_scale if self.pace() == self.PACE_NORMAL else 1.0

    def advance_scenario_minutes(self, minutes: float) -> None:
        """Avança o relógio de cenário sem esperar tempo real."""
        with self._lock:
            self._reanchor()
            self._anchor_scenario += timedelta(minutes=minutes)


@dataclass
class StepSnapshot:
    process_id: str
    name: str
    status: str
    started_at: str
    elapsed_minutes: int
    current_stage: str
    current_step_id: str
    current_step_name: str
    sequence_id: str
    sequence_name: str
    elapsed_in_step_minutes: float
    duration_typical_minutes: float | None
    duration_alert_threshold_minutes: float | None
    step_overdue: bool
    trigger_type: str | None
    expected_sensors: list[dict[str, str]]
    checks_summary: list[str]
    fp_fields: list[dict[str, Any]]
    step_advanced: bool
    previous_step_id: str
    completed_step_id: str = ""


def _duration_value(duration: dict[str, Any], key: str) -> float | None:
    value = duration.get(key)
    if value is None:
        return None
    return float(value)


def _resolve_typical_minutes(duration: dict[str, Any]) -> float:
    typical = _duration_value(duration, "typical")
    if typical is not None:
        return typical
    maximum = _duration_value(duration, "max")
    if maximum is not None:
        return maximum
    return 60.0


def _resolve_alert_threshold(duration: dict[str, Any], typical: float) -> float:
    threshold = _duration_value(duration, "alert_threshold")
    if threshold is not None:
        return threshold
    return typical * 2


def _summarize_checks(checks: list[dict[str, Any]]) -> list[str]:
    summaries: list[str] = []
    for check in checks:
        item = check.get("item", "Verificação")
        if "deviation" in check:
            action = check["deviation"].get("action", "")
            summaries.append(f"{item}: {action}" if action else item)
        elif "ranges" in check:
            for entry in check["ranges"]:
                condition = entry.get("condition", "")
                action = entry.get("action", "")
                summaries.append(f"{item} — {condition}: {action}")
        elif "expected" in check:
            summaries.append(f"{item}: esperado {check['expected']}")
        else:
            summaries.append(item)
    return summaries


def _extract_expected_sensors(sensors: list[dict[str, Any]]) -> list[dict[str, str]]:
    extracted: list[dict[str, str]] = []
    for sensor in sensors:
        threshold = (
            sensor.get("decision_threshold")
            or sensor.get("alert_threshold")
            or (sensor.get("use") or "")[:120]
        )
        extracted.append(
            {
                "id": sensor.get("id", ""),
                "role": sensor.get("role", ""),
                "variable": sensor.get("variable", ""),
                "threshold": str(threshold),
            }
        )
    return extracted


class ScenarioEngine:
    """Singleton que mantém estado de execução dos cenários IT."""

    _instance: ScenarioEngine | None = None

    def __init__(self, now_fn: Callable[[], datetime] | None = None) -> None:
        self._state: dict[str, ProcessRuntimeState] = {}
        self._scenarios: dict[str, dict[str, Any]] = {}
        self._flat_steps: dict[str, list[FlatStep]] = {}
        self._clock: AcceleratedClock | None = None
        if now_fn is None:
            self._clock = AcceleratedClock(config.SCENARIO_TIME_SCALE)
            self._now_fn = self._clock.now
        else:
            self._now_fn = now_fn

    @classmethod
    def get(cls) -> ScenarioEngine:
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    @classmethod
    def reset(cls) -> None:
        cls._instance = None

    def now(self) -> datetime:
        return self._now_fn()

    def load_scenario(self, process_id: str) -> dict[str, Any]:
        pid = normalize_process_id(process_id)
        if pid in self._scenarios:
            return self._scenarios[pid]

        path = _scenario_path(pid)
        if not path.exists():
            raise FileNotFoundError(
                f"Cenário IT não encontrado para {pid} em {path}"
            )

        data = json.loads(path.read_text(encoding="utf-8"))
        flat_steps: list[FlatStep] = []
        for sequence in data.get("sequences", []):
            sequence_id = sequence.get("id", "")
            sequence_name = sequence.get("name", "")
            for step in sequence.get("steps", []):
                flat_steps.append(
                    FlatStep(
                        step=step,
                        sequence_id=sequence_id,
                        sequence_name=sequence_name,
                    )
                )

        self._scenarios[pid] = data
        self._flat_steps[pid] = flat_steps
        return data

    def ensure_process(self, process_id: str, status: str = "active") -> None:
        pid = normalize_process_id(process_id)
        self.load_scenario(pid)

        if pid in self._state:
            return

        now = self._now_fn()
        running = status == "active"
        self._state[pid] = ProcessRuntimeState(
            step_index=0,
            step_started_at=now,
            process_started_at=now,
            status=status,
            clock_started=running,
            finished_at=now if status == "finished" else None,
        )

    def activate(self, process_id: str) -> None:
        """Coloca o processo em execução no passo inicial, com relógio zerado."""
        pid = normalize_process_id(process_id)
        self.load_scenario(pid)
        now = self._now_fn()
        if pid not in self._state:
            self.ensure_process(pid, "queued")
        runtime = self._state[pid]
        runtime.status = "active"
        runtime.step_index = 0
        runtime.step_started_at = now
        runtime.process_started_at = now
        runtime.clock_started = True
        runtime.finished_at = None
        runtime.last_snapshot_step_id = ""
        runtime.completed_step_id = ""

    def retire(self, process_id: str) -> None:
        """Encerra o processo sem rodar o roteiro (anteriores na cadeia)."""
        pid = normalize_process_id(process_id)
        self.load_scenario(pid)
        now = self._now_fn()
        if pid not in self._state:
            self.ensure_process(pid, "finished")
        runtime = self._state[pid]
        runtime.status = "finished"
        runtime.finished_at = now
        runtime.clock_started = False

    def process_name(self, process_id: str) -> str:
        pid = normalize_process_id(process_id)
        data = self.load_scenario(pid)
        document = data.get("document") or {}
        return str(document.get("step_name") or pid)

    def runtime_status(self, process_id: str) -> str | None:
        runtime = self._state.get(normalize_process_id(process_id))
        if runtime is None:
            return None
        return runtime.status

    def active_process_ids(self) -> list[str]:
        return [pid for pid, runtime in self._state.items() if runtime.status == "active"]

    def _finish(self, runtime: ProcessRuntimeState) -> None:
        if runtime.status == "finished" and runtime.finished_at is not None:
            return
        runtime.status = "finished"
        runtime.finished_at = self._now_fn()

    def tick(self, process_id: str) -> None:
        pid = normalize_process_id(process_id)
        runtime = self._state.get(pid)
        if runtime is None or runtime.status != "active":
            return

        steps = self._flat_steps.get(pid, [])
        if not steps:
            self._finish(runtime)
            return

        while runtime.step_index < len(steps):
            flat = steps[runtime.step_index]
            duration = flat.step.get("duration") or {}
            typical = _resolve_typical_minutes(duration)
            elapsed = (self._now_fn() - runtime.step_started_at).total_seconds() / 60

            if elapsed < typical:
                break

            if runtime.step_index >= len(steps) - 1:
                self._finish(runtime)
                break

            runtime.step_index += 1
            runtime.step_started_at = self._now_fn()

        if runtime.step_index >= len(steps) - 1 and runtime.status == "active":
            flat = steps[runtime.step_index]
            duration = flat.step.get("duration") or {}
            typical = _resolve_typical_minutes(duration)
            elapsed = (self._now_fn() - runtime.step_started_at).total_seconds() / 60
            if elapsed >= typical:
                self._finish(runtime)

    def tick_all(self) -> None:
        for pid in list(self._state.keys()):
            self.tick(pid)

    def advance_time(self, minutes: float) -> None:
        """Avança o tempo simulado (relógio acelerado ou fallback manual)."""
        if self._clock is not None:
            self._clock.advance_scenario_minutes(minutes)
            return
        delta = timedelta(minutes=minutes)
        for runtime in self._state.values():
            if runtime.status != "active" or not runtime.clock_started:
                continue
            runtime.step_started_at -= delta
            runtime.process_started_at -= delta

    # -- velocidade do relógio ------------------------------------------------

    def set_time_hold(self, hold: bool) -> None:
        """Tempo normal (×1) enquanto há decisão pendente do operador. No-op sem relógio acelerado."""
        if self._clock is not None:
            self._clock.set_hold(hold)

    def refresh_slow_at(self, held: set[str] | frozenset[str] | None = None) -> None:
        """Programa o ×1 para quando o passo corrente cumprir o tempo típico.

        Considera os processos `active` fora de `held` (passo retido por warning
        mantém a escala acelerada). Com vários candidatos vale o mais cedo.
        No-op sem relógio acelerado.
        """
        if self._clock is None:
            return
        held_ids = {normalize_process_id(pid) for pid in (held or ())}
        due: datetime | None = None
        for pid, runtime in self._state.items():
            if runtime.status != "active" or pid in held_ids:
                continue
            steps = self._flat_steps.get(pid) or []
            if not steps:
                continue
            index = min(runtime.step_index, len(steps) - 1)
            typical = _resolve_typical_minutes(steps[index].step.get("duration") or {})
            candidate = runtime.step_started_at + timedelta(minutes=typical)
            if due is None or candidate < due:
                due = candidate
        self._clock.set_slow_at(due)

    def effective_time_scale(self) -> float:
        """Minutos de cenário por minuto real agora (config quando o relógio é injetado)."""
        if self._clock is None:
            return float(config.SCENARIO_TIME_SCALE)
        return self._clock.effective_scale()

    def time_pace(self) -> str:
        """'ask' | 'step_done' | 'normal' — por que o relógio está (ou não) a ×1."""
        if self._clock is None:
            return AcceleratedClock.PACE_NORMAL
        return self._clock.pace()

    def get_current_step_id(self, process_id: str) -> str:
        pid = normalize_process_id(process_id)
        runtime = self._state.get(pid)
        steps = self._flat_steps.get(pid, [])
        if runtime is None or not steps:
            return ""
        index = min(runtime.step_index, len(steps) - 1)
        return steps[index].step.get("id", "")

    def get_current_step(self, process_id: str) -> dict[str, Any]:
        pid = normalize_process_id(process_id)
        runtime = self._state.get(pid)
        steps = self._flat_steps.get(pid, [])
        if runtime is None or not steps:
            return {}
        index = min(runtime.step_index, len(steps) - 1)
        return steps[index].step

    def peek_next_step(self, process_id: str) -> dict[str, str]:
        """Passo seguinte ao corrente. Vazio no último passo. Não avança o roteiro."""
        pid = normalize_process_id(process_id)
        runtime = self._state.get(pid)
        steps = self._flat_steps.get(pid, [])
        if runtime is None or not steps:
            return {"id": "", "name": ""}
        nxt = min(runtime.step_index, len(steps) - 1) + 1
        if nxt >= len(steps):
            return {"id": "", "name": ""}
        step = steps[nxt].step
        return {"id": str(step.get("id") or ""), "name": str(step.get("name") or "")}

    def get_step_trigger(self, process_id: str, step_id: str) -> dict[str, Any]:
        pid = normalize_process_id(process_id)
        steps = self._flat_steps.get(pid, [])
        for flat in steps:
            if flat.step.get("id") == step_id:
                return flat.step.get("trigger") or {}
        return {}

    def get_fp_fields_for_step(self, process_id: str, step_id: str) -> list[dict[str, Any]]:
        pid = normalize_process_id(process_id)
        steps = self._flat_steps.get(pid, [])
        for flat in steps:
            if flat.step.get("id") == step_id:
                return list(flat.step.get("fp_fields") or [])
        return []

    def get_process_started_at(self, process_id: str) -> str:
        pid = normalize_process_id(process_id)
        runtime = self._state.get(pid)
        if runtime is None:
            return ""
        return runtime.process_started_at.isoformat(timespec="seconds")

    def current_timing(self, process_id: str) -> tuple[int, float, bool]:
        """Tempo de cenário agora, sem marcar step_advanced."""
        pid = normalize_process_id(process_id)
        runtime = self._state.get(pid)
        if runtime is None:
            raise KeyError(f"Processo {pid} não inicializado. Chame ensure_process primeiro.")
        steps = self._flat_steps.get(pid) or []
        if not steps:
            return 0, 0.0, False
        index = min(runtime.step_index, len(steps) - 1)
        duration = steps[index].step.get("duration") or {}
        typical = _resolve_typical_minutes(duration)
        alert_threshold = _resolve_alert_threshold(duration, typical)
        if not runtime.clock_started:
            return 0, 0.0, False
        end = self._now_fn()
        if runtime.status == "finished" and runtime.finished_at is not None:
            end = runtime.finished_at
        elapsed_in_step = (end - runtime.step_started_at).total_seconds() / 60
        elapsed_total = (end - runtime.process_started_at).total_seconds() / 60
        overdue = runtime.status == "active" and elapsed_in_step > alert_threshold
        return int(elapsed_total), round(elapsed_in_step, 1), overdue

    def get_step_snapshot(self, process_id: str) -> StepSnapshot:
        pid = normalize_process_id(process_id)
        data = self.load_scenario(pid)
        runtime = self._state.get(pid)
        if runtime is None:
            raise KeyError(f"Processo {pid} não inicializado. Chame ensure_process primeiro.")

        steps = self._flat_steps[pid]
        if not steps:
            raise ValueError(f"Cenário {pid} não possui passos.")

        index = min(runtime.step_index, len(steps) - 1)
        flat = steps[index]
        step = flat.step
        duration = step.get("duration") or {}
        typical = _resolve_typical_minutes(duration)
        alert_threshold = _resolve_alert_threshold(duration, typical)
        elapsed_total, elapsed_in_step, step_overdue = self.current_timing(pid)

        trigger = step.get("trigger") or {}
        document = data.get("document") or {}

        current_id = step.get("id", "")
        step_advanced = bool(
            runtime.last_snapshot_step_id
            and runtime.last_snapshot_step_id != current_id
        )
        previous_step_id = runtime.last_snapshot_step_id if step_advanced else ""
        if step_advanced:
            runtime.completed_step_id = previous_step_id
        runtime.last_snapshot_step_id = current_id

        return StepSnapshot(
            process_id=pid,
            name=document.get("step_name", pid),
            status=runtime.status,
            started_at=runtime.process_started_at.isoformat(timespec="seconds"),
            elapsed_minutes=int(elapsed_total),
            current_stage=f"{flat.sequence_id} — {flat.sequence_name}",
            current_step_id=step.get("id", ""),
            current_step_name=step.get("name", ""),
            sequence_id=flat.sequence_id,
            sequence_name=flat.sequence_name,
            elapsed_in_step_minutes=round(elapsed_in_step, 1),
            duration_typical_minutes=typical,
            duration_alert_threshold_minutes=alert_threshold,
            step_overdue=step_overdue,
            trigger_type=trigger.get("type"),
            expected_sensors=_extract_expected_sensors(step.get("sensors") or []),
            checks_summary=_summarize_checks(step.get("checks") or []),
            fp_fields=list(step.get("fp_fields") or []),
            step_advanced=step_advanced,
            previous_step_id=previous_step_id,
            completed_step_id=runtime.completed_step_id,
        )

    def get_roadmap(self, process_id: str) -> ProcessRoadmap:
        """Roteiro completo do IT: etapas (sequências) e subetapas (passos) com estado.

        Estado: `done` / `current` / `pending`. Processo `finished` tem tudo concluído;
        `queued` tem tudo pendente. Não avança o roteiro nem marca `step_advanced`.
        """
        pid = normalize_process_id(process_id)
        data = self.load_scenario(pid)
        runtime = self._state.get(pid)
        if runtime is None:
            raise KeyError(f"Processo {pid} não inicializado. Chame ensure_process primeiro.")

        flat_steps = self._flat_steps[pid]
        document = data.get("document") or {}
        total = len(flat_steps)
        current_index = min(runtime.step_index, total - 1) if total else 0
        elapsed_total, elapsed_in_step, overdue = self.current_timing(pid)

        def state_of(index: int) -> str:
            if runtime.status == "finished":
                return "done"
            if runtime.status == "queued":
                return "pending"
            if index < current_index:
                return "done"
            if index == current_index:
                return "current"
            return "pending"

        sequences: list[RoadmapSequence] = []
        by_sequence: dict[str, RoadmapSequence] = {}
        remaining = 0.0
        total_typical = 0.0
        steps_done = 0
        current_step_name = ""
        current_sequence_id = ""

        for index, flat in enumerate(flat_steps):
            step = flat.step
            raw = step.get("duration") or {}
            typical = _resolve_typical_minutes(raw)
            state = state_of(index)
            trigger = step.get("trigger") or {}
            is_current = state == "current"

            roadmap_step = RoadmapStep(
                id=str(step.get("id") or ""),
                name=str(step.get("name") or ""),
                state=state,
                duration=RoadmapDuration(
                    type=str(raw.get("type") or ""),
                    unit=str(raw.get("unit") or "min"),
                    min=_duration_value(raw, "min"),
                    typical=typical,
                    max=_duration_value(raw, "max"),
                    alert_threshold=_duration_value(raw, "alert_threshold"),
                    occurrence=str(raw.get("occurrence") or ""),
                    notes=str(raw.get("notes") or ""),
                ),
                trigger=RoadmapTrigger(
                    type=str(trigger.get("type") or ""),
                    description=str(trigger.get("description") or ""),
                ),
                sensors=[
                    RoadmapSensor(
                        id=str(sensor.get("id") or ""),
                        role=str(sensor.get("role") or ""),
                        variable=str(sensor.get("variable") or ""),
                    )
                    for sensor in (step.get("sensors") or [])
                ],
                actions=[
                    RoadmapAction(
                        text=str(action.get("text") or ""),
                        typical_minutes=_duration_value(action.get("duration") or {}, "typical"),
                    )
                    for action in (step.get("actions") or [])
                ],
                checks=[str(check.get("item") or "Verificação") for check in (step.get("checks") or [])],
                fp_fields_count=len(step.get("fp_fields") or []),
                elapsed_in_step_minutes=round(elapsed_in_step, 1) if is_current else None,
                overdue=bool(is_current and overdue),
            )

            sequence = by_sequence.get(flat.sequence_id)
            if sequence is None:
                sequence = RoadmapSequence(id=flat.sequence_id, name=flat.sequence_name, state="pending")
                by_sequence[flat.sequence_id] = sequence
                sequences.append(sequence)
            sequence.steps.append(roadmap_step)
            sequence.steps_total += 1
            sequence.total_typical_minutes += typical
            sequence.total_min_minutes += raw.get("min") if raw.get("min") is not None else typical
            sequence.total_max_minutes += raw.get("max") if raw.get("max") is not None else typical

            total_typical += typical
            if state == "done":
                steps_done += 1
                sequence.steps_done += 1
            elif state == "current":
                remaining += max(0.0, typical - elapsed_in_step)
                current_step_name = roadmap_step.name
                current_sequence_id = flat.sequence_id
            else:
                remaining += typical

        for sequence in sequences:
            if sequence.steps_total and sequence.steps_done == sequence.steps_total:
                sequence.state = "done"
            elif any(item.state == "current" for item in sequence.steps):
                sequence.state = "current"
            else:
                sequence.state = "pending"
            sequence.total_min_minutes = round(sequence.total_min_minutes, 1)
            sequence.total_typical_minutes = round(sequence.total_typical_minutes, 1)
            sequence.total_max_minutes = round(sequence.total_max_minutes, 1)

        current_step_id = ""
        if total and runtime.status in {"active", "idle"}:
            current_step_id = str(flat_steps[current_index].step.get("id") or "")
        else:
            current_step_name = ""
            current_sequence_id = ""

        return ProcessRoadmap(
            process_id=pid,
            name=str(document.get("step_name") or pid),
            code=str(document.get("code") or ""),
            status=runtime.status,
            current_step_id=current_step_id,
            current_step_name=current_step_name,
            current_sequence_id=current_sequence_id,
            elapsed_minutes=elapsed_total,
            steps_done=steps_done,
            steps_total=total,
            total_typical_minutes=round(total_typical, 1),
            remaining_typical_minutes=round(remaining if runtime.status != "finished" else 0.0, 1),
            sequences=sequences,
        )
