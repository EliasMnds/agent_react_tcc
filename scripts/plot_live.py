#!/usr/bin/env python3
"""Gera as figuras do Capítulo 4 a partir de live_report.json (e v1, se existir)."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DIR = ROOT / "docs" / "examples" / "live"
OUT_DIR = ROOT / "texto_tcc" / "figuras"


def _short(name: str) -> str:
    return name.replace("_", "\n", 1)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dir", type=Path, default=DEFAULT_DIR)
    parser.add_argument("--out", type=Path, default=OUT_DIR)
    args = parser.parse_args()

    v2 = json.loads((args.dir / "live_report.json").read_text(encoding="utf-8"))
    v1_path = args.dir / "live_report_v1.json"
    v1 = json.loads(v1_path.read_text(encoding="utf-8")) if v1_path.is_file() else None
    args.out.mkdir(parents=True, exist_ok=True)

    ids = v2["scenario_ids"]
    x = range(len(ids))

    # Figura 7: pass@1 por cenário (v1 x v2)
    fig, ax = plt.subplots(figsize=(9, 4))
    width = 0.38
    if v1:
        ax.bar([i - width / 2 for i in x], [100 * v1["per_scenario"][s]["pass_at_1"] for s in ids],
               width, label="v1 (antes das correções do harness)", color="#b0b0b0")
    ax.bar([i + (width / 2 if v1 else 0) for i in x], [100 * v2["per_scenario"][s]["pass_at_1"] for s in ids],
           width if v1 else 0.6, label="v2 (avaliação final)", color="#1f5fa8")
    ax.set_xticks(list(x))
    ax.set_xticklabels([_short(s) for s in ids], fontsize=7)
    ax.set_ylabel("pass@1 (%)")
    ax.set_ylim(0, 120)
    ax.legend(fontsize=8, loc="upper center", ncol=2)
    ax.grid(axis="y", alpha=0.3)
    fig.tight_layout()
    fig.savefig(args.out / "fig07_pass_por_cenario.png", dpi=200)
    plt.close(fig)

    # Figura 8: latência por ciclo
    per = {s: [] for s in ids}
    for run in v2["runs"]:
        per[run["scenario_id"]].extend(run["cycle_durations_s"])
    fig, ax = plt.subplots(figsize=(9, 4))
    ax.boxplot([per[s] for s in ids], showmeans=True)
    ax.axhline(60, color="#c0392b", linestyle="--", linewidth=1, label="intervalo de referência de 60 s")
    ax.set_xticks(range(1, len(ids) + 1))
    ax.set_xticklabels([_short(s) for s in ids], fontsize=7)
    ax.set_ylabel("latência do ciclo (s)")
    ax.legend(fontsize=8)
    ax.grid(axis="y", alpha=0.3)
    fig.tight_layout()
    fig.savefig(args.out / "fig08_latencia_por_ciclo.png", dpi=200)
    plt.close(fig)
    print(args.out)


if __name__ == "__main__":
    main()
