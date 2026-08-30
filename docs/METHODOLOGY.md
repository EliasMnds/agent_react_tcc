# Metodologia de avaliação (corte E6 neste repositório)

Documento para colar na monografia. Distingue o que **foi medido** do que permanece trabalho futuro. O runner é `python scripts/run_eval.py`; **não** existe flag `--live-llm` neste corte.

## 1. Hipóteses testáveis neste repo

| Id | Hipótese | Como se testa | Status neste corte |
|----|----------|---------------|--------------------|
| **H1** | O replay das traces gold cobre ≥ 90% dos 8 cenários (`gold_pass_rate`). | `run_eval.py --actor replay` | Testável; alvo 8/8. CI falha abaixo de 90%. |
| **H2** | O baseline *rules* (if/else) perde para o replay nos eixos anti-spam e FP (`TurnMemory`, `actionable_fields` / `fill_fp_field`). | `run_eval.py --actor both` | Testável: rules não usa memória de turno nem preenche FP. |
| **H3*** | ReAct + DeepSeek *live* supera *rules* nos mesmos 8 gold. | Eval com LLM real, tokens e latência | **Trabalho futuro.** Não é resultado deste corte. Inventar `token_cost` seria fraude. |

H3* não entra na tabela de resultados como evidência. G3 da monografia, neste snapshot, é **replay ≥ 90%**, não “o agente live passou 8/8”.

## 2. Variáveis

**Independente (VI):** `actor` ∈ {`replay`, `rules`}.

- `replay` — reproduz a sequência de tools em `evaluation/fixtures/traces/<id>.jsonl` contra a planta gold (mesmo `SimulationEngine` / `FpStore`).
- `rules` — `evaluation/baseline/rule_agent.py`: `monitor_process` + `sensors` em processos não idle; notifica **todo** `warning`/`critical` com `action: notified`. Sem `TurnMemory`, sem FP, sem RAG.

**Dependentes (VD):**

| Métrica | Origem | Notas |
|---------|--------|--------|
| `gold_pass_rate` | fração de cenários com todos os checks `ok` | Alvo replay ≥ 0,90 |
| Checks E6 | `plant_attention`, `sensor_status`, `notify`, `notify_suppressed`, `tool_called`, `fp_filled`, `fp_rows`, `rag_flatten`, `step_id` | Definidos em `evaluation/gold.py` |
| `detection_rate` / `false_positive_rate` | por cenário no `report.json` | Derivados dos checks de notify; `null` quando o gold não envolve alerta |
| Precisão/recall de FP | `evaluate_fp` nos gold CA01 FP | Só no relatório `replay` |
| `token_cost`, `latency_p95`, `cycles_to_resolution` | campos do relatório | Sempre `null` (não coletados no E6) |

## 3. Conjunto gold (8 YAML, não 15)

Os 15 cenários do `TCC_SPEC.md` **não** estão neste corte. Os oito ficheiros em `evaluation/scenarios/gold/`:

| `id` | O que cobre | `it_ref` |
|------|-------------|----------|
| `CA02_bearing_warning` | Pack banca: mancal 71 °C, warning, notify | `IT_CA02.json · A.3` |
| `CA02_no_duplicate` | Segundo tick: notify + `notify_suppressed` | (anti-spam E3) |
| `CA07_idle` | Linha parada, `needs_attention=false` | CA07 A.1 |
| `CA01_step_advanced` | A.1 → A.2 e notify de transição | CA01 |
| `CA01_fp_auto` | Checkbox DDS (`on_completion`) após HITL no replay | `IT_CA01.json · A.1` |
| `CA01_section_d` | Três linhas de caminhão na seção D | CA01 B.1 |
| `CA01_manual_a2` | Flatten RAG do passo A.2 | `IT_CA01.json · A.2` |
| `CA03_oil_overheat` | Óleo do cone 68 °C, warning | CA03 |

Cada YAML declara `plant`, `max_ticks`, `setup` e `expectations`. As traces de replay estão em `evaluation/fixtures/traces/`.

## 4. Protocolo

```bash
python scripts/run_eval.py --actor replay
python scripts/run_eval.py --actor both
```

- Saída: `output/evaluation/report.json` e `summary.csv` (gitignorados).
- CI (`.github/workflows/ci.yml`): `run_eval.py --actor replay`; exit 1 se `gold_pass_rate` < 0,90 (`GOLD_PASS_TARGET` em `scripts/run_eval.py`).
- Sem DeepSeek, sem torch no job CI (`requirements-ci.txt`).
- RAG no relatório: bloco `flatten_only` com `rag_flatten_gold` (20/20 das queries de flatten). `hit_at_3` só se existir `output/evaluation/rag_report.json` após ingest + `eval_rag.py`.

O pack banca da demo ao vivo **não muda** por causa do eval: o runner só mede.

## 5. Ameaças à validade

| Ameaça | Porquê importa |
|--------|----------------|
| **Simulação ≠ SCADA** | Sensores e passos vêm de YAML/IT + `SimulationEngine`, não de OPC-UA nem de PLC. Generalizar “funciona na usina” é inválido. |
| **Replay ≠ LLM** | H1 mede que as *tools* e a planta batem o ouro, não que o DeepSeek escolheria essa sequência. Variabilidade de modelo fica fora. |
| **Corpus JSON** | Retrieval é flatten de `IT_CAxx.json`. PDFs oficiais do processo **não** estão no git; hit@k Chroma é opcional e muitas vezes ausente. |
| **n = 8, não 15** | Cobertura estreita (banca + FP CA01 + idle + CA03). Não é amostragem da operação de 10 CAs em todos os desvios. |
| **E9 ausente** | Não há guardrails de política (recusa, teto de tools, PII). Falhas de segurança/comportamento não foram medidas. |
| **Baseline fraco por desenho** | *Rules* é if/else sem memória. H2 mostra o valor de TurnMemory/FP no **mesmo** harness; não prova superioridade de um LLM. |
| **FPR no relatório rules** | O campo `false_positive_rate` do actor rules mistura checks falhos (FP ausente, spam). Interpretar como “taxa de alarme falso industrial” seria abuso. |

## 6. O que não se afirma

- Que o agente ReAct *live* passou 8/8.
- Que há custo de tokens ou latência p95 medidos.
- Que o RAG semântico (Chroma) foi avaliado neste run se `rag_report.json` não existir.
- Equivalência com um sistema de controle real.
