# Tools, loop ReAct e operação (para o professor)

| Campo | Valor |
|-------|-------|
| Data | 2026-08-30 |
| Status | snapshot |
| Escopo | Nove tools: origem dos dados, prompt, LLM, chamadas; como o operador vê e opera; furos; deck de slides |
| Predecessor | [`specs/2026-08-29-e12-documentacao.md`](2026-08-29-e12-documentacao.md) |

Este snapshot descreve o que o código **faz hoje**. Não substitui [`docs/ARCHITECTURE.md`](../docs/ARCHITECTURE.md) (camadas) nem [`docs/DEMO_SCRIPT.md`](../docs/DEMO_SCRIPT.md) (minutos da banca). Deck apresentável: [`docs/slides/professor.html`](../docs/slides/professor.html).

---

## 1. O agente em uma frase

Um processo Python (`main.py`) dispara um ciclo ReAct a cada **60 s** (e no arranque). O modelo **DeepSeek `deepseek-reasoner`** decide *quais* tools chamar. As tools **executam Python local**: leem a planta simulada, perguntam ao humano ou gravam a FP. **Oito das nove tools não chamam LLM.** Só `consult_manual` faz uma segunda ida à API (`deepseek-chat`) depois do retrieval no Chroma.

Há **uma** planta (`SimulationEngine`) e **um** broker (`UserInputBroker`). O dashboard HTTP só lê a planta/FP/log; `s`/`n` e `/sim` entram pelo mesmo broker do terminal.

```
Timer/chat → Trigger → [reasoning.step → tool_calls → registry.dispatch]* → texto final
                 ↑                         │
                 │                         └─ Python (sem LLM), exceto consult_manual
                 └─ system prompt + schemas OpenAI das 9 functions
```

Limite: `MAX_REACT_STEPS = 16` idas ao `reasoning.step` por ciclo (`config.py`). Cada step = **1** `chat.completions.create` com `tools=`. Se o modelo devolver várias `tool_calls` no mesmo step, todas correm em sequência e só depois há o próximo step.

---

## 2. Três camadas de “prompt” (não confundir)

| Camada | Onde | Vai para o LLM? | Papel |
|--------|------|-----------------|--------|
| **System prompt** | `core/prompts/system_prompt.py` | Sim, em **todo** ciclo do agente | Política: ordem das tools, HITL da FP, anti-spam, português |
| **Description da tool** | `tools/toolN_*/prompt.py` | Sim, no JSON `tools[]` da API | O modelo lê isto para saber *quando* chamar |
| **Field descriptions** | `schema.py` (Pydantic) | Sim, em `parameters` | Nomes e tipos dos argumentos |
| **Código `run()`** | `tools/toolN_*/tool.py` | **Não** | Execução determinística (exceto RAG generate) |

O system prompt **não está dentro** das tools. As tools só expõem `description` + schema. O LLM **não vê** o código Python.

---

## 3. Chamadas de modelo (contagem)

| Momento | Modelo | Quantas | Quando |
|---------|--------|---------|--------|
| Ciclo ReAct | `deepseek-reasoner` | 1 por *step* (máx. 16) | Sempre que há tick ou chat |
| `consult_manual` — generate | `deepseek-chat` (`RAG_DEEPSEEK_MODEL`) | +1 | Só se o agente chamar a tool **e** o índice Chroma existir |
| `consult_manual` — escopo | mesmo `deepseek-chat` | 0 ou +1 | Se a query **não** tiver código CA e `SCOPE_LLM_FALLBACK=true` |
| Embeddings RAG | **local** (`BAAI/bge-m3`) | 0 API DeepSeek | Retrieval / ingest |

**Não há LLM** em: `monitor_process`, `sensors`, `notify_user`, `ask_user`, `get_current_time`, `get_fp_status`, `fill_fp_field`, `export_fp`.

Ciclo típico banca (CA02 71 °C), se o modelo obedecer o prompt: ~4–6 steps do reasoner (monitor → sensors → notify → texto). Sem `consult_manual` = só o reasoner.

---

## 4. As nove tools (precisão)

Registo em `main.py` → `ToolRegistry`. Despacho: `registry.dispatch` valida Pydantic e devolve JSON string (observation).

### 4.1 `monitor_process` (Tool 1)

| | |
|--|--|
| Pasta | `tools/tool1_monitor_process/` |
| Prompt próprio | Só `DESCRIPTION` em `prompt.py` (não é um segundo chat) |
| LLM na execução | Não |
| Entrada | `process_id` opcional |
| Dados | `SimulationEngine.get()` → `tick_all()` (avança IT + sensores + `/sim` pendente) → `get_monitor_output()` |
| Origem | ITs `data/processo_ouro/IT_CAxx.json` + planta (`--plant banca` ou `plant_config.json`) + store de sensores |

Devolve, por processo: status (`active`/`idle`/`finished`), passo, tempos, `needs_attention`, `attention_reason`, `expected_sensors`, `fp_fields_current_step`, `pending_events`, `step_advanced`.

**Efeito colateral importante:** é esta tool que **faz o tempo da planta andar**. Sem `monitor_process` no ciclo, o cenário não ticks.

### 4.2 `sensors` (Tool 2)

| | |
|--|--|
| Prompt | Só `DESCRIPTION` |
| LLM | Não |
| Entrada | `process_id` obrigatório |
| Dados | `SimulationEngine.get_sensor_readings(process_id)` |
| Extra | Se um sensor voltou a `normal`, `TurnMemory.clear_alert` (permite novo warning depois) |

O prompt do sistema manda chamar **só** se `needs_attention=true`. A tool **não** recusa os outros CAs — o furo é de política (prompt), não de código.

### 4.3 `consult_manual` (Tool 3)

| | |
|--|--|
| Prompt tool | `DESCRIPTION` (citation, não substituir a planta) |
| Prompt interno RAG | `TEXT_QA_TEMPLATE` em `rag/query.py` — **outro** system/user para o `deepseek-chat` |
| LLM | Sim: generate (+ escopo opcional). Embeddings locais |
| Entrada | `process_id`, `query` |
| Dados | Chroma (`CHROMA_PATH`, default `./chroma_db`), chunks flatten de `IT_CAxx.json` (1 chunk/passo). PDF só se tiver sido ingestido |
| Sem índice | Observation `source=error` (“Índice RAG indisponível…”). **Não inventa** procedimento |

A query enviada ao RAG é `"[CA01] …"` — o código na pergunta costuma resolver o filtro sem o LLM de escopo.

### 4.4 `notify_user` (Tool 4a)

| | |
|--|--|
| Prompt | `NOTIFY_DESCRIPTION` |
| LLM | Não |
| Dados lidos | Nenhum da planta. Escreve no Rich / `AgentLog` |
| Memória | `TurnMemory`: alerta `{process_id}:{sensor_id}:{level}` ou transição de passo. 2.ª vez → `action: suppressed` **sem** pintar o painel |

Níveis: `info` / `warning` / `critical`. `kind`: `alert` | `step` | `info`.

**Operador:** único sítio em que o modo operador “fala sozinho” (painéis Atenção / Crítico / Informação).

### 4.5 `ask_user` (Tool 4b)

| | |
|--|--|
| Prompt | `ASK_USER_DESCRIPTION` |
| LLM | Não |
| Bloqueio | `ui.ask` → `UserInputBroker.wait_for_answer()` (stdin **ou** `POST /api/answer`) |
| FP | Se vier `process_id`+`section`+`field`, interpreta `s`/`sim`/`n` via `interpret_fp_reply` |
| Anti-spam | Se o campo já foi perguntado/gravado no turno → `action: skipped` sem perguntar de novo |

Devolve `user_response` para o **próximo** step do reasoner usar em `fill_fp_field`.

### 4.6 `get_current_time` (Tool 5)

| | |
|--|--|
| Prompt | Só `DESCRIPTION` |
| LLM | Não |
| Dados | `ScenarioEngine.get().now()` — **relógio simulado** (escala `SCENARIO_TIME_SCALE=12`), o mesmo de `started_at` |

Não é o relógio do Windows. Serve para `fixed_time` e passagem de turno.

### 4.7 `get_fp_status` (Tool 6a)

| | |
|--|--|
| Prompt | `GET_FP_STATUS_DESCRIPTION` (usar `actionable_fields`, não o pending inteiro) |
| LLM | Não |
| Dados | Snapshot IT (`ScenarioEngine`) + `FpStore` + `propose_value` (lê sensores se `auto_validated`) + `fp_rules.is_actionable` |

Proposta de checkbox = `"sim"`. Sensor = valor formatado + `proposed_source` (ex. `SEN-BRT-02`). Seção D: `next_row_id`.

### 4.8 `fill_fp_field` (Tool 6b)

| | |
|--|--|
| Prompt | “chame `ask_user` antes; `operator_confirmed=true`” |
| LLM | Não |
| Dados | Grava em `FpStore` (memória do processo Python) |
| Recusa real | `operator_confirmed=false` → `ValueError: Confirme com ask_user antes de preencher.` Condicional sem desvio → recusa |

**Furo:** o boolean é o que o **LLM envia**. Se o modelo mentir `operator_confirmed=true` sem ter havido `ask_user`, o store **grava**. Não há E9 a cruzar com o broker.

### 4.9 `export_fp` (Tool 6c)

| | |
|--|--|
| Prompt | Só “use no fim do turno” |
| LLM | Não |
| Dados | `FpStore.export` → `output/fp/<id>.json` e `.pdf`; limpa propostas FP da `TurnMemory` (não zera alertas da planta) |

---

## 5. Tabela-resumo (professor)

| Tool | Lê | Escreve | LLM? | Prompt extra além da description? |
|------|----|---------|------|-----------------------------------|
| `monitor_process` | Planta + IT | Avança tick | Não | Não |
| `sensors` | Store de sensores | Limpa alerta se `normal` | Não | Não |
| `consult_manual` | Chroma | — | Sim (`deepseek-chat`) | Template QA do RAG |
| `notify_user` | TurnMemory | Painel + log | Não | Não |
| `ask_user` | Operador | TurnMemory FP | Não | Não |
| `get_current_time` | Relógio do cenário | — | Não | Não |
| `get_fp_status` | IT + FpStore + sensores | — | Não | Não |
| `fill_fp_field` | Spec IT | FpStore | Não | Contrato HITL só no prompt + flag |
| `export_fp` | FpStore | Disco JSON/PDF | Não | Não |

---

## 6. Como rodar

```bash
cd agent_react
# .env com DEEPSEEK_API_KEY (obrigatório para o ReAct live)
python main.py --mode operador --plant banca --dashboard
```

| Destino | URL / sítio |
|---------|-------------|
| Terminal operador | Quase mudo; só painéis |
| Dashboard | http://127.0.0.1:8765 |
| Kiosk (projetor) | http://127.0.0.1:8765/?kiosk=1 |
| OpenAPI | http://127.0.0.1:8765/docs |
| Ver o ReAct | `--mode programador` (outra sessão ou em vez de operador) |

Ingest (`python scripts/ingest.py --docs data/processo_ouro --reset`) **não** é necessário para alerta CA02 + FP. Só para `consult_manual` devolver `source=rag`.

Offline (sem API): `python scripts/run_eval.py --actor both` + HTML em `docs/examples/`.

---

## 7. O que cada “mensagem” é — e o que o operador deve fazer

### 7.1 Modo operador (o que a banca deve usar)

O modo operador **esconde** Trigger, Action, Observation, Thought e a resposta final do LLM. O humano só vê:

| Painel (título Rich) | Quem disparou | O que fazer |
|----------------------|---------------|-------------|
| *(linha dim)* “Monitoramento ativo.” | `banner()` | Nada. Arranque. |
| **Atenção** (amarelo) | `notify_user` level `warning` | Ler. Não precisa teclar. Ex.: mancal 71 °C. |
| **Crítico** (vermelho) | `notify_user` level `critical` | Ler; priorizar. |
| **Informação** (ciano) | `notify_user` level `info` | Transição de passo, FP gravada, etc. |
| **FP** (azul) | `ask_user` com metadados de campo | **`s`** confirma o valor proposto; **`n`** recusa (não grava); **outro texto** substitui o valor. |
| **Agente** (azul) | `ask_user` sem FP | Responder em texto livre. |
| **Simulação** (verde/vermelho) | Comando `/sim` (não passa pelo LLM) | Feedback de `status` / `advance` / `event`. Não é fala do agente. |
| **Erro** | Falha de API / tool | Não é operação normal. |

Enquanto o painel **FP** / **Agente** está aberto, o ciclo ReAct está **bloqueado**. Digitar no terminal vai para a resposta HITL, não para um novo chat. No dashboard: a mesma pergunta em “Pergunta (HITL)”.

Texto **sem** `/sim` e **sem** HITL pendente = chat: vira o próximo trigger (“O operador enviou uma mensagem: …”) e o LLM volta a escolher tools.

### 7.2 Comandos que o operador pode usar (não são o agente)

Prefixo obrigatório no modo operador:

```text
/sim status
/sim advance CA01 --minutes 13
/sim event CA01 vehicle_arrived 1
/sim set CA02 SEN-BRT-02 71 warning
/sim reset-turn
```

No dashboard (fora do kiosk): botões **CA02 71 warning**, **advance CA01 13**, **vehicle_arrived CA01**.

`/sim` **não** gasta token. Muda a planta; o próximo `monitor_process` (tick ou ciclo) vê o novo estado.

### 7.3 Modo programador (só para mostrar o “miolo” ao professor)

| Label no log | Significado |
|--------------|-------------|
| **Trigger** | Motivo do ciclo (timer ou frase do operador) + resumo da `TurnMemory` |
| **Action** | Tool que o LLM pediu + argumentos |
| **Observation** | JSON devolvido pela tool (sem LLM, salvo RAG) |
| **Reasoning** | Cadeia interna do `deepseek-reasoner` (se `SHOW_REASONING`) |
| **Thought / Resposta** | Texto final do ciclo (o operador **não** vê isto no modo operador) |

O dashboard, se ligado, mostra um log curto (`GET /api/log`) mesmo no modo operador — útil para o professor ver Actions sem saturar o terminal.

### 7.4 Sequência que o operador deve esperar (pack banca)

1. Arranque → card CA02 em atenção (planta). Pouco depois, painel **Atenção** com 71 °C (se o LLM chamar `notify_user`).
2. ~60 s depois: **não** deve repetir o mesmo banner (`suppressed`).
3. `/sim advance CA01 --minutes 13` → próximo ciclo: **Informação** A.1→A.2 e/ou painel **FP** (DDS). Operador: `s`.
4. Opcional: `vehicle_arrived` → nova linha seção D → de novo `s`/`n`.
5. Manual: só se houver Chroma; senão não fingir PDF.

---

## 8. Furos e limitações (mostrar na reunião)

| Furo | Tipo | Porquê importa |
|------|------|----------------|
| **G3 publicado = replay** | Científico | 8/8 não é “o DeepSeek passou 8/8”. |
| **HITL da FP é prompt + flag** | Segurança | LLM pode mandar `operator_confirmed=true` sem `ask_user`. Store só olha o boolean. E9 ausente. |
| **`sensors` em todos os CAs** | Política | Tool não bloqueia; gasta steps (teto 16) e atrasa `notify_user`. |
| **`consult_manual` sem ingest** | Demo | Erro honesto; o agente pode “alucinar” no texto final se ignorar a observation. |
| **Planta ≠ SCADA** | Escopo | Tudo é `SimulationEngine`. |
| **Sem guardrails E9** | Confiabilidade | Sem teto extra, sem recusa de tools, sem PII. |
| **Variabilidade** | Método | Mesmo prompt, outro run live pode omitir notify ou FP. |
| **9 headers de CA** | UX | Se o modelo ignorar `actionable_fields`, o operador é spammado (E4 tenta impedir via lista curta). |

O que **não** é furo: dashboard só ler; `/sim` fora do LLM; `notify` suppressed no 2.º tick (código, não fé no modelo); `fill` recusar `operator_confirmed=false`.

---

## 9. Deck de slides (esta semana)

Abrir no browser (F11 / setas):

**[`docs/slides/professor.html`](../docs/slides/professor.html)**

Ordem sugerida (~20–25 min + demo):

1. Título e tese em uma frase  
2. Camadas (UI → ReAct → tools → planta)  
3. Quem chama LLM (reasoner vs tools)  
4–6. As 9 tools (3 slides)  
7. De onde vêm os dados  
8. HITL da FP (`s`/`n`)  
9. O que o operador vê  
10. Como rodar  
11. Demo ao vivo (ou traces HTML)  
12. Furos  
13. Pedido ao professor (aceitar G3=replay; prioridade E9 vs eval live)

Notas de orador: este ficheiro + [`docs/DEMO_SCRIPT.md`](../docs/DEMO_SCRIPT.md). Não afirmar eval live 8/8.

## Como testar

```bash
python main.py --mode operador --plant banca --dashboard
# abrir docs/slides/professor.html no browser
# abrir docs/examples/trace_CA02_warning.html se a API falhar
```
