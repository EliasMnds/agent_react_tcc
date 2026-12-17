#!/usr/bin/env python3
"""Eval gold offline: replay de tools ou baseline de regras (E6)."""

from __future__ import annotations

import argparse
import csv
import json
import sys
import tempfile
from collections import defaultdict
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from evaluation.fp_metrics import evaluate_fp
from evaluation.gold import load_all_gold
from evaluation.runner import build_eval_registry, run_actor
from evaluation.scorer import _notify_traces
from rag.it_flatten import flatten_docs_dir
from tools.tool6_full_FP.fp_store import FpStore

REPORT_JSON = ROOT / "output" / "evaluation" / "report.json"
REPORT_CSV = ROOT / "output" / "evaluation" / "summary.csv"
GT_FP = ROOT / "evaluation" / "ground_truth" / "fp" / "CA01_shift1.json"
RAG_REPORT = ROOT / "output" / "evaluation" / "rag_report.json"
GOLD_PASS_TARGET = 0.90


def _rates(scored: dict[str, Any]) -> dict[str, float | None]:
    checks = scored.get("checks") or []
    notify_checks = [c for c in checks if c.get("type") == "notify"]
    detection = (
        sum(1 for c in notify_checks if c.get("ok")) / len(notify_checks)
        if notify_checks
        else None
    )
    notifies = _notify_traces(scored.get("traces") or [])
    notified = [n for n in notifies if n.get("action") == "notified"]
    expected = len(notify_checks)
    extras = max(0, len(notified) - expected)
    fpr = extras / max(len(notified), 1) if notified or extras else 0.0
    return {"detection_rate": detection, "false_positive_rate": fpr}


def _rag_block() -> dict[str, Any]:
    if RAG_REPORT.is_file():
        data = json.loads(RAG_REPORT.read_text(encoding="utf-8"))
        return {
            "source": "rag_report.json",
            "hit_at_3": data.get("hit_at_k"),
            "mrr": data.get("mrr"),
            "n": data.get("n"),
        }
    from eval_rag import flatten_gold_hit, load_queries

    queries = load_queries()
    chunks = flatten_docs_dir(ROOT / "data" / "processo_ouro")
    by_proc: dict[str, list] = defaultdict(list)
    for chunk in chunks:
        by_proc[chunk.procedimento].append(chunk)
    hits = sum(1 for q in queries if flatten_gold_hit(q, by_proc))
    return {
        "source": "flatten_only",
        "rag_flatten_gold": f"{hits}/{len(queries)}",
        "hit_at_3": None,
    }


def _fp_block(replay_rows: list[dict[str, Any]]) -> dict[str, Any]:
    expected = json.loads(GT_FP.read_text(encoding="utf-8"))
    dds = {"fields": [expected["fields"][0]]}
    tickets = {"fields": expected["fields"][1:]}
    parts: list[dict[str, Any]] = []
    for row in replay_rows:
        if row.get("id") == "CA01_fp_auto" and row.get("fp_actual"):
            parts.append(evaluate_fp(row["fp_actual"], dds))
        if row.get("id") == "CA01_section_d" and row.get("fp_actual"):
            parts.append(evaluate_fp(row["fp_actual"], tickets))
    if not parts:
        return {"precision": None, "recall": None}
    precision = sum(p["precision"] for p in parts) / len(parts)
    recall = sum(p["recall"] for p in parts) / len(parts)
    return {
        "precision": precision,
        "recall": recall,
        "parts": parts,
    }


def run_eval(*, actor: str) -> dict[str, Any]:
    scenarios = load_all_gold()
    registry = build_eval_registry()
    results: list[dict[str, Any]] = []
    with tempfile.TemporaryDirectory() as tmp:
        fp_dir = Path(tmp)
        for scenario in scenarios:
            scored = run_actor(
                scenario,
                actor=actor,
                fp_dir=fp_dir / str(scenario["id"]),
                registry=registry,
            )
            rates = _rates(scored)
            entry = {
                "id": scored["id"],
                "actor": actor,
                "passed": scored["passed"],
                "pass_rate": scored["pass_rate"],
                "tool_sequence_match": scored.get("tool_sequence_match"),
                "checks": scored["checks"],
                **rates,
            }
            if actor == "replay" and scored["id"] in {"CA01_fp_auto", "CA01_section_d"}:
                entry["fp_actual"] = FpStore.get().to_dict("CA01")
            results.append(entry)

    passed = sum(1 for r in results if r["passed"])
    n = len(results) or 1
    report: dict[str, Any] = {
        "actor": actor,
        "n": len(results),
        "gold_pass_rate": passed / n,
        "target_gold_pass_rate": GOLD_PASS_TARGET,
        "token_cost": None,
        "latency_p95": None,
        "cycles_to_resolution": None,
        "note": "live-llm fora do corte E6 MVP",
        "scenarios": [{k: v for k, v in r.items() if k != "fp_actual"} for r in results],
        "rag": _rag_block(),
    }
    if actor == "replay":
        report["fp_field_accuracy"] = _fp_block(results)
    return report


def write_reports(replay: dict[str, Any], rules: dict[str, Any] | None) -> None:
    REPORT_JSON.parent.mkdir(parents=True, exist_ok=True)
    payload = {"replay": replay, "rules": rules}
    REPORT_JSON.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    rows = [
        {
            "actor": "replay",
            "gold_pass_rate": replay["gold_pass_rate"],
            "fp_precision": (replay.get("fp_field_accuracy") or {}).get("precision"),
            "fp_recall": (replay.get("fp_field_accuracy") or {}).get("recall"),
            "rag": replay.get("rag"),
        }
    ]
    if rules:
        rows.append(
            {
                "actor": "rules",
                "gold_pass_rate": rules["gold_pass_rate"],
                "fp_precision": None,
                "fp_recall": None,
                "rag": None,
            }
        )
    with REPORT_CSV.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=["actor", "gold_pass_rate", "fp_precision", "fp_recall", "rag"],
        )
        writer.writeheader()
        for row in rows:
            flat = {**row, "rag": json.dumps(row["rag"], ensure_ascii=False) if row["rag"] else ""}
            writer.writerow(flat)


LIVE_REPORT_JSON = ROOT / "output" / "evaluation" / "live_report.json"
LIVE_REPORT_CSV = ROOT / "output" / "evaluation" / "live_summary.csv"
LIVE_LOG_ROOT = ROOT / "output" / "evaluation" / "live_logs"


def _write_live_reports(report: dict[str, Any], json_path: Path) -> None:
    json_path.parent.mkdir(parents=True, exist_ok=True)
    json_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    fields = [
        "scenario_id", "n_runs", "pass_at_1", "pass_all", "infra_errors", "llm_calls_mean",
        "total_tokens_mean", "cycle_latency_mean_s", "cycle_latency_p95_s",
        "cost_peak_usd_per_cycle", "cost_offpeak_usd_per_cycle", "false_alarms_total",
        "info_notifies_mean", "hitl_violations_total",
    ]
    rows = [{"scenario_id": sid, **summary} for sid, summary in report["per_scenario"].items()]
    rows.append({"scenario_id": "ALL", **report["overall"]})
    with LIVE_REPORT_CSV.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def run_live(args: argparse.Namespace) -> int:
    import config
    from evaluation.live_runner import ensure_api_key, run_live_eval

    if args.model:
        config.DEEPSEEK_MODEL = args.model
    if not ensure_api_key():
        print("DEEPSEEK_API_KEY ausente (ambiente ou .env). Abortando.", file=sys.stderr)
        return 2

    scenarios = load_all_gold()
    if args.scenarios:
        wanted = {s.strip() for s in args.scenarios.split(",") if s.strip()}
        unknown = wanted - {s["id"] for s in scenarios}
        if unknown:
            print(f"Cenários desconhecidos: {', '.join(sorted(unknown))}", file=sys.stderr)
            return 2
        scenarios = [s for s in scenarios if s["id"] in wanted]

    json_path = args.out if args.out != REPORT_JSON else LIVE_REPORT_JSON
    print(
        f"live: modelo={config.DEEPSEEK_MODEL}  cenários={len(scenarios)}  execuções={args.runs}  "
        f"teto=US$ {args.max_cost_usd if args.max_cost_usd is not None else 'sem'}"
    )

    def on_run(row: dict[str, Any], results: list[dict[str, Any]]) -> None:
        status = "ok " if row["passed"] else "FALHA"
        print(
            f"  [{len(results):3d}] {row['scenario_id']:<22} run {row['run']}  {status}  "
            f"chamadas={row['llm_calls']:<2} tokens={row['prompt_tokens'] + row['completion_tokens']:<7} "
            f"{row['duration_s']:5.1f}s  US$ {row['cost_peak_usd']:.4f}"
        )
        if not row["passed"]:
            for check in row["failed_checks"]:
                print(f"        x {check['type']}: {check['detail']}")

    with tempfile.TemporaryDirectory() as tmp:
        report = run_live_eval(
            scenarios,
            runs=args.runs,
            work_dir=Path(tmp),
            log_root=LIVE_LOG_ROOT,
            max_cost_usd=args.max_cost_usd,
            on_run=on_run,
            run_offset=args.run_offset,
        )
    _write_live_reports(report, json_path)
    overall = report["overall"]
    print(
        f"live pass@1={overall['pass_at_1']:.0%} n={overall['n_runs']}  "
        f"custo(pico)=US$ {overall['cost_peak_usd_total']:.4f}  "
        f"custo(fora de pico)=US$ {overall['cost_offpeak_usd_total']:.4f}"
    )
    if report["aborted"]:
        print(f"ABORTADO: {report['abort_reason']}", file=sys.stderr)
    print(f"Relatório: {json_path}")
    return 1 if report["aborted"] else 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Eval gold (replay, rules ou live com DeepSeek).")
    parser.add_argument("--actor", choices=["replay", "rules", "both", "live"], default="replay")
    parser.add_argument("--run-offset", type=int, default=0, help="live: índice inicial das execuções (para rodar em paralelo)")
    parser.add_argument("--out", type=Path, default=REPORT_JSON)
    parser.add_argument("--runs", type=int, default=5, help="live: execuções por cenário")
    parser.add_argument("--scenarios", default="", help="live: ids separados por vírgula")
    parser.add_argument("--max-cost-usd", type=float, default=None, help="live: teto (preço de pico)")
    parser.add_argument("--model", default="", help="live: sobrescreve config.DEEPSEEK_MODEL")
    args = parser.parse_args()

    if args.actor == "live":
        return run_live(args)

    replay = run_eval(actor="replay") if args.actor in {"replay", "both"} else None
    rules = run_eval(actor="rules") if args.actor in {"rules", "both"} else None
    if args.actor == "replay":
        write_reports(replay, None)
        print(f"replay gold_pass_rate={replay['gold_pass_rate']:.0%}  n={replay['n']}")
    elif args.actor == "rules":
        write_reports({"gold_pass_rate": None, "n": 0, "scenarios": [], "rag": {}}, rules)
        print(f"rules gold_pass_rate={rules['gold_pass_rate']:.0%}  n={rules['n']}")
    else:
        write_reports(replay, rules)
        print(
            f"replay={replay['gold_pass_rate']:.0%}  rules={rules['gold_pass_rate']:.0%}  "
            f"n={replay['n']}"
        )

    target_report = replay or rules
    print(f"Relatório: {args.out}")
    if replay and replay["gold_pass_rate"] < GOLD_PASS_TARGET:
        print("Abaixo do alvo gold_pass_rate ≥ 90%.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
