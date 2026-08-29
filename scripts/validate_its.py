#!/usr/bin/env python3
"""Valida IT_CA01–IT_CA10 contra o SimulationEngine (E2-T3)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from simulation.it_validation import validate_all, write_report

DEFAULT_REPORT = ROOT / "output" / "validation" / "scenarios_report.json"


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    parser = argparse.ArgumentParser(description="Valida ITs CA01–CA10.")
    parser.add_argument(
        "--report",
        type=Path,
        default=DEFAULT_REPORT,
        help="Caminho do JSON de saída",
    )
    args = parser.parse_args()

    report = validate_all()
    write_report(report, args.report)
    print(
        f"ITs {report['passed']}/{report['total']} ok · "
        f"{report['fail_count']} fail · {report['warning_count']} warn"
    )
    print(f"Relatório: {args.report}")
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
