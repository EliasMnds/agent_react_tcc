"""Runner de gold: planta + replay de tools ou baseline (E6-T2)."""

from __future__ import annotations

import json
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from core.metrics import RuntimeMetrics
from core.turn_memory import TurnMemory
from evaluation.baseline.rule_agent import run_rule_cycle
from evaluation.null_ui import NullUI
from evaluation.scorer import score_scenario
from simulation.control import SimCommand, execute_command
from simulation.engine import SimulationEngine, inject_for_tests
from simulation.plant_config import load_plant_config, resolve_plant_config_path
from tools.registry import ToolRegistry
from tools.tool1_monitor_process.tool import MonitorProcessTool
from tools.tool2_sensors.tool import SensorsTool
from tools.tool3_manual_rag.tool import ConsultManualTool
from tools.tool4_user_io.tool import AskUserTool, NotifyUserTool
from tools.tool5_get_current_time.tool import GetCurrentTimeTool
from tools.tool6_full_FP.fp_store import FpStore
from tools.tool6_full_FP.tool import ExportFpTool, FillFpFieldTool, GetFpStatusTool

ROOT = Path(__file__).resolve().parents[1]
TRACES_DIR = ROOT / "evaluation" / "fixtures" / "traces"


class EvalClock:
    """Relógio determinístico — o mesmo padrão dos testes E2/E4."""

    def __init__(self, start: datetime | None = None) -> None:
        self._current = start or datetime(2026, 7, 12, 6, 0, 0)

    def now(self) -> datetime:
        return self._current

    def advance(self, minutes: float) -> None:
        self._current += timedelta(minutes=minutes)


def build_eval_registry() -> ToolRegistry:
    registry = ToolRegistry()
    registry.register(MonitorProcessTool())
    registry.register(SensorsTool())
    registry.register(ConsultManualTool())
    registry.register(NotifyUserTool())
    registry.register(AskUserTool())
    registry.register(GetCurrentTimeTool())
    registry.register(GetFpStatusTool())
    registry.register(FillFpFieldTool())
    registry.register(ExportFpTool())
    return registry


def load_trace(scenario_id: str) -> list[dict[str, Any]]:
    path = TRACES_DIR / f"{scenario_id}.jsonl"
    if not path.is_file():
        return []
    rows: list[dict[str, Any]] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        rows.append(json.loads(stripped))
    return rows


def _install_null_ui() -> None:
    import core.ui as ui_mod

    ui_mod._ui = NullUI()


def _apply_setup(sim: SimulationEngine, setup: list[dict[str, Any]]) -> None:
    for step in setup or []:
        op = step.get("op")
        pid = step.get("process_id") or ""
        if op == "advance":
            cmd = SimCommand(
                subcommand="advance",
                process_id=pid,
                minutes=float(step.get("minutes") or 12),
            )
            execute_command(cmd, sim)
        elif op == "event":
            cmd = SimCommand(
                subcommand="event",
                process_id=pid,
                args=tuple(str(a) for a in (step.get("args") or [])),
            )
            execute_command(cmd, sim)
        elif op == "set":
            args = [str(a) for a in (step.get("args") or [])]
            if len(args) < 3:
                continue
            cmd = SimCommand(subcommand="set", process_id=pid, args=tuple(args[:3]))
            execute_command(cmd, sim)
        elif op == "tick":
            sim.tick_all()


def _bootstrap(scenario: dict[str, Any], fp_dir: Path) -> SimulationEngine:
    _install_null_ui()
    plant = load_plant_config(resolve_plant_config_path(str(scenario.get("plant") or "banca")))
    clock = EvalClock()
    inject_for_tests(now_fn=clock.now, plant=plant)
    sim = SimulationEngine.get()
    sim.eval_clock = clock  # o ator live avança o relógio entre ciclos
    FpStore.reset()
    FpStore._instance = FpStore(output_dir=fp_dir)
    TurnMemory.reset()
    for entry in plant.processes:
        try:
            sim.ensure_process(entry.process_id, entry.status)
        except FileNotFoundError:
            continue
    sim.tick_all()
    focus = scenario.get("chain_focus")
    if focus:
        sim.place_on_chain(str(focus))
    _apply_setup(sim, scenario.get("setup") or [])
    extra_ticks = max(0, int(scenario.get("max_ticks") or 0) - 1)
    for _ in range(extra_ticks):
        sim.tick_all()
    return sim


def _dispatch(registry: ToolRegistry, tool: str, args: dict[str, Any]) -> str:
    return registry.dispatch(tool, args or {})


def replay_trace(registry: ToolRegistry, sim: SimulationEngine, rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    traces: list[dict[str, Any]] = []
    for row in rows:
        tool = str(row.get("tool") or "")
        args = row.get("args") if isinstance(row.get("args"), dict) else {}
        if tool == "__tick__":
            sim.tick_all()
            traces.append({"tool": "__tick__", "args": {}, "observation": "{}"})
            continue
        if not tool:
            continue
        observation = _dispatch(registry, tool, args)
        traces.append({"tool": tool, "args": args, "observation": observation})
    return traces


def run_actor(
    scenario: dict[str, Any],
    *,
    actor: str,
    fp_dir: Path,
    registry: ToolRegistry | None = None,
) -> dict[str, Any]:
    registry = registry or build_eval_registry()
    sim = _bootstrap(scenario, fp_dir)
    fixture = load_trace(str(scenario["id"]))
    fixture_tools = [str(r.get("tool")) for r in fixture]

    if actor == "rules":
        traces = run_rule_cycle(registry)
        if any(e.get("type") == "notify_suppressed" for e in scenario.get("expectations") or []):
            sim.tick_all()
            traces.append({"tool": "__tick__", "args": {}, "observation": "{}"})
            traces.extend(run_rule_cycle(registry))
        scored = score_scenario(scenario=scenario, sim=sim, traces=traces, fixture_tools=None)
        scored["actor"] = "rules"
        scored["tool_sequence_match"] = None
        RuntimeMetrics.get().inc_cycles()
        return scored

    traces = replay_trace(registry, sim, fixture)
    scored = score_scenario(
        scenario=scenario,
        sim=sim,
        traces=traces,
        fixture_tools=fixture_tools,
    )
    scored["actor"] = "replay"
    RuntimeMetrics.get().inc_cycles()
    return scored
