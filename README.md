# Agent ReAct — Monitoramento de Processos Industriais

[![CI](https://github.com/EliasMnds/agent_react/actions/workflows/ci.yml/badge.svg)](https://github.com/EliasMnds/agent_react/actions/workflows/ci.yml)

Agente autônomo ReAct (Reasoning + Acting) que monitora processos industriais via DeepSeek, com ferramentas organizadas em pastas próprias e loop de raciocínio nativo por tool-calling. O RAG (manual técnico) está integrado na Tool 3 (`consult_manual`).

## Pré-requisitos

- Python 3.10+
- Chave da API DeepSeek (`DEEPSEEK_API_KEY`) — usada pelo agente e pelo RAG

## Instalação

```bash
cd agent_react
pip install -r requirements.txt
cp .env.example .env
# Edite .env com DEEPSEEK_API_KEY e variáveis RAG
```

## Indexar documentos (antes do primeiro uso do RAG)

O corpus versionado são os 10 `IT_CAxx.json` em `data/processo_ouro/` (veja `data/README.md`). PDFs, quando existirem na pasta, são enrichment.

```bash
python scripts/corpus_manifest.py --check
python scripts/ingest.py --docs data/processo_ouro --reset
```

## Como rodar

```bash
cd agent_react
python main.py                      # modo operador (padrão)
python main.py --mode operador      # interface minimalista para o operador
python main.py --mode programador   # log ReAct completo e estilizado
python main.py --mode operador --plant banca   # 10 processos, desvio CA02 visível
python main.py --mode operador --plant banca --dashboard  # + http://127.0.0.1:8765
```

Também é possível definir o modo via variável de ambiente:

```bash
UI_MODE=programador python main.py
```

O agente inicia imediatamente um ciclo de análise e repete automaticamente a cada 60 segundos. Para forçar um ciclo ou enviar uma pergunta, basta digitar no terminal a qualquer momento.

## Modos de interface

### Modo operador (padrão)

Interface minimalista para o operador da máquina. Durante ciclos normais a tela permanece **silenciosa** — nada de logs técnicos. Só aparecem:

- **Notificações** do agente (`info`, `aviso`, `crítico`) em painéis destacados
- **Perguntas** do agente quando precisa de decisão humana

Exemplo quando há alerta:

```
╭─ Atenção ─────────────────────────────────────────╮
│ CA02 – temperatura de mancal em 71°C (faixa 65°C) │
╰───────────────────────────────────────────────────╯
```

### Modo programador

Log ReAct completo com cores, JSON formatado e raciocínio do LLM visível. Ideal para acompanhar o comportamento do agente durante desenvolvimento e testes.

Exemplo de trecho de ciclo:

```
── Ciclo · 21:05:42 ──────────────────────────────
 Trigger   Novo ciclo de monitoramento autônomo...
 Action    monitor_process({})
 Observation
   {"processes": [{"process_id": "CA01", ...}]}
 Reasoning
   Verifico primeiro todos os processos ativos...
 Action    notify_user({"message": "...", "level": "warning"})
```

## O que acontece ao iniciar (modo programador)

```
[AGENT] Monitoramento iniciado. Aguardando primeiro ciclo...
[Trigger] Novo ciclo de monitoramento autônomo iniciado.
[Action]  monitor_process({})
[Observation] {"processes": [{"process_id": "CA01", "status": "active", ...}]}
[Action]  sensors({"process_id": "CA01"})
[Observation] {"readings": [{"sensor_id": "SEN-PAM-01", "value": 82.0, "status": "normal"}, ...]}
[Thought] Todos os sensores estão dentro da faixa. Aguardando próximo ciclo.

[Resposta] Monitoramento concluído. CA01 e CA02 estão ativos, todos os sensores normais.
```

Se o CA02 estiver com temperatura alta (mock editável em `tools/tool2_sensors/mock_data.json`):

```
[Action]  notify_user({"message": "CA02 – temperatura de mancal em 71°C (faixa: 0-65°C).", "level": "warning"})

[AVISO   ] CA02 – temperatura de mancal em 71°C (faixa: 0-65°C).
```

## Interação com o usuário

Digite qualquer mensagem no terminal durante o monitoramento:

```
Você > Qual o estado do CA01?
[Trigger] O operador enviou uma mensagem: Qual o estado do CA01?
[Action]  monitor_process({"process_id": "CA01"})
...
```

## Estrutura do projeto

```
agent_react/
  main.py                         # bootstrap: threads + fila de eventos
  config.py                       # modelo DeepSeek, intervalo, verbose
  requirements.txt
  requirements-ci.txt             # CI sem torch/Chroma (E10)
  pytest.ini
  .github/workflows/ci.yml
  .env.example                    # DeepSeek + Chroma
    core/
    agent.py                      # loop ReAct principal
    agent_log.py                  # ring buffer + JSONL de auditoria
    audit.py                      # analyze_jsonl / export HTML
    metrics.py                    # contadores GET /metrics
    reasoning.py                  # chamada ao DeepSeek e interpretação de tool_calls
    state.py                      # histórico de mensagens
    ui/                           # interface operador vs programador (Rich)
      base.py                     # protocolo AgentUI
      operador.py                 # UI minimalista
      programador.py              # log ReAct estilizado
    prompts/
      system_prompt.py            # prompt de sistema do agente
  dashboard/                      # FastAPI + HTML polling (E7)
    api.py                        # GET planta/sensores/FP/log + POST HITL/sim
    static/index.html             # cards + kiosk ?kiosk=1
  tools/
    base.py                       # BaseTool (contrato comum)
    registry.py                   # ToolRegistry (despacho de chamadas)
    tool1_monitor_process/        # consulta estado dos processos
    tool2_sensors/                # leitura de sensores
    tool3_manual_rag/             # consulta ao manual via RAG (Chroma + DeepSeek)
    tool4_user_io/                # notificações e perguntas ao operador
    tool5_get_current_time/       # horário atual (relógio compartilhado com cenários)
    tool6_full_FP/                # preenchimento e exportação da Folha de Processo
  simulation/                   # SimulationEngine unificado (IT + sensores)
    engine.py                   # orquestrador singleton
    bootstrap/                  # plant_config + sensor_defaults
    README.md                   # documentação da simulação
  output/
    fp/                           # FP exportadas (JSON + PDF)
    logs/                         # JSONL diário do agente (E8, gitignorado)
  docs/                           # monografia (E12): arquitetura, método, resultados, demo, limites
    README.md                     # índice das cinco peças
    examples/                     # traces HTML CA02 warning + CA01 FP (replay)
  rag/                            # pipeline RAG (ingest, query, embeddings)
  scripts/
    ingest.py                     # indexação offline (IT JSON por passo)
    ask.py                        # teste manual do RAG
    corpus_manifest.py            # SHA256 dos ITs (E5-T1)
    eval_rag.py                   # hit@3 / MRR sem LLM (E5-T3)
    run_eval.py                   # gold replay/rules (E6)
    analyze_logs.py               # estatísticas do JSONL (E8)
    export_trace.py               # ciclo ReAct → HTML (E8)
    sim_ctl.py                    # controle manual da simulação (E1-T4)
    run_scenario.py               # snapshot eval/demo sem LLM (E2-T2)
    validate_its.py               # integridade IT_CA01–CA10 (E2-T3)
  evaluation/
    rag/queries.jsonl             # 20 queries de retrieval
    scenarios/gold/               # 8 YAML gold (E6)
    fixtures/traces/              # replay de tools (sem LLM)
    ground_truth/fp/              # FP esperada CA01 (E4-T4)
  tests/                          # pytest (markers unit/integration/evaluation)
    fixtures/tool_schemas/        # snapshots OpenAI das 9 tools (E10)
  data/
    processo_ouro/                # corpus RAG: IT_CAxx.json (+ PDF se houver)
    CORPUS_MANIFEST.json          # hashes SHA256 dos ITs
    README.md                     # como reindexar
  chroma_db/                      # índice vetorial (gerado pelo ingest)
  CENARIOS_0_10/                  # roteiros IT dos processos CA01–CA10
```

## Configuração

Variáveis em `.env` (veja `.env.example`):

| Variável | Descrição |
|---|---|
| `DEEPSEEK_API_KEY` | Chave da API DeepSeek (agente + RAG) |
| `RAG_DEEPSEEK_MODEL` | Modelo DeepSeek para geração RAG (`deepseek-chat`) |
| `CHROMA_PATH` | Caminho do índice vetorial |
| `DOCS_DIR` | Diretório de documentos para ingestão |
| `UI_MODE` | Modo de interface: `operador` (padrão) ou `programador` |

Edite `config.py` ou use `--mode` para ajustar intervalo e interface:

| Variável / Flag | Padrão | Descrição |
|---|---|---|
| `--mode operador` | sim | Interface minimalista — só notificações e perguntas |
| `--mode programador` | | Log ReAct completo com Rich |
| `--dashboard` | | HTTP em `http://127.0.0.1:8765` (thread ao lado do terminal) |
| `--dashboard-port` | `8765` | Porta do dashboard |
| `LOG_JSONL` | `true` | Grava `output/logs/agent_YYYY-MM-DD.jsonl` |
| `DEEPSEEK_MODEL` | `deepseek-reasoner` | Modelo DeepSeek a usar |
| `TIMER_INTERVAL_SECONDS` | `60` | Intervalo entre ciclos autônomos |
| `SCENARIO_TIME_SCALE` | `12` | Minutos de cenário IT por minuto real |

## Simulando cenários

A simulação é unificada pelo **`SimulationEngine`** ([`simulation/`](simulation/README.md)):

- **Processos e perfis**: [`simulation/bootstrap/plant_config.json`](simulation/bootstrap/plant_config.json) — campo `profile` aponta para YAML em `simulation/profiles/`
- **Valores normais (PDS-surrogate)**: [`simulation/bootstrap/sensor_defaults.json`](simulation/bootstrap/sensor_defaults.json)
- **Desvios demo** (ex.: CA02 overheat): perfil [`simulation/profiles/CA02/bearing_overheat.yaml`](simulation/profiles/CA02/bearing_overheat.yaml)
- **Roteiro e passos**: [`CENARIOS_0_10/IT_CAxx.json`](CENARIOS_0_10/) via `ScenarioEngine`

As tools `monitor_process` e `sensors` leem exclusivamente do `SimulationEngine`. Sensores expostos = **passo IT corrente + sensores ambientes do processo** (painel SCADA contínuo).

> **Nota:** PDFs PDS (`DOC_CAxx_RT_FP_PDS`) não estão no repositório. Faixas numéricas são inferidas dos thresholds textuais do IT ou dos defaults bootstrap. Ver [`simulation/README.md`](simulation/README.md).

Os arquivos `tools/*/mock_data.json` estão **deprecados** (referência histórica apenas).

## Simulação de cenário (IT como runtime)

Os arquivos [`CENARIOS_0_10/IT_CAxx.json`](CENARIOS_0_10/) servem como **ground truth** (roteiro, sensores, FP) e como **runtime** do cenário via `SimulationEngine` → `ScenarioEngine`:

- Cada chamada a `monitor_process` executa `tick_all()` e avança passos quando o tempo simulado atinge `duration.typical` do passo corrente.
- `SCENARIO_TIME_SCALE` em `config.py` (padrão **12**) acelera o tempo: **1 minuto real = 12 minutos de cenário**. Ex.: passo A.1 com `typical: 12` avança para A.2 em ~1 min real.
- A escala é variável: o relógio corre em **tempo normal (×1)** em duas situações e volta a ×12 logo depois. (1) Enquanto há pergunta HITL (`ask_user`) pendente, até ser respondida. (2) Quando o passo corrente (ou o último passo do processo) já cumpriu o tempo típico sem problema e só espera o próximo ciclo do agente (até ~60 s reais): assim fica claro que a próxima etapa começa em até 1 minuto. Warning retendo o passo não reduz a velocidade. O dashboard mostra o motivo no cabeçalho (`/api/plant` → `time_scale`, `time_pace`: `normal` | `ask` | `step_done`).
- `GET /api/processes/{id}/roadmap` devolve o roteiro completo do IT (etapas A–F, subetapas, tempos e estado concluída/atual/pendente); no dashboard, abra o modal por "Ver roteiro" no card, pela linha do passo ativo ou pelo painel Detalhe.
- `step_advanced=true` e `previous_step_id` indicam que o processo mudou de passo desde a última consulta — o agente deve notificar o operador.
- Processos `idle` (ex.: CA07 no mock) não avançam; `finished` indica fim do roteiro.

Para observar avanço rápido em demo, use `--mode programador` e acompanhe `current_step_id` nos logs de `monitor_process`.

### Controle manual (E1-T4)

Durante a execução do agente, dispare desvios e eventos sem reiniciar:

| Modo | Sintaxe | Exemplo |
|------|---------|---------|
| programador | `sim <comando>` | `sim set CA02 SEN-BRT-02 71 warning` |
| operador | `/sim <comando>` | `/sim advance CA01 --minutes 12` |

Script reproduzível (processo isolado — útil em CI e gravação preparada):

```bash
python scripts/sim_ctl.py status CA02
python scripts/sim_ctl.py event CA01 vehicle_arrived 3
```

Ver [`simulation/README.md`](simulation/README.md) — seção **Controle de simulação**.

### Demo banca (E2)

```bash
python main.py --mode operador --plant banca
```

No terminal (prefixo `/sim` no modo operador):

```text
/sim status
/sim advance CA01 --minutes 13
/sim event CA01 vehicle_arrived 1
/sim event CA01 vehicle_arrived 2
/sim event CA01 vehicle_arrived 3
/sim reset-turn
```

A planta padrão (`plant_config.json`) lista CA01–CA10 (CA07 idle). O pack `banca` estrela o overheat do CA02 no primeiro ciclo; o segundo tick não reabre o mesmo alerta. `get_fp_status` só oferece `actionable_fields` (não pergunta Data/Turno de todos os CAs). Três `vehicle_arrived` no CA01 abrem três linhas na seção D da FP.

## Dashboard (E7)

A mesma planta do terminal, numa página HTML com polling de 1 s (sem React, sem WebSocket):

```bash
python main.py --mode operador --plant banca --dashboard
```

Abra `http://127.0.0.1:8765` (cards CA01–CA10, CA02 em atenção). Confirmar FP no browser usa o mesmo broker do stdin (`s`/`n`). OpenAPI em `/docs`. Modo projetor: `http://127.0.0.1:8765/?kiosk=1` (só processos em alerta, fonte grande). Métricas: `http://127.0.0.1:8765/metrics`.

## Observabilidade (E8)

Cada ciclo ReAct também vai para `output/logs/agent_YYYY-MM-DD.jsonl` (`LOG_JSONL=true`). Desligue com `LOG_JSONL=false`.

```bash
python scripts/analyze_logs.py output/logs/agent_2026-08-29.jsonl
python scripts/export_trace.py --log docs/examples/agent_ca02_warning.jsonl --cycle 1
```

Exemplo de anexo: [`docs/examples/trace_CA02_warning.html`](docs/examples/trace_CA02_warning.html) (gold CA02, sem DeepSeek).

Scripts:

```bash
python scripts/run_scenario.py --mode demo
python scripts/validate_its.py
```

## Tools 5 e 6 — horário e Folha de Processo (FP)

### Tool 5 — `get_current_time`

Retorna data/hora no mesmo relógio usado por `monitor_process` (`started_at`). O agente usa quando o passo tem `trigger_type=fixed_time` ou para avaliar janelas de turno.

### Tool 6 — FP (`get_fp_status`, `fill_fp_field`, `export_fp`)

Fluxo esperado a cada ciclo, só nos processos em atenção:

1. `get_fp_status` — use **`actionable_fields`** (não o pending inteiro)
2. `auto_validated` já traz `proposed_value` / `proposed_source` (sensor)
3. `ask_user` — painel **FP**: `s` confirma, `n` recusa, outro texto substitui
4. `fill_fp_field` com `operator_confirmed=true` e o valor em `user_response`
5. `notify_user` — confirma o que foi gravado
6. `export_fp` — ao encerrar turno, JSON + PDF em `output/fp/`

Seção D (caminhões): `next_row_id` (1, 2, …) e `section_d_rows`. Condicionais só aparecem com desvio; `on_completion` depois que o passo sai.

## Tool 3 — consult_manual (RAG)

O agente invoca `consult_manual` com `process_id` e `query` quando precisa de contexto do manual. A observation traz `citation` (ex.: `IT_CA01.json · A.2`) e trechos curtos; o modo programador mostra a fonte, o operador ouve a citação na fala do agente. O roteiro em tempo real continua em `monitor_process`.

Teste isolado do RAG (depois do ingest):

```bash
python scripts/ask.py "Descreva o procedimento CA01" --show-sources
python scripts/eval_rag.py
```

## Avaliação (E6)

Suite gold **sem DeepSeek** (8 cenários: banca, anti-spam, idle, passo, FP, RAG flatten, CA03):

```bash
python scripts/run_eval.py --actor replay
python scripts/run_eval.py --actor both
```

Relatório em `output/evaluation/report.json` + `summary.csv`. Replay deve passar ≥ 90% (alvo 8/8). O baseline `rules` notifica todo warning a cada tick e não preenche FP.

## Documentação acadêmica (E12)

Texto para colar na monografia (Mermaid no Markdown, sem PNG/LaTeX). **Não** afirma que o ReAct live passou 8/8 — G3 neste corte é o replay.

| Peça | Ficheiro |
|------|----------|
| Índice | [`docs/README.md`](docs/README.md) |
| Arquitetura | [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) |
| Metodologia | [`docs/METHODOLOGY.md`](docs/METHODOLOGY.md) |
| Resultados | [`docs/RESULTS.md`](docs/RESULTS.md) |
| Roteiro banca | [`docs/DEMO_SCRIPT.md`](docs/DEMO_SCRIPT.md) |
| Limitações | [`docs/LIMITATIONS.md`](docs/LIMITATIONS.md) |
| Tools + operação (professor) | [`specs/2026-08-30-tools-e-operacao.md`](specs/2026-08-30-tools-e-operacao.md) |
| Slides (browser, setas) | [`docs/slides/professor.html`](docs/slides/professor.html) |

Traces HTML: [`docs/examples/trace_CA02_warning.html`](docs/examples/trace_CA02_warning.html), [`docs/examples/trace_CA01_fp.html`](docs/examples/trace_CA01_fp.html). Spec E12: [`specs/2026-08-29-e12-documentacao.md`](specs/2026-08-29-e12-documentacao.md).

## Testes e CI (E10)

Offline, sem DeepSeek e sem torch:

```bash
pytest -m unit
pytest -m "not live_llm"
python scripts/validate_its.py
python scripts/run_eval.py --actor replay
```

`pytest -m live_llm` chama a API e **skip** se `DEEPSEEK_API_KEY` estiver ausente. O GitHub Actions (`.github/workflows/ci.yml`) instala `requirements-ci.txt` e corre pytest + ITs + eval replay. Schemas das 9 tools: `tests/fixtures/tool_schemas/`.

