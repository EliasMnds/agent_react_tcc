# Evolução do Agent ReAct — snapshot 2026-08-26

| Campo | Valor |
|-------|-------|
| Data | 2026-08-26 |
| Status | snapshot |
| Escopo | Arquitetura do agente, tools, simulação unificada (Épico E1 concluído) |
| Predecessor | — (primeiro snapshot da série) |
| Backlog de referência | [`TCC_SPEC.md`](../TCC_SPEC.md) |

Este documento registra **o que o agente já é** nesta data, de onde veio e o que
ainda não é. Specs posteriores devem comparar-se a este ponto, não reescrevê-lo.

---

## 1. O que o agente é

O Agent ReAct é um supervisor simulado de planta de beneficiamento de ouro.
A cada ciclo (timer de 60 s ou mensagem do operador) ele executa um loop
**Thought → Action (tool call) → Observation** via DeepSeek (`deepseek-reasoner`),
com até 10 passos internos por ciclo.

Ele **não controla equipamento real**. Lê um mundo simulado (Instruções de
Trabalho + sensores + eventos) e age sobre o operador (notificar, perguntar,
preencher Folha de Processo com confirmação humana).

Dois modos de interface:

| Modo | Comportamento |
|------|----------------|
| `operador` (padrão) | Tela silenciosa; só notificações, perguntas e confirmações |
| `programador` | Log ReAct completo (trigger, action, observation, reasoning) |

Entrada humana no stdin: mensagem livre para o agente, resposta a `ask_user`,
ou comando de simulação (`sim …` / `/sim …`) que **não entra** no ciclo ReAct.

---

## 2. Linha do tempo até aqui

Três camadas se acumularam. Nenhuma foi descartada; a terceira passou a
orquestrar as duas primeiras.

```
[1] Agente ReAct + tools          [2] Cenário IT (tempo)         [3] Mundo unificado
    loop, registry, UI                ScenarioEngine                 SimulationEngine
    RAG, FP, relógio                  tick por duration.typical      sensores + gatilhos + CLI
         |                                    |                              |
         +------------------------------------+------------------------------+
                         estado em 2026-08-26
```

### Fase A — Agente com tools e mocks estáticos

O núcleo nasceu como:

- `main.py`: timer + stdin + fila de eventos
- `core/agent.py` + `core/reasoning.py`: ciclo ReAct e function calling
- `tools/registry.py`: despacho com validação Pydantic
- Nove tools registradas (monitor, sensores, RAG, I/O humano, relógio, FP)
- Dados de processo e sensores em `tools/*/mock_data.json`

Nesta fase o LLM já raciocinava e chamava tools, mas o **mundo era falso de
dois jeitos ao mesmo tempo**: o passo IT podia avançar e o sensor continuar
no JSON estático do passo B enquanto o IT já estava no passo D.

### Fase B — ScenarioEngine (IT como runtime)

Os JSON `CENARIOS_0_10/IT_CAxx.json` deixaram de ser só documentação e
passaram a **executar**:

- Relógio acelerado (`SCENARIO_TIME_SCALE = 12` → 1 min real = 12 min de IT)
- Avanço de passo quando `elapsed` atinge `duration.typical`
- `monitor_process` passou a devolver passo corrente, sensores esperados,
  checks, campos de FP e `step_advanced`
- Processos `idle` não avançam; `finished` encerra o roteiro

O problema da dualidade ficou explícito: o IT era dinâmico; os sensores
continuavam mock.

### Fase C — Épico E1 (SimulationEngine) — fechado nesta data

Objetivo do E1 no `TCC_SPEC.md`: um único motor para passo IT, sensores,
eventos e controle manual. As quatro tasks foram implementadas:

| Task | Entrega | O que mudou para o agente |
|------|---------|---------------------------|
| **E1-T1** | `simulation/engine.py` singleton | `monitor_process` e `sensors` leem só do motor |
| **E1-T2** | Sensores derivados do IT + YAML | Leituras numéricas + status; desvio sem editar código |
| **E1-T3** | `TriggerEngine` + `pending_events` | Gatilhos IT visíveis no mesmo snapshot do passo |
| **E1-T4** | stdin `/sim` e `scripts/sim_ctl.py` | Demo ao vivo sem esperar N ciclos de 60 s |

`mock_data.json` das tools 1 e 2 ficou **deprecado** (referência histórica).
Bootstrap vive em `simulation/bootstrap/` e desvios em `simulation/profiles/`.

---

## 3. Arquitetura nesta data

```
                    stdin
                      │
              UserInputBroker
             /               \
     fila do agente      SimCommandQueue
             │                    │
        core/agent.py        tick_all()
             │                    │
        ToolRegistry              │
             │                    ▼
    ┌────────┴────────┐    SimulationEngine
    │ monitor_process │◄── get_monitor_output()
    │ sensors         │◄── get_sensor_readings()
    │ consult_manual  │        ├── ScenarioEngine
    │ notify / ask    │        ├── SensorStateStore
    │ get_current_time│        ├── TriggerEngine
    │ FP (status/fill │        └── EventQueue
    │     /export)    │
    └─────────────────┘
             │
        DeepSeek (tool_calls)
```

### 3.1 Loop do agente (`core/agent.py`)

1. Bloqueia na fila (`tick` ou texto do operador).
2. `AgentState.reset_cycle()` — **histórico do ciclo anterior é descartado**
   (lacuna conhecida; Épico E3 no backlog).
3. Até 10 iterações: `reasoning.step` → se houver `tool_calls`, `registry.dispatch`.
4. Erros consecutivos de reasoning: após 3, o ciclo é abortado.

O contrato das tools com o LLM **não mudou** no E1. O que mudou é a
**fonte** das observações de `monitor_process` e `sensors`.

### 3.2 Tools registradas

| Tool | Papel | Fonte de verdade nesta data |
|------|--------|-----------------------------|
| `monitor_process` | Processos, passo IT, expected_sensors, FP fields, `pending_events` | `SimulationEngine` |
| `sensors` | Leituras `value` / `status` / faixa | `SimulationEngine` |
| `consult_manual` | RAG (Chroma + DeepSeek chat) | `rag/` — corpus ainda incompleto no repo |
| `notify_user` / `ask_user` | Canal humano | UI + `UserInputBroker` |
| `get_current_time` | Relógio alinhado ao cenário | mesmo relógio do `ScenarioEngine` |
| `get_fp_status` / `fill_fp_field` / `export_fp` | Folha de Processo | `tools/tool6_full_FP/` (JSON + PDF) |

### 3.3 Mundo simulado (`simulation/`)

| Peça | Responsabilidade |
|------|------------------|
| `SimulationEngine` | Orquestra tick, sync de sensores, comandos, eventos |
| `ScenarioEngine` | Avanço temporal dos passos IT (não duplicado) |
| `SensorCatalog` + `sensor_exposure` | União passo corrente + sensores ambiente (painel SCADA) |
| `SensorStateStore` | Leituras runtime; prioridade perfil YAML > override CLI/trigger > persistido > default |
| `TriggerEngine` | `fixed_time`, `vehicle_event`, `sensor_alert`, `step_completion` |
| `EventQueue` | Eventos pendentes expostos em `pending_events` |
| `SimCommandQueue` + `control.py` | Comandos manuais drenados no início de `tick_all()` |

Processos bootstrap (`simulation/bootstrap/plant_config.json`):

| Processo | Status | Perfil |
|----------|--------|--------|
| CA01 | active | `CA01/default` (vehicle_event em B.1) |
| CA02 | active | `CA02/bearing_overheat` (SEN-BRT-02 = 71 °C warning) |
| CA07 | idle | `CA07/default` |

ITs CA01–CA10 existem em `CENARIOS_0_10/`; **só três processos estão ligados**
no runtime. Isso é a próxima lacuna (Épico E2).

---

## 4. Comportamento esperado na execução (nesta data)

### 4.1 Agente (`python main.py`)

- Primeiro ciclo dispara imediatamente (`tick` na fila).
- Ciclos seguintes a cada 60 s.
- O LLM deve começar por `monitor_process`, cruzar `sensors` nos processos
  `active`, notificar `warning`/`critical`, e só gravar FP após `ask_user`.
- Transição de passo (`step_advanced=true`) deve gerar `notify_user` informativo.
- Eventos simulados aparecem em `pending_events`; no modo programador a tool
  loga `[SIM] CA01 · vehicle_event: …`.

### 4.2 Controle da simulação (sem passar pelo LLM)

| Contexto | Sintaxe |
|----------|---------|
| Modo programador | `sim status CA01` |
| Modo operador | `/sim advance CA01 --minutes 12` |
| Processo isolado | `python scripts/sim_ctl.py set CA02 SEN-BRT-02 71 warning` |

Efeito: o próximo `sensors()` / `monitor_process()` vê o estado novo **sem
reiniciar o agente**. `advance` move o passo IT (ex.: CA01 A.1 → A.2 com ~13 min
de cenário).

### 4.3 Invariante que o E1 passou a garantir

IDs em `monitor_process.expected_sensors` = IDs em `sensors.readings` para o
mesmo processo e passo. Sem isso, o claim de “monitoramento alinhado à IT”
não se sustenta na banca.

---

## 5. Evidência automatizada nesta data

Suite do E1 em `tests/` (executar a partir da raiz do repo):

| Arquivo | O que trava |
|---------|-------------|
| `tests/test_simulation_engine.py` | Unificação, invariante sensores, tools sem `mock_data.json` |
| `tests/test_threshold_parser.py` | Parser de faixas textuais do IT |
| `tests/test_sensor_profiles.py` | YAML de desvio |
| `tests/test_trigger_engine.py` | Gatilhos e deduplicação |
| `tests/test_sim_control.py` | Parser `/sim`, set/advance/event, roteamento stdin |

Testes anteriores ao E1 continuam na raiz (`test_scenario_engine.py`,
`test_fp_store.py`, `test_user_input.py`, etc.). Não há CI ainda (Épico E10).

---

## 6. O que o E1 resolveu — e o que não resolveu

Lacunas da matriz em `TCC_SPEC.md` §5:

| Lacuna | Nesta data |
|--------|------------|
| Sensores desacoplados do IT | **Resolvida** (E1-T1, E1-T2) |
| Gatilhos IT não simulados | **Resolvida** (E1-T3, E1-T4) |
| Só 3 processos ativos | Aberta → E2 |
| Histórico resetado a cada ciclo | Aberta → E3 |
| Alertas duplicados | Aberta → E3 |
| FP sempre manual / auto_validated | Parcial (store existe; inteligência E4) |
| RAG não reprodutível | Aberta → E5 |
| Sem métricas / baseline | Aberta → E6 |
| Sem dashboard | Aberta → E7 |
| Sem logs exportáveis | Aberta → E8 |
| Guardrails de prompt | Aberta → E9 |
| Testes + CI unificados | Parcial → E10 |

Limitações conhecidas do motor (não bloqueiam demo do E1):

- Singleton do `SimulationEngine` não é thread-safe; o processo atual é
  single-thread no loop do agente + stdin.
- Caches internos (`_fired_keys`, snapshots) não têm TTL — irrelevante em
  demo curta, relevante se o turno simulado rodar horas.
- PDFs PDS não estão no repositório; faixas vêm de IT + `sensor_defaults.json`
  + YAML.

---

## 7. Como ler o próximo spec

O snapshot seguinte deve responder, no mínimo:

1. O que mudou no **contrato** das tools (campos novos, tools novas)?
2. O mundo simulado cresceu (CA03–CA10, novos perfis, novos gatilhos)?
3. O agente **lembra** algo entre ciclos (E3) ou ainda reseta?
4. Há métrica ou cenário gold que um avaliador possa repetir (E6)?

Se nada disso mudou, não abrir spec novo — atualizar README operacional basta.
