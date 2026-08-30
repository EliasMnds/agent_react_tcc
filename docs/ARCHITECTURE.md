# Arquitetura do Agent ReAct (planta de ouro simulada)

Documento para colar na monografia. Descreve o que o repositório **implementa** (épicos E1–E8, E10), não o backlog do SPEC. Os diagramas são Mermaid no Markdown: renderizam no VS Code, [mermaid.live](https://mermaid.live) e Pandoc. Não há PNG versionado.

## 1. Visão em camadas

Há **uma** planta (`SimulationEngine` singleton) e **um** broker de entrada (`UserInputBroker`). O dashboard HTTP só lê a planta, a FP e o log; não tem opinião sobre o estado operacional.

| Camada | Onde | Papel |
|--------|------|--------|
| UI | `core/ui/` (Rich) + `dashboard/` (FastAPI + HTML) | Operador silencioso, programador com log ReAct, cards no browser |
| Agente ReAct | `core/agent.py`, `core/reasoning.py` | Ciclo Thought → Action → Observation via tool-calling DeepSeek |
| Tools | `tools/tool1_*` … `tools/tool6_*` | Nove funções OpenAI; a planta só muda via tools ou `/sim` |
| Mundo | `simulation/engine.py` (`SimulationEngine`) | IT + sensores; verdade da planta |
| FP | `tools/tool6_full_FP/fp_store.py` (`FpStore`) | Campos da Folha de Processo; HITL antes de gravar |
| RAG | `rag/it_flatten.py` + Chroma (após ingest) | Um chunk por passo de `IT_CAxx.json`; `consult_manual` |

O timer em `main.py` coloca `"tick"` na fila a cada 60 s (e imediatamente no arranque). O stdin e o dashboard alimentam o mesmo `UserInputBroker`: chat vai para o ciclo ReAct; `/sim` altera a simulação **sem** passar pelo LLM; `s`/`n` respondem `ask_user`.

```mermaid
flowchart TB
  subgraph ui [UI]
    rich[Rich operador / programador]
    dash[Dashboard FastAPI :8765]
  end
  subgraph agent [Agente]
    loop[core/agent.py]
    llm[reasoning.py DeepSeek]
    mem[TurnMemory]
    log[AgentLog JSONL]
  end
  subgraph tools [Tools]
    t1[monitor_process]
    t2[sensors]
    t3[consult_manual]
    t4[notify_user / ask_user]
    t6[get_fp_status / fill_fp_field / export_fp]
  end
  subgraph world [Mundo]
    sim[SimulationEngine]
    fp[FpStore]
    rag[flatten + Chroma]
  end
  broker[UserInputBroker]
  rich --> broker
  dash -->|"GET só lê"| sim
  dash -->|"GET só lê"| fp
  dash -->|"GET só lê"| log
  dash -->|"POST s/n e /sim"| broker
  broker --> loop
  loop --> llm
  llm --> tools
  t1 --> sim
  t2 --> sim
  t3 --> rag
  t4 --> rich
  t4 --> broker
  t6 --> fp
  t6 --> sim
  loop --> mem
  loop --> log
```

## 2. Ciclo ReAct

Cada evento da fila (timer `"tick"` ou texto do operador) dispara um ciclo completo. O LLM devolve `tool_calls` ou texto final. Não há PNG do ciclo: o contrato é o JSONL de `AgentLog` (`kind`: `trigger`, `tool_call`, `tool_result`, `notify`, `ask_user`, `final_answer`).

```mermaid
flowchart LR
  tick[Timer tick ou chat] --> trigger[Trigger]
  trigger --> think[DeepSeek reasoning.step]
  think -->|tool_calls| act[Action: registry.dispatch]
  act --> obs[Observation JSON]
  obs --> think
  think -->|texto sem tools| answer[Resposta final]
```

Passo operacional típico no prompt (`core/prompts/system_prompt.py`): `monitor_process` → `sensors` só em `needs_attention` → `notify_user` / `get_fp_status` → HITL da FP. O primeiro ciclo do pack **banca** prioriza o warning do mancal CA02.

## 3. Tick da Instrução de Trabalho (IT)

A verdade do roteiro não está no LLM. `monitor_process` chama `SimulationEngine.tick_all()`: drena `/sim` pendente, avança tempo de cenário, sincroniza sensores e avalia triggers. Quando `elapsed_in_step_minutes` atinge `duration.typical` do passo, o motor promove o passo (`step_advanced`).

```mermaid
flowchart TD
  mp[monitor_process] --> tick[SimulationEngine.tick_all]
  tick --> cmds[process_pending_commands]
  tick --> scen[ScenarioEngine.tick_all]
  tick --> sync[_sync_all_sensors]
  tick --> trig[TriggerEngine.evaluate]
  scen -->|typical atingido| adv[current_step_id avança]
  adv --> out[get_monitor_output]
  sync --> out
```

## 4. RAG: JSON por passo

O corpus versionado são os 10 `IT_CAxx.json` em `data/processo_ouro/`. `rag/it_flatten.py` gera **um chunk de texto por passo** (`IT_CAxx.json · A.2`). PDFs, se existirem na pasta, são enrichment — a demo de banca **não** exige ingest. `consult_manual` devolve `citation` no observation; o agente deve repetir a citação na fala.

```mermaid
flowchart LR
  json[IT_CAxx.json] --> flatten[flatten_step]
  flatten --> chunks[1 chunk / step_id]
  chunks --> chroma[Chroma opcional]
  q[consult_manual process_id + query] --> chroma
  chroma --> hit[QueryResult + citation]
```

Sem índice Chroma, o gold `CA01_manual_a2` ainda valida o flatten determinístico (E5/E6). Hit@k só existe depois de `python scripts/eval_rag.py` (ficheiro `rag_report.json`, gitignorado).

## 5. FP com humano no loop (HITL)

Campos `actionable_fields` (não a lista inteira da seção A) podem ser propostos. O contrato do prompt: `ask_user` com `proposed_value` → operador `s` / `n` / texto → `fill_fp_field(..., operator_confirmed=true)`. Sem confirmação, a tool não grava. Terminal e dashboard usam o mesmo broker.

```mermaid
sequenceDiagram
  participant A as Agente
  participant G as get_fp_status
  participant Q as ask_user
  participant O as Operador
  participant F as fill_fp_field
  participant S as FpStore
  A->>G: process_id CA01
  G-->>A: actionable_fields + proposed_value
  A->>Q: confirma DDS? s/n
  Q->>O: painel HITL (Rich ou /api/ask)
  O-->>Q: s
  A->>F: operator_confirmed=true
  F->>S: grava seção B checkbox
```

## 6. Sequência: pack banca, tick 1 (CA02 a 71 °C)

Planta `--plant banca`: dez processos; no primeiro `tick_all` o perfil do britador coloca `SEN-BRT-02` em **71 °C / warning**. O agente deve notificar **uma** vez. O dashboard, se ligado, apenas espelha `get_monitor_output()` (polling 1 s).

```mermaid
sequenceDiagram
  participant T as Timer
  participant Ag as Agente
  participant MP as monitor_process
  participant SE as SimulationEngine
  participant Sen as sensors
  participant N as notify_user
  participant D as Dashboard
  T->>Ag: tick
  Ag->>MP: args vazios
  MP->>SE: tick_all
  SE-->>MP: CA02 needs_attention, SEN-BRT-02 warning
  Ag->>Sen: process_id CA02
  Sen-->>Ag: 71 °C warning
  Ag->>N: level warning
  D->>SE: GET /api/plant
  SE-->>D: card CA02 em atenção
```

No segundo tick, `TurnMemory` suprime o mesmo `{CA02}:{SEN-BRT-02}:{warning}` (`action: suppressed`). Esse comportamento é o ouro `CA02_no_duplicate`; o baseline if/else não o implementa.

## 7. Fronteira do dashboard

- **Lê:** `GET /api/plant`, sensores, FP, log, pergunta pendente.
- **Escreve só entrada humana / demo:** `POST /api/answer`, `/api/chat`, `/api/sim` (mesmo contrato de `execute_command`).
- **Não** é um segundo motor de planta. `/?kiosk=1` (ou `/presentation`) mostra só cards `needs_attention`, fonte grande; esconde chat, sim e log.

OpenAPI em `http://127.0.0.1:8765/docs`. Métricas Prometheus-like em `/metrics`.
