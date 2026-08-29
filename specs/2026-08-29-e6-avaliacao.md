# Épico E6 — Avaliação científica (MVP)

| Campo | Valor |
|-------|-------|
| Data | 2026-08-29 |
| Status | snapshot |
| Escopo | 8 gold YAML, runner replay/rules, métricas FP e RAG, sem DeepSeek |
| Predecessor | [`specs/2026-08-29-e5-rag.md`](2026-08-29-e5-rag.md) |

A planta continua sendo o `SimulationEngine`. O número da monografia no pytest **não** é o ReAct live: é um **replay de tool calls** reais contra os mesmos gold, mais um **baseline if/else** sem TurnMemory, FP assist ou RAG. `--live-llm` fica fora deste corte (E12). G3 neste snapshot = **≥ 90% dos 8 gold com `actor=replay`** (alvo: 8/8). G4 = tabela replay vs rules.

Oito YAML em `evaluation/scenarios/gold/` cobrem o pack banca: alerta CA02, anti-spam E3, CA07 idle, A.1→A.2, FP DDS, três linhas seção D, flatten RAG A.2, óleo CA03. Os 15 do SPEC não entram. Fixtures em `evaluation/fixtures/traces/<id>.jsonl`.

`python scripts/run_eval.py --actor both` escreve `output/evaluation/report.json` + `summary.csv` (gitignorados). `token_cost` / `latency_p95` / `cycles_to_resolution` são `null`. RAG no relatório é flatten-only (20/20) se não houver `rag_report.json` pós-ingest. E4-T4: `evaluate_fp` contra `evaluation/ground_truth/fp/CA01_shift1.json` (DDS + 3 tickets).

## Como testar

```bash
python scripts/run_eval.py --actor replay
python scripts/run_eval.py --actor both
```

Pack banca **não muda**: 71 °C no tick 1, silêncio no tick 2, FP com `s`. O eval só mede.

Testes: `tests/test_eval_gold.py`, `tests/test_eval_runner.py`, `tests/test_rule_agent.py`, `tests/test_fp_metrics.py`.
