#!/usr/bin/env python3
"""Inspeciona um live_report.json: trace de uma execução e taxonomia de falhas."""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT = ROOT / "output" / "evaluation" / "live_report.json"


def classify(run: dict) -> list[str]:
    """Categorias de falha (uma execução pode ter mais de uma)."""
    if run["passed"]:
        return []
    if run.get("infra_error"):
        return ["erro_de_api"]
    tools = run["tools"]
    failed = {c["type"] for c in run["failed_checks"]}
    out: list[str] = []
    if "notify_suppressed" in failed:
        out.append("nao_repetiu_alerta_no_ciclo_2" if "notify" not in failed else "sem_alerta_nos_dois_ciclos")
    elif "notify" in failed:
        out.append("nao_notificou")
    if "fp_filled" in failed or "fp_rows" in failed:
        if "fill_fp_field" not in tools:
            out.append("nao_gravou_fp")
        else:
            out.append("fp_incompleta")
    if "tool_called" in failed:
        out.append("ferramenta_esperada_ausente")
    if run.get("limit_reached"):
        out.append("limite_de_passos")
    if run.get("hitl_violations"):
        out.append("gravou_fp_sem_perguntar")
    return out or ["outro"]


def show_trace(report: dict, scenario_id: str, run_idx: int, max_obs: int) -> None:
    run = next(r for r in report["runs"] if r["scenario_id"] == scenario_id and r["run"] == run_idx)
    print(f"===== {scenario_id} run {run_idx} passed={run['passed']} cycles={run['cycles']}")
    for check in run["failed_checks"]:
        print(f"  x {check['type']}: {check['detail']}")
    for item in run["traces"]:
        args = json.dumps(item["args"], ensure_ascii=False)
        print(f"- {item['tool']} {args[:300]}")
        obs = item["observation"].replace("\n", " ")
        if item["tool"] == "monitor_process":
            flags = re.findall(r'"(needs_attention|attention_reason|step_advanced|current_step_id)":([^,}]+)', obs)
            print(f"    monitor: {flags[:12]}")
            events = re.findall(r'"pending_events":(\[[^\]]*\])', obs)
            print(f"    pending_events: {[e[:200] for e in events if e != '[]'][:3]}")
        else:
            print(f"    => {obs[:max_obs]}")
    for idx, text in enumerate(run["final_answers"], 1):
        print(f"FINAL[{idx}]: {text[:600]}")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--report", type=Path, default=DEFAULT)
    parser.add_argument("--trace", help="scenario_id:run (ex.: CA01_section_d:1)")
    parser.add_argument("--max-obs", type=int, default=400)
    args = parser.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    report = json.loads(args.report.read_text(encoding="utf-8"))
    if args.trace:
        sid, _, idx = args.trace.partition(":")
        show_trace(report, sid, int(idx or 1), args.max_obs)
        return 0

    by_cat: dict[str, Counter] = defaultdict(Counter)
    total: Counter = Counter()
    for run in report["runs"]:
        for cat in classify(run):
            by_cat[cat][run["scenario_id"]] += 1
            total[cat] += 1
    print(f"modelo configurado={report['configured_model']} api={report['models_reported_by_api']}")
    overall = report["overall"]
    print(f"pass@1={overall['pass_at_1']:.1%} em {overall['n_runs']} execuções\n")
    print("Taxonomia de falhas:")
    for cat, count in total.most_common():
        detail = ", ".join(f"{sid}={n}" for sid, n in sorted(by_cat[cat].items()))
        print(f"  {cat:<32} {count:>3}   {detail}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
