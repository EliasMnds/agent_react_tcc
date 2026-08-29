"""Memória de turno: o que o operador já viu ou confirmou (E3-T1)."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import ClassVar

_PROCESS_RE = re.compile(r"CA-?(\d{1,2})", re.IGNORECASE)
_SENSOR_RE = re.compile(r"SEN-[A-Z0-9-]+", re.IGNORECASE)
_STEP_RE = re.compile(r"\b([A-F]\.\d+)\b", re.IGNORECASE)


def extract_process_id(text: str) -> str:
    match = _PROCESS_RE.search(text or "")
    if not match:
        return ""
    return f"CA{int(match.group(1)):02d}"


def extract_sensor_id(text: str) -> str:
    match = _SENSOR_RE.search(text or "")
    return match.group(0).upper() if match else ""


def extract_step_ids(text: str) -> tuple[str, str]:
    found = _STEP_RE.findall(text or "")
    if len(found) >= 2:
        return found[0], found[1]
    if len(found) == 1:
        return "", found[0]
    return "", ""


@dataclass
class TurnMemory:
    """Alertas, transições e propostas de FP já apresentados neste turno."""

    _instance: ClassVar[TurnMemory | None] = None
    notified_alerts: set[str] = field(default_factory=set)
    notified_step_transitions: set[str] = field(default_factory=set)
    fp_proposals: set[str] = field(default_factory=set)

    @classmethod
    def get(cls) -> TurnMemory:
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    @classmethod
    def reset(cls) -> None:
        if cls._instance is not None:
            cls._instance.notified_alerts.clear()
            cls._instance.notified_step_transitions.clear()
            cls._instance.fp_proposals.clear()
        cls._instance = None

    def alert_key(self, process_id: str, sensor_id: str, level: str) -> str:
        return f"{process_id}:{sensor_id}:{level}"

    def should_notify_alert(self, process_id: str, sensor_id: str, level: str) -> bool:
        if not process_id:
            return True
        sid = sensor_id or "_"
        return self.alert_key(process_id, sid, level) not in self.notified_alerts

    def record_alert(self, process_id: str, sensor_id: str, level: str) -> None:
        if not process_id:
            return
        self.notified_alerts.add(self.alert_key(process_id, sensor_id or "_", level))

    def clear_alert(self, process_id: str, sensor_id: str) -> None:
        prefix = f"{process_id}:{sensor_id}:"
        self.notified_alerts = {key for key in self.notified_alerts if not key.startswith(prefix)}

    def should_notify_step(self, process_id: str, from_step: str, to_step: str) -> bool:
        if not process_id or not to_step:
            return True
        key = f"{process_id}:{from_step}:{to_step}"
        return key not in self.notified_step_transitions

    def record_step(self, process_id: str, from_step: str, to_step: str) -> None:
        if not process_id or not to_step:
            return
        self.notified_step_transitions.add(f"{process_id}:{from_step}:{to_step}")

    def has_fp(self, process_id: str, section: str, field: str, row_id: int = 0) -> bool:
        return self._fp_key(process_id, section, field, row_id) in self.fp_proposals

    def record_fp(self, process_id: str, section: str, field: str, row_id: int = 0) -> None:
        if process_id and section and field:
            self.fp_proposals.add(self._fp_key(process_id, section, field, row_id))

    def _fp_key(self, process_id: str, section: str, field: str, row_id: int = 0) -> str:
        if row_id:
            return f"{process_id}:{section}:{field}:{row_id}"
        return f"{process_id}:{section}:{field}"

    def clear_fp(self, process_id: str) -> None:
        prefix = f"{process_id}:"
        self.fp_proposals = {key for key in self.fp_proposals if not key.startswith(prefix)}

    def summary_for_prompt(self) -> str:
        alerts = sorted(self.notified_alerts) or ["(nenhum)"]
        steps = sorted(self.notified_step_transitions) or ["(nenhuma)"]
        fps = sorted(self.fp_proposals) or ["(nenhuma)"]
        return (
            "Memória do turno: "
            f"alertas já notificados: {', '.join(alerts)}. "
            f"Transições: {', '.join(steps)}. "
            f"Campos FP já perguntados/gravados: {', '.join(fps)}. "
            "Não repetir o mesmo alerta no mesmo nível. "
            "Se notify_user retornar action=suppressed, não insista."
        )


def infer_kind(
    *,
    kind: str,
    message: str,
    sensor_id: str,
    previous_step_id: str,
    current_step_id: str,
) -> str:
    if kind in {"alert", "step", "info"}:
        return kind
    if sensor_id or extract_sensor_id(message):
        return "alert"
    if previous_step_id or current_step_id or "→" in message or "->" in message:
        from_s, to_s = extract_step_ids(message)
        if previous_step_id or current_step_id or from_s or to_s:
            return "step"
    return "info"
