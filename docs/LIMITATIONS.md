# Limitações e trabalho futuro

Documento para colar na monografia. O MVP demonstra um agente ReAct sobre **planta simulada**; não substitui SCADA nem um ensaio clínico de LLM em produção.

## 1. Limitações atuais

| Tópico | Situação neste repo |
|--------|---------------------|
| **Simulação vs SCADA** | Verdade operacional = `SimulationEngine` + ITs JSON. Não há OPC-UA, PLC, historiador nem rede de planta. |
| **DeepSeek** | O loop *live* depende de API externa (`DEEPSEEK_API_KEY`). Sem chave, a demo ReAct não corre; o eval E6 continua (replay/rules). |
| **Variabilidade do LLM** | Mesmo prompt + tools não é determinístico. Os 8/8 publicados são de **replay de fixtures**, não de N runs live. |
| **G3 = replay** | Critério de aceite científico neste corte: `run_eval.py --actor replay` ≥ 90% (medido 8/8). Isso **não** é “ReAct live 8/8”. |
| **E9 ausente** | Guardrails (política, teto de tools, recusa, PII) não implementados. |
| **8 gold, não 15** | Cobertura alinhada ao pack banca + FP CA01 + idle + CA03. O SPEC lista mais cenários. |
| **PDFs** | Corpus versionado = JSON por passo. Manuais em PDF oficiais não estão no git; ingest é opcional. |
| **10 CAs simulados** | CA01–CA10 existem como IT + baseline; no pack banca só o CA02 entra em warning no tick 1. Os outros desvios são `/sim set` ou perfis YAML, não dez anomalias simultâneas. |
| **Dashboard polling** | `fetch` a cada 1 s; sem WebSocket. Kiosk é CSS. A API não autentica. |
| **token_cost / latência** | Campos `null` no relatório E6. Não há série temporal de custo. |
| **RAG semântico** | Flatten 20/20 está no eval. hit@k Chroma só com `rag_report.json` pós-ingest. |
| **Uma planta, um processo Python** | Sem multi-tenant, sem persistência de turno em base de dados (`/sim reset-turn` zera memória, não a usina). |

## 2. Trabalho futuro (não prometido neste MVP)

- Integração **OPC-UA** (ou equivalente) com a planta real, mantendo o `SimulationEngine` como stub de testes.
- **Modelo local** (ou proxy) para defesa sem depender da API DeepSeek.
- **Eval live** (`--live-llm` ou harness equivalente): `gold_pass_rate` do ReAct real, `token_cost`, `latency_p95`, vários seeds.
- **E9 guardrails** e políticas de FP (não gravar sem HITL já existe no tool; falta camada transversal).
- **Voz** (E11): TTS/STT fora deste corte.
- Ampliar gold para os 15 do SPEC; corpus PDF com citação estável.
- Dashboard autenticado, push em tempo real, e persistência de turno.

## 3. Honestidade na banca

Dizer o que o sistema faz (alerta CA02, anti-spam, FP com `s`/`n`, flatten de IT, dashboard espelho). Não dizer que o capítulo de resultados prova superioridade do LLM: a tabela replay vs rules prova o valor de **memória de turno e FP assist** no mesmo harness, e que as tools batem o ouro.
