#!/usr/bin/env python3
"""CLI de controle da simulação (E1-T4)."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from simulation.control import SimCommandResult, execute_command, parse_cli_argv
from simulation.engine import SimulationEngine


def _ensure_plant(sim: SimulationEngine) -> None:
    for entry in sim.plant.processes:
        try:
            sim.ensure_process(entry.process_id, entry.status)
        except FileNotFoundError:
            continue


def _print_result(result: SimCommandResult, *, as_json: bool) -> None:
    if as_json:
        print(json.dumps({"ok": result.ok, "message": result.message, "details": result.details}, ensure_ascii=False, indent=2))
        return
    prefix = "OK" if result.ok else "ERRO"
    print(f"{prefix}: {result.message}")
    if result.details:
        print(json.dumps(result.details, ensure_ascii=False, indent=2))


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    parser = argparse.ArgumentParser(
        description="Controle manual da simulação industrial (SimulationEngine).",
    )
    parser.add_argument(
        "command",
        nargs=argparse.REMAINDER,
        help="Subcomando: status|set|event|advance|reset-turn ...",
    )
    parser.add_argument(
        "--tick",
        action="store_true",
        help="Executa tick_all() após o comando",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Saída em JSON",
    )
    args = parser.parse_args()

    cmd = parse_cli_argv(args.command)
    if cmd is None:
        print(
            "Uso: sim_ctl.py status | status CA01 | set CA02 SEN-BRT-02 71 warning | "
            "event CA01 vehicle_arrived 3 | advance CA01 --minutes 12 | reset-turn",
            file=sys.stderr,
        )
        return 2

    sim = SimulationEngine.get()
    _ensure_plant(sim)
    result = execute_command(cmd, sim)
    if args.tick and result.ok:
        sim.tick_all()
    _print_result(result, as_json=args.json)
    return 0 if result.ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
