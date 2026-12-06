# Resultados (eval E6 — replay vs rules, e avaliação live)

Seções 1 a 7: números do `python scripts/run_eval.py --actor both` (replay e rules; regerado em 2026-11-08 com o mesmo resultado de 2026-08-29). Relatório bruto: `output/evaluation/report.json` (gitignorado; cópia em `examples/live/replay_rules_report.json`). A medição do ReAct + DeepSeek em execução real está na **Seção 8**; a análise completa está em `texto_tcc/04_resultados.md`. Onde as Seções 2 e 6 dizem "não coletado" ou "sem sessão live", valem para o executor E6, e a Seção 8 as supera.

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

## 8. Avaliação live (DeepSeek, 8 cenários x 5 execuções, 2026-11-08)

```bash
python scripts/run_eval.py --actor live --runs 5 --max-cost-usd 3
python scripts/analyze_live.py          # taxonomia de falhas
python scripts/plot_live.py             # figuras do Capítulo 4
```

Modelo configurado `deepseek-reasoner`, servido pela API como `deepseek-flash`; temperatura 0,1; máximo de 16 passos por ciclo. Relatórios em `examples/live/` (`live_report.json`, `live_summary.csv`; v1 preservada em `*_v1.*`).

| Medida | Valor |
|--------|-------|
| pass@1 | **72,5 %** (29/40); IC 95 % de Wilson 57,2 a 83,9 % |
| pass@1 sem os 2 cenários que não examinam o agente | 63,3 % (19/30) |
| pass^5 | verdadeiro em 5 de 8 cenários |
| Falhas | CA01_section_d 0/5, CA01_fp_auto 2/5, CA02_no_duplicate 2/5 |
| Chamadas ao modelo | 436 (média de 10,9 por execução); 0 erros de API e 0 erros de ferramenta |
| Tokens por execução (média) | 173.346 de entrada (95,4 % em cache), 3.060 de saída, 1.229 de raciocínio |
| Latência do ciclo | média 41,7 s, desvio 26,6 s, p95 67,9 s, máximo 178,5 s (45 ciclos); 6 ciclos acima de 60 s |
| Latência por chamada | média 2,7 s, p95 5,5 s |
| Custo estimado (40 execuções) | US$ 0,28 (tarifa de pico) ou US$ 0,14 (fora do pico); por ciclo US$ 0,0063 ou 0,0031 |
| Alertas falsos | 1 (alerta correto sobre o CA02, fora do escopo do cenário) |
| Violações de confirmação humana | 1 (pergunta em lote sobre 4 campos) |
| `acknowledge_warning` | 19 chamadas: 15 `resolve`, 4 `bypass`, com resposta ambígua do operador simulado |

Traces reais: [trace_live_CA02_warning.html](examples/live/trace_live_CA02_warning.html) e [trace_live_CA01_fp.html](examples/live/trace_live_CA01_fp.html).

A primeira execução completa (v1) deu 60 % (24/40) e expôs três defeitos do avaliador, corrigidos sem alterar o *prompt* nem as ferramentas (ver `METHODOLOGY.md`, Seção 7).
