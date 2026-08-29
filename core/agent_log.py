"""Ring buffer do ciclo ReAct (E7) + JSONL de auditoria (E8)."""

from __future__ import annotations

import json
import time
from collections import deque
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, ClassVar

import config

_DASHBOARD_MAX = 500
_JSONL_MAX = 4000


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

    def append(self, kind: str, text: str) -> None:
        cleaned = (text or "").strip()
        if len(cleaned) > _DASHBOARD_MAX:
            cleaned = cleaned[: _DASHBOARD_MAX - 3] + "..."
        self._events.append(
            {
                "ts": datetime.now().strftime("%H:%M:%S"),
                "kind": kind,
                "text": cleaned,
            }
        )

    def recent(self, n: int = 40) -> list[dict[str, Any]]:
        items = list(self._events)
        if n <= 0:
            return items
        return items[-n:]

    def set_pending_ask(self, payload: dict[str, Any] | None) -> None:
        self.pending_ask = payload

    def clear_pending_ask(self) -> None:
        self.pending_ask = None

    def begin_cycle(self) -> int:
        self.cycle_id += 1
        self._cycle_t0 = time.perf_counter()
        return self.cycle_id

    def end_cycle(self, tokens: int | None = None) -> None:
        duration_ms = None
        if self._cycle_t0 is not None:
            duration_ms = int((time.perf_counter() - self._cycle_t0) * 1000)
        self.record(
            "cycle_end",
            dashboard_kind=None,
            duration_ms=duration_ms,
            tokens=tokens,
        )
        self._cycle_t0 = None

    def cycle_in_progress(self) -> bool:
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
        display = kind if dashboard_kind == "" else dashboard_kind
        if display:
            self.append(display, text)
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
