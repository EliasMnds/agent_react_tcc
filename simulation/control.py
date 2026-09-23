"""Parser e executor de comandos manuais de simulação (E1-T4)."""

from __future__ import annotations

import shlex
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from simulation.models import SensorOverride
from tools.tool1_monitor_process.scenario_engine import normalize_process_id

if TYPE_CHECKING:
    from simulation.engine import SimulationEngine

_VALID_STATUSES = frozenset({"normal", "warning", "critical"})
_VALID_SUBCOMMANDS = frozenset({"status", "set", "event", "advance", "reset-turn"})


@dataclass(frozen=True)
class SimCommand:
    subcommand: str
    process_id: str
    args: tuple[str, ...] = ()
    minutes: float | None = None


@dataclass
class SimCommandResult:
    ok: bool
    message: str
    details: dict = field(default_factory=dict)


def parse_command_line(line: str, *, ui_mode: str) -> SimCommand | None:
    """Parseia linha stdin. Retorna None se não for comando de simulação."""
    stripped = line.strip()
    if not stripped:
        return None

    if ui_mode == "operador":
        if not stripped.startswith("/sim"):
            return None
        body = stripped[4:].strip()
        if not body:
            return None
        tokens = shlex.split(body)
    else:
        if stripped.startswith("/sim"):
            body = stripped[4:].strip()
            if not body:
                return None
            tokens = shlex.split(body)
        elif stripped.startswith("sim "):
            tokens = shlex.split(stripped)
            if tokens and tokens[0] == "sim":
                tokens = tokens[1:]
        else:
            return None

    if not tokens or tokens[0] not in _VALID_SUBCOMMANDS:
        return None

    subcommand = tokens[0]
    if subcommand == "status":
        if len(tokens) < 2 or tokens[1].upper() in {"ALL", "*"}:
            return SimCommand(subcommand=subcommand, process_id="")
        return SimCommand(subcommand=subcommand, process_id=normalize_process_id(tokens[1]))

    if subcommand == "reset-turn":
        return SimCommand(subcommand=subcommand, process_id="")

    if subcommand == "set":
        if len(tokens) < 4:
            return None
        status = tokens[4] if len(tokens) > 4 else "normal"
        if status not in _VALID_STATUSES:
            return None
        return SimCommand(
            subcommand=subcommand,
            process_id=normalize_process_id(tokens[1]),
            args=(tokens[2], tokens[3], status),
        )

    if subcommand == "event":
        if len(tokens) < 3:
            return None
        return SimCommand(
            subcommand=subcommand,
            process_id=normalize_process_id(tokens[1]),
            args=tuple(tokens[2:]),
        )

    if subcommand == "advance":
        if len(tokens) < 2:
            return None
        minutes = 12.0
        if "--minutes" in tokens:
            idx = tokens.index("--minutes")
            if idx + 1 >= len(tokens):
                return None
            try:
                minutes = float(tokens[idx + 1])
            except ValueError:
                return None
        return SimCommand(
            subcommand=subcommand,
            process_id=normalize_process_id(tokens[1]),
            minutes=minutes,
        )

    return None


def parse_cli_argv(argv: list[str]) -> SimCommand | None:
    """Parseia argv do scripts/sim_ctl.py (sem prefixo sim)."""
    if not argv:
        return None
    line = "sim " + " ".join(shlex.quote(arg) for arg in argv)
    return parse_command_line(line, ui_mode="programador")


def execute_command(cmd: SimCommand, engine: SimulationEngine) -> SimCommandResult:
    """Executa um comando contra o SimulationEngine."""
    if cmd.subcommand == "reset-turn":
        from simulation.session import reset_turn

        reset_turn()
        return SimCommandResult(
            ok=True,
            message="Memória do turno e Folha de Processo zeradas",
            details={"reset": "turn_memory_and_fp"},
        )

    if cmd.subcommand == "status" and not cmd.process_id:
        details = engine.get_plant_status()
        n = details.get("count", 0)
        attention = sum(
            1 for row in details.get("processes", []) if row.get("needs_attention")
        )
        return SimCommandResult(
            ok=True,
            message=f"Planta · {n} processos · {attention} com atenção",
            details=details,
        )

    try:
        engine.ensure_process(cmd.process_id)
    except FileNotFoundError as exc:
        return SimCommandResult(ok=False, message=str(exc))

    if cmd.subcommand == "status":
        details = engine.get_control_status(cmd.process_id)
        return SimCommandResult(
            ok=True,
            message=f"{cmd.process_id} · passo {details.get('current_step_id', '?')}",
            details=details,
        )

    if cmd.subcommand == "set":
        sensor_id, value_str, status = cmd.args
        try:
            value = float(value_str.replace(",", "."))
        except ValueError:
            return SimCommandResult(
                ok=False,
                message=f"Valor inválido: {value_str!r}",
            )
        engine.set_sensor(cmd.process_id, sensor_id, value, status)
        return SimCommandResult(
            ok=True,
            message=f"{cmd.process_id}/{sensor_id} = {value} ({status})",
            details={"sensor_id": sensor_id, "value": value, "status": status},
        )

    if cmd.subcommand == "event":
        event_type, payload = _map_event_args(cmd.args)
        if event_type is None:
            return SimCommandResult(
                ok=False,
                message=f"Evento desconhecido: {' '.join(cmd.args)}",
            )
        engine.inject_event(cmd.process_id, event_type, payload)
        return SimCommandResult(
            ok=True,
            message=f"Evento {event_type} injetado em {cmd.process_id}",
            details={"event_type": event_type, "payload": payload},
        )

    if cmd.subcommand == "advance":
        minutes = cmd.minutes if cmd.minutes is not None else 12.0
        before = engine.scenario.get_current_step_id(cmd.process_id)
        engine.advance_time(minutes, cmd.process_id)
        after = engine.scenario.get_current_step_id(cmd.process_id)
        return SimCommandResult(
            ok=True,
            message=f"{cmd.process_id} avançou {minutes:g} min · {before} → {after}",
            details={
                "minutes": minutes,
                "previous_step_id": before,
                "current_step_id": after,
            },
        )

    return SimCommandResult(ok=False, message=f"Subcomando desconhecido: {cmd.subcommand}")


def _map_event_args(args: tuple[str, ...]) -> tuple[str | None, dict]:
    if not args:
        return None, {}
    name = args[0].lower()
    if name == "vehicle_arrived":
        payload: dict = {"source": "manual"}
        if len(args) > 1:
            try:
                payload["vehicle_number"] = int(args[1])
            except ValueError:
                payload["vehicle_number"] = args[1]
        return "vehicle_event", payload
    if name == "sensor_alert":
        payload = {"source": "manual"}
        if len(args) > 1:
            payload["sensor_id"] = args[1]
        return "sensor_alert", payload
    return name, {"source": "manual", "args": list(args[1:])}
