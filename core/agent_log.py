"""Ring buffer do ciclo ReAct (E7) + JSONL de auditoria (E8)."""

from __future__ import annotations

import json
import threading
import time
from collections import deque
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, ClassVar

import config

_DASHBOARD_MAX = 500
_JSONL_MAX = 4000
_CHAT_MAX = 80
_DASHBOARD_EVENT_FIELDS = ("level", "notify_kind", "action")

CHAT_STATUS_LABELS: dict[str, str] = {
    "": "",
    "queued": "Na fila do consultor…",
    "thinking": "Interpretando a pergunta…",
    "rag": "Buscando no manual (embeddings)…",
    "sensors": "Lendo sensores…",
    "monitor": "Consultando o estado da planta…",
    "time": "Consultando o horário do cenário…",
    "fp": "Lendo a Folha de Processo…",
    "answering": "Compondo a resposta…",
}


def _jsonl_enabled() -> bool:
    return bool(getattr(config, "LOG_JSONL", True))


def _default_log_dir() -> Path:
    return Path(getattr(config, "LOG_DIR", Path(__file__).resolve().parents[1] / "output" / "logs"))


@dataclass
class AgentLog:
    """Últimos eventos do dashboard + pergunta HITL + arquivo JSONL diário."""

    _instance: ClassVar[AgentLog | None] = None
    _events: deque[dict[str, Any]] = field(default_factory=lambda: deque(maxlen=200))
    pending_ask: dict[str, Any] | None = None
    cycle_id: int = 0
    _cycle_t0: float | None = None
    _log_dir: Path | None = None
    _jsonl: bool | None = None
    _lock: threading.RLock = field(default_factory=threading.RLock)
    chat_messages: list[dict[str, Any]] = field(default_factory=list)
    chat_status: str = ""

    def __post_init__(self) -> None:
        if self._log_dir is None:
            self._log_dir = _default_log_dir()
        if self._jsonl is None:
            self._jsonl = _jsonl_enabled()

    @classmethod
    def get(cls) -> AgentLog:
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    @classmethod
    def reset(
        cls,
        *,
        log_dir: Path | None = None,
        jsonl: bool | None = None,
    ) -> None:
        if log_dir is None and jsonl is None:
            cls._instance = None
            return
        cls._instance = cls(_log_dir=log_dir, _jsonl=jsonl)

    def append(self, kind: str, text: str, **extra: Any) -> None:
        cleaned = (text or "").strip()
        if len(cleaned) > _DASHBOARD_MAX:
            cleaned = cleaned[: _DASHBOARD_MAX - 3] + "..."
        event: dict[str, Any] = {
            "ts": datetime.now().strftime("%H:%M:%S"),
            "kind": kind,
            "text": cleaned,
        }
        for key, value in extra.items():
            if value is not None:
                event[key] = value
        with self._lock:
            self._events.append(event)

    def recent(self, n: int = 40) -> list[dict[str, Any]]:
        with self._lock:
            items = list(self._events)
        if n <= 0:
            return items
        return items[-n:]

    def set_pending_ask(self, payload: dict[str, Any] | None) -> None:
        with self._lock:
            self.pending_ask = payload

    def clear_pending_ask(self) -> None:
        with self._lock:
            self.pending_ask = None

    def get_pending_ask(self) -> dict[str, Any] | None:
        with self._lock:
            return self.pending_ask

    def append_chat(self, role: str, text: str) -> None:
        entry = {
            "role": role,
            "text": (text or "").strip(),
            "ts": datetime.now().strftime("%H:%M:%S"),
        }
        with self._lock:
            self.chat_messages.append(entry)
            if len(self.chat_messages) > _CHAT_MAX:
                self.chat_messages = self.chat_messages[-_CHAT_MAX:]

    def set_chat_status(self, status: str) -> None:
        with self._lock:
            self.chat_status = status

    def set_chat_status_if_idle(self, status: str) -> None:
        with self._lock:
            if not self.chat_status:
                self.chat_status = status

    def chat_snapshot(self) -> dict[str, Any]:
        with self._lock:
            status = self.chat_status
            messages = list(self.chat_messages)
        return {
            "messages": messages,
            "status": status,
            "status_label": CHAT_STATUS_LABELS.get(status, status),
            "busy": bool(status),
        }

    def begin_cycle(self) -> int:
        with self._lock:
            self.cycle_id += 1
            self._cycle_t0 = time.perf_counter()
            return self.cycle_id

    def end_cycle(self, tokens: int | None = None) -> None:
        with self._lock:
            duration_ms = None
            if self._cycle_t0 is not None:
                duration_ms = int((time.perf_counter() - self._cycle_t0) * 1000)
            self._cycle_t0 = None
        self.record(
            "cycle_end",
            dashboard_kind=None,
            duration_ms=duration_ms,
            tokens=tokens,
        )

    def cycle_in_progress(self) -> bool:
        with self._lock:
            return self._cycle_t0 is not None

    def record(
        self,
        kind: str,
        text: str = "",
        *,
        dashboard_kind: str | None = "",
        **fields: Any,
    ) -> dict[str, Any]:
        """Grava no deque (E7) e no JSONL (E8). dashboard_kind=None = só arquivo."""
        with self._lock:
            display = kind if dashboard_kind == "" else dashboard_kind
            if display:
                dash = {
                    key: fields[key]
                    for key in _DASHBOARD_EVENT_FIELDS
                    if fields.get(key) is not None
                }
                self.append(display, text, **dash)
            payload: dict[str, Any] = {
                "ts": datetime.now().isoformat(timespec="seconds"),
                "cycle_id": self.cycle_id,
                "kind": kind,
            }
            cleaned = (text or "").strip()
            if cleaned:
                payload["text"] = cleaned[:_JSONL_MAX]
            for key, value in fields.items():
                if value is not None:
                    payload[key] = value
            self._write_jsonl(payload)
            return payload

    def jsonl_path(self, day: datetime | None = None) -> Path:
        stamp = (day or datetime.now()).strftime("%Y-%m-%d")
        assert self._log_dir is not None
        return Path(self._log_dir) / f"agent_{stamp}.jsonl"

    def _write_jsonl(self, payload: dict[str, Any]) -> None:
        if not self._jsonl:
            return
        path = self.jsonl_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(payload, ensure_ascii=False) + "\n")
