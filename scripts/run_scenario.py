#!/usr/bin/env python3
"""Executa um perfil de simulação sem o agente LLM (E2-T2)."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from simulation.scenario_runner import (
    demo_script_text,
    load_plant,
    plant_for_process_profile,
    snapshot_eval,
)


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    parser = argparse.ArgumentParser(
        description="Executa planta/perfil de simulação (sem LLM).",
    )
    parser.add_argument("--process", help="Processo único (ex.: CA02)")
    parser.add_argument("--profile", help="Nome do perfil (ex.: bearing_overheat)")
    parser.add_argument(
        "--plant",
        help="JSON da planta, atalho banca, ou plant_config.json",
    )
    parser.add_argument("--ticks", type=int, default=1)
    parser.add_argument(
        "--mode",
        choices=["eval", "demo"],
        default="eval",
        help="eval = JSON; demo = roteiro de apresentação",
    )
    parser.add_argument("--json", action="store_true", dest="as_json")
    args = parser.parse_args()

    if args.mode == "demo":
        print(demo_script_text())
        return 0

    if args.process and args.profile:
        plant = plant_for_process_profile(args.process, args.profile)
    else:
        plant = load_plant(args.plant)

    payload = snapshot_eval(plant=plant, ticks=args.ticks)
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
