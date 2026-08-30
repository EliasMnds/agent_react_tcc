# Resultados (eval E6 — replay vs rules)

Números obtidos com `python scripts/run_eval.py --actor both` neste repositório (2026-08-29). Relatório bruto: `output/evaluation/report.json` (gitignorado; regenerar com o comando). **Não** há medição de ReAct + DeepSeek live.

## 1. Taxa de passagem gold

`summary.csv` do mesmo run:

| actor | gold_pass_rate | fp_precision | fp_recall | rag |
|-------|----------------|--------------|-----------|-----|
| replay | **1,0** (8/8) | 1,0 | 1,0 | flatten_only, 20/20, hit_at_3 = null |
| rules | **0,5** (4/8) | — | — | — |

Alvo declarado: replay ≥ 90%. Resultado: **100%**. Rules: **50%**. Isso sustenta H1 e H2 da [metodologia](METHODOLOGY.md); **não** sustenta “o LLM live passou 8/8”.

## 2. Custo e latência

| Campo | Valor no relatório |
|-------|-------------------|
| `token_cost` | `null` — **não coletado** (E6) |
| `latency_p95` | `null` — **não coletado** (E6) |
| `cycles_to_resolution` | `null` — **não coletado** (E6) |

A nota do runner é explícita: `"live-llm fora do corte E6 MVP"`.

## 3. Por cenário (replay)

`summary.csv` é agregado por actor. A tabela abaixo copia o bloco `scenarios` do `report.json`.

| id | passed | detection_rate | false_positive_rate | Checks |
|----|--------|----------------|---------------------|--------|
| CA01_fp_auto | sim | — | 0,0 | step_id, fp_filled, tool fill_fp_field |
| CA01_manual_a2 | sim | — | 0,0 | rag_flatten `IT_CA01.json · A.2` |
| CA01_section_d | sim | — | 0,0 | step_id, fp_rows=3, três fp_filled |
| CA01_step_advanced | sim | 1,0 | 0,0 | step_id, notify |
| CA02_bearing_warning | sim | 1,0 | 0,0 | planta, SEN-BRT-02 warning, notify, sensors |
| CA02_no_duplicate | sim | 1,0 | 0,0 | notify + notify_suppressed |
| CA03_oil_overheat | sim | 1,0 | 0,0 | planta, SEN-CON-02 warning, notify |
| CA07_idle | sim | — | 0,0 | needs_attention=false, idle A.1 |

FP (replay, `fp_field_accuracy`): precisão 1,0 e recall 1,0 nos campos DDS (seção B) e três tickets SB-10 (seção D).

## 4. Por cenário (rules)

O baseline passou **4 de 8**. Falhou onde H2 prevê (FP e anti-spam) e também na transição de passo (não notifica A.1→A.2).

| id | passed | pass_rate dos checks | Porquê (resumo do relatório) |
|----|--------|----------------------|------------------------------|
| CA01_fp_auto | não | 0,33 | FP DDS ausente; `fill_fp_field` ausente |
| CA01_manual_a2 | sim | 1,0 | Flatten não depende do actor LLM |
| CA01_section_d | não | 0,20 | 0 linhas na seção D |
| CA01_step_advanced | não | 0,50 | sem notify de transição |
| CA02_bearing_warning | sim | 1,0 | warning visível; rules notifica |
| CA02_no_duplicate | não | 0,50 | 2× notified; **sem** suppressed (`TurnMemory` ausente) |
| CA03_oil_overheat | sim | 1,0 | mesmo padrão do alerta CA02 |
| CA07_idle | sim | 1,0 | idle não dispara notify no rules |

Os `false_positive_rate` do actor rules no JSON (0,5–1,0 em vários ids) **não** devem ser lidos como FPR industrial: misturam checks falhos (FP, spam). Ver ameaças na metodologia.

## 5. RAG

| Medida | Valor neste run |
|--------|-----------------|
| Flatten gold (20 queries de passo) | **20/20** (`source: flatten_only`) |
| hit@3 Chroma | **não medido** (`hit_at_3`: `null`; sem `rag_report.json`) |

Não se afirma retrieval semântico até existir `python scripts/eval_rag.py` após ingest.

## 6. Qualitativo — dois traces HTML (sem sessão live)

Gerados a partir das fixtures de replay (mesmo `eval_trace_to_audit` / `render_trace_html` do E8). Não são dumps de uma chamada DeepSeek.

| Cenário | HTML | JSONL |
|---------|------|-------|
| CA02 warning (71 °C, pack banca) | [trace_CA02_warning.html](examples/trace_CA02_warning.html) | [agent_ca02_warning.jsonl](examples/agent_ca02_warning.jsonl) |
| CA01 FP auto (checkbox DDS) | [trace_CA01_fp.html](examples/trace_CA01_fp.html) | [agent_ca01_fp_auto.jsonl](examples/agent_ca01_fp_auto.jsonl) |

O HTML do CA01 mostra `get_fp_status` → `fill_fp_field` como na fixture gold; a sessão HITL *live* (`ask_user` + `s`/`n`) é o roteiro de demo, não este ficheiro.

## 7. Como reproduzir

```bash
python scripts/run_eval.py --actor both
```

Impressão esperada no stdout (este corte): `replay=100%  rules=50%  n=8`.
