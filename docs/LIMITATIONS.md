# Limitações e trabalho futuro

Documento para colar na monografia. O MVP demonstra um agente ReAct sobre **planta simulada**; não substitui SCADA nem um ensaio clínico de LLM em produção.

## 1. Limitações atuais

| Tópico | Situação neste repo |
|--------|---------------------|
| **Simulação vs SCADA** | Verdade operacional = `SimulationEngine` + ITs JSON. Não há OPC-UA, PLC, historiador nem rede de planta. |
| **DeepSeek** | O loop *live* depende de API externa (`DEEPSEEK_API_KEY`). Sem chave, a demo ReAct não corre; o eval E6 continua (replay/rules). |
| **Variabilidade do LLM** | Mesmo prompt + tools não é determinístico. Os 8/8 do replay são de **fixtures**. A avaliação live (5 execuções por cenário, 2026-11-08) deu pass@1 de 72,5 % e pass^5 em 5 de 8 cenários (ver `RESULTS.md`, Seção 8). |
| **G3 = replay** | Critério de aceite neste corte: `run_eval.py --actor replay` ≥ 90% (medido 8/8). Isso **não** é “ReAct live 8/8”; o live ficou em 72,5 %. |
| **Modelo servido sob alias** | `deepseek-reasoner` foi servido como `deepseek-flash`. Os resultados valem para esse modelo, nessa data. |
| **Operador simulado** | O avaliador usa operador cooperativo; `acknowledge_warning` só registra. Respostas ambíguas levaram a `bypass` em 4 de 19 decisões. |
| **HITL só pelo booleano** | `fill_fp_field` verifica `operator_confirmed`, informado pelo modelo; não cruza com o `ask_user`. A auditoria do avaliador detectou 1 caso (pergunta em lote). |
| **Limite de 16 passos** | O preenchimento campo a campo de três linhas da seção D não cabe no orçamento (0/5 aprovadas). |
| **E9 ausente** | Guardrails (política, teto de tools, recusa, PII) não implementados. |
| **8 gold, não 15** | Cobertura alinhada ao pack banca + FP CA01 + idle + CA03. O SPEC lista mais cenários. |
| **PDFs** | Corpus versionado = JSON por passo. Manuais em PDF oficiais não estão no git; ingest é opcional. |
| **10 CAs simulados** | CA01–CA10 existem como IT + baseline; no pack banca só o CA02 entra em warning no tick 1. Os outros desvios são `/sim set` ou perfis YAML, não dez anomalias simultâneas. |
| **Dashboard polling** | `fetch` a cada 1 s; sem WebSocket. Kiosk é CSS. A API não autentica. |
| **token_cost / latência** | Campos `null` no relatório E6 (replay/rules). O relatório live traz tokens, latência e custo estimado, mas só de uma sessão; não há série temporal. |
| **RAG semântico** | Flatten 20/20 está no eval. hit@k Chroma só com `rag_report.json` pós-ingest. |
| **Uma planta, um processo Python** | Sem multi-tenant, sem persistência de turno em base de dados (`/sim reset-turn` zera memória, não a usina). |

## 2. Trabalho futuro (não prometido neste MVP)

- Integração **OPC-UA** (ou equivalente) com a planta real, mantendo o `SimulationEngine` como stub de testes.
- **Modelo local** (ou proxy) para defesa sem depender da API DeepSeek.
- ~~Eval live~~ (feito: `--actor live`). Falta: mais execuções, mais modelos e operadores reais.
- Corrigir os três modos de falha do live (limite de passos, omissão proativa da FP, critério de `CA02_no_duplicate`) e tornar a pergunta sobre avisos uma escolha fechada.
- **E9 guardrails** e políticas de FP (não gravar sem HITL já existe no tool; falta camada transversal).
- **Voz** (E11): TTS/STT fora deste corte.
- Ampliar gold para os 15 do SPEC; corpus PDF com citação estável.
- Dashboard autenticado, push em tempo real, e persistência de turno.

## 3. Honestidade na banca

Dizer o que o sistema faz (alerta CA02, anti-spam, FP com `s`/`n`, flatten de IT, dashboard espelho). Não dizer que o capítulo de resultados prova superioridade do LLM: a tabela replay vs rules prova o valor de **memória de turno e FP assist** no mesmo harness, e que as tools batem o ouro.
