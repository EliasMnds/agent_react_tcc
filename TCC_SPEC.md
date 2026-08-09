# SPEC — Agent ReAct para TCC 100%

> **Documento de especificação e backlog de implementação**  
> Projeto: Agente autônomo ReAct para monitoramento de processos industriais de beneficiamento de ouro  
> Objetivo: fechar todas as lacunas entre o estado atual (~70–75%) e um TCC completo, demonstrável e academicamente defensável.

---

## 1. Visão do produto

### 1.1 Problema de negócio

Operadores de planta industrial precisam monitorar múltiplos processos (CA01–CA10), reagir a desvios de sensores, seguir Instruções de Trabalho (IT), preencher Folhas de Processo (FP) e consultar manuais técnicos (RT/FP/PDS). O agente deve **automatizar a vigilância**, **propor ações**, **interagir com o operador** e **registrar evidências** — simulando o papel de um supervisor inteligente.

### 1.2 Proposta de valor do TCC

Demonstrar que um agente **ReAct** (Reasoning + Acting), equipado com **tools especializadas**, **RAG sobre documentação técnica** e **motor de cenário baseado em IT**, consegue:

1. Detectar anomalias e transições de passo de forma autônoma;
2. Preencher FP com confirmação humana (human-in-the-loop);
3. Consultar manuais quando o contexto operacional exige;
4. Superar um baseline de regras fixas em cenários controlados — com **métricas quantitativas**.

### 1.3 Definition of Done — TCC 100%

O TCC estará **100%** quando todos os itens abaixo forem verdadeiros:

| # | Critério global |
|---|-----------------|
| G1 | Simulação **unificada**: passo IT, sensores, eventos e alertas derivam do mesmo motor |
| G2 | **10 processos** (CA01–CA10) executáveis com perfis de demo documentados |
| G3 | Agente passa em **≥ 90%** dos cenários gold da suite de avaliação |
| G4 | Baseline de regras fixas implementado e **comparado** com o agente ReAct |
| G5 | RAG **reprodutível**: corpus versionado, ingest documentado, consulta validada |
| G6 | Dashboard de demonstração funcional para banca (estado, sensores, FP, log do agente) |
| G7 | Logs estruturados exportáveis para gráficos e seção de resultados |
| G8 | Memória de turno evita alertas duplicados e perda de contexto entre ciclos |
| G9 | Suite de testes automatizada (`pytest`) com CI |
| G10 | Documentação acadêmica (metodologia, arquitetura, resultados, limitações) pronta |

---

## 2. Baseline — o que já existe (não refazer)

Use esta seção como **ponto de partida**. Tasks futuras devem **estender**, não reescrever.

| Componente | Status | Localização |
|------------|--------|-------------|
| Loop ReAct + DeepSeek | ✅ Funcional | `core/agent.py`, `core/reasoning.py` |
| 9 tools registradas | ✅ Funcional | `tools/tool1..6/` |
| ScenarioEngine (tempo IT) | ✅ Funcional | `tools/tool1_monitor_process/scenario_engine.py` |
| ITs CA01–CA10 | ✅ Dados prontos | `CENARIOS_0_10/IT_CAxx.json` |
| FP store + export JSON/PDF | ✅ Funcional | `tools/tool6_full_FP/` |
| RAG pipeline | ✅ Parcial | `rag/`, `chroma_db/` (corpus incompleto no repo) |
| UI terminal (operador/programador) | ✅ Funcional | `core/ui/` |
| Error handling + retry | ✅ Funcional | `core/error_handling.py` |
| Testes unitários de componentes | ✅ Parcial | `test_*.py` (sem pytest/CI) |

**Dívida técnica conhecida (motiva este SPEC):**

- Sensores desacoplados do cenário IT (`mock_data.json` estático vs. `ScenarioEngine` dinâmico).
- Apenas 3 processos no mock ativo (CA01, CA02, CA07 idle).
- Sem avaliação quantitativa do comportamento do agente.
- PDFs RT/FP/PDS ausentes do repositório; RAG não reprodutível do zero.
- Histórico resetado a cada ciclo (`AgentState.reset_cycle()`).
- Sem interface web para demonstração.

---

## 3. Épicos e tasks

Convenção de IDs: `E{épico}-T{task}` (ex.: `E1-T3`).

Cada task contém:

- **User story** — perspectiva operador/pesquisador
- **Negócio** — por que importa para o TCC
- **Técnico** — o que implementar, onde, como
- **Critérios de aceite** — checklist verificável
- **Resultado esperado** — entregável concreto ao final

---

## ÉPICO E1 — Simulação unificada (SimulationEngine)

> **Objetivo:** eliminar a dualidade entre `ScenarioEngine` (IT) e mocks estáticos de sensores/processos.

---

### E1-T1 — Criar módulo `SimulationEngine` central

**User story**  
Como **desenvolvedor do TCC**, quero um único motor de simulação, para que passo IT, sensores e eventos sejam coerentes entre si em qualquer demo ou teste.

**Negócio**  
Sem coerência simulada, o agente pode receber um passo A.3 do IT com leituras de sensores do passo B.1 — invalidando qualquer claim de “monitoramento inteligente” na banca.

**Técnico**

1. Criar `simulation/engine.py` (ou `tools/simulation/engine.py`) como **singleton**, encapsulando:
   - `ScenarioEngine` existente (não duplicar lógica de avanço de passo);
   - estado de sensores por `process_id` + `sensor_id`;
   - fila de eventos (`vehicle_arrival`, `sensor_alert`, etc.).
2. Refatorar `MonitorProcessTool` e `SensorsTool` para ler **exclusivamente** do `SimulationEngine`.
3. Manter compatibilidade de schemas de saída (`MonitorProcessOutput`, `SensorsOutput`) — contrato OpenAI das tools não muda.
4. `mock_data.json` passa a ser **bootstrap inicial** ou **perfis de cenário**, não fonte runtime.

**Critérios de aceite**

- [ ] Nenhuma tool lê `mock_data.json` diretamente em runtime (exceto loader de perfil na init).
- [ ] Ao avançar passo no IT, `expected_sensors` do snapshot batem com sensores retornados por `sensors`.
- [ ] Testes unitários cobrem init, tick, leitura de sensores pós-tick.

**Resultado esperado**  
Módulo `SimulationEngine` importável, com API documentada em docstring, substituindo a leitura direta de mocks. Demo: avançar passo IT altera coerentemente o conjunto de sensores expostos.

---

### E1-T2 — Modelo de dados de sensores derivado do IT

**User story**  
Como **operador simulado**, quero que os sensores reflitam o passo corrente da IT, para que alertas façam sentido operacional.

**Negócio**  
O IT já declara sensores por passo (`sensors[]` com `role`, `variable`, thresholds). A simulação deve materializar esses metadados em leituras numéricas.

**Técnico**

1. Para cada sensor declarado no passo IT, gerar `SensorReading` com:
   - `sensor_id`, `sensor_name`, `unit`, `expected_range` extraídos do IT/PDS;
   - `value` inicial dentro da faixa **normal** (configurável por perfil);
   - `status`: `normal` | `warning` | `critical`.
2. Mapear faixas textuais do IT/PDS para parser simples (ex.: `"0-65 C"`, `">=4 h"`, `"30-60 t"`).
3. Arquivo de override opcional: `simulation/profiles/{process_id}.yaml` para forçar desvios (ex.: CA02 temp 71°C = warning).

**Critérios de aceite**

- [ ] CA01 no passo A.1 retorna sensores coerentes com IT_CA01 (SEN-PAM-01, SEN-PIL-P1, etc.).
- [ ] Perfil `CA02_overheat` força SEN-BRT-02 em warning sem editar código.
- [ ] Parser de faixas coberto por testes (mín. 5 formatos).

**Resultado esperado**  
Sensores dinâmicos por passo + perfis declarativos de desvio. README de simulação explicando como ativar perfil.

---

### E1-T3 — Simulador de eventos e gatilhos IT

**User story**  
Como **pesquisador**, quero simular gatilhos como `sensor_alert`, `vehicle_event` e `fixed_time`, para validar se o agente reage conforme o system prompt.

**Negócio**  
Grande parte das ITs usa gatilhos além de `elapsed_time`. Sem simulá-los, o TCC cobre só avanço temporal — metade do modelo de negócio.

**Técnico**

1. Implementar em `SimulationEngine`:
   - **`fixed_time`**: comparar `get_current_time()` com horário do passo;
   - **`sensor_alert`**: emitir evento quando sensor cruza threshold;
   - **`vehicle_event`**: evento discreto (ex.: caminhão #3 chegou) via perfil ou comando CLI;
   - **`step_completion`**: já parcialmente coberto pelo tick — formalizar transição.
2. Expor eventos pendentes em `monitor_process` (campo novo opcional `pending_events: []`) ou tool dedicada `get_simulation_events`.
3. Documentar JSON de perfil de evento em `simulation/profiles/`.

**Critérios de aceite**

- [ ] Perfil CA01 dispara `vehicle_event` no passo B.x conforme IT.
- [ ] `sensor_alert` muda `status` do sensor e gera evento visível ao agente.
- [ ] Modo programador loga eventos simulados.

**Resultado esperado**  
Catálogo de ≥ 3 tipos de gatilho simulados, com exemplos em perfis YAML/JSON e testes automatizados.

---

### E1-T4 — CLI/API de controle da simulação

**User story**  
Como **apresentador na banca**, quero disparar desvios e eventos sob demanda, para demonstrar reação do agente ao vivo.

**Negócio**  
Demo ao vivo exige controle — não depender de esperar 60s × N ciclos.

**Técnico**

1. Comandos no stdin (modo programador) ou script `scripts/sim_ctl.py`:
   - `sim status CA02`
   - `sim set CA02 SEN-BRT-02 71 warning`
   - `sim event CA01 vehicle_arrived 3`
   - `sim advance CA01 --minutes 12`
2. Comandos enfileirados na mesma `event_queue` ou canal dedicado consumido pelo `SimulationEngine`.
3. Documentar no README seção “Controle de simulação”.

**Critérios de aceite**

- [ ] Comando de desvio reflete no próximo `sensors()` sem reiniciar agente.
- [ ] Comando de avanço temporal acelera passo IT.
- [ ] Operador mode: comandos prefixados com `/sim` para não confundir com chat.

**Resultado esperado**  
Ferramenta de controle reproduzível para demo e gravação de vídeo do TCC.

---

**Resultado esperado do ÉPICO E1 (conjunto)**  
Simulação coerente ponta a ponta: IT + sensores + eventos + controle manual. Base para todos os épicos seguintes.

---

## ÉPICO E2 — Cobertura completa CA01–CA10

> **Objetivo:** todos os processos do Processo Ouro executáveis com perfis de demonstração.

---

### E2-T1 — Configuração multi-processo

**User story**  
Como **operador da planta simulada**, quero ver CA01 a CA10 no painel de monitoramento, para refletir a operação real da UBS.

**Negócio**  
TCC sobre “monitoramento de processos industriais” com 3 de 10 processos parece incompleto.

**Técnico**

1. Substituir `tools/tool1_monitor_process/mock_data.json` por `simulation/plant_config.json`:
   ```json
   {
     "processes": [
       {"process_id": "CA01", "status": "active", "profile": "default"},
       {"process_id": "CA02", "status": "active", "profile": "overheat_demo"},
       ...
     ]
   }
   ```
2. Default: CA01–CA06 active, CA07 idle, CA08–CA10 active (ajustável).
3. `monitor_process()` sem filtro retorna todos configurados.

**Critérios de aceite**

- [ ] 10 processos listados; status respeitados (idle não avança).
- [ ] `monitor_process("CA05")` filtra corretamente.
- [ ] Processos idle/finished documentados no output.

**Resultado esperado**  
Planta simulada completa, configurável em um único JSON.

---

### E2-T2 — Perfis de demo por processo

**User story**  
Como **pesquisador**, quero perfis pré-definidos (“normal”, “anomalia”, “fim_de_turno”) por CA, para repetir experimentos.

**Negócio**  
Reprodutibilidade é requisito científico básico.

**Técnico**

1. Diretório `simulation/profiles/` com um arquivo por combinação relevante:
   - `CA02/default.yaml`
   - `CA02/bearing_overheat.yaml`
   - `CA01/end_of_shift.yaml`
2. Cada perfil define: overrides de sensor, eventos programados, tempo inicial simulado.
3. Script `scripts/run_scenario.py --process CA02 --profile bearing_overheat --mode eval`.

**Critérios de aceite**

- [ ] Mín. 2 perfis para CA01, CA02, CA03; 1 perfil default para demais.
- [ ] Mesmo perfil + seed → mesma sequência de leituras (determinismo).

**Resultado esperado**  
Biblioteca de perfis versionada + script de execução documentado.

---

### E2-T3 — Validação de integridade IT × SimulationEngine

**User story**  
Como **desenvolvedor**, quero garantir que cada IT_CAxx.json carrega e executa sem erro, para não descobrir falha na demo.

**Negócio**  
ITs têm ~1800 linhas cada — erros de schema quebram credibilidade.

**Técnico**

1. Script `scripts/validate_its.py`:
   - carrega CA01–CA10;
   - verifica passos, durações, sensores, fp_fields;
   - roda 1 tick por processo;
   - reporta warnings (passo sem sensor, FP sem fill_type, etc.).
2. Teste pytest `test_all_scenarios_load`.

**Critérios de aceite**

- [ ] 10/10 ITs passam na validação.
- [ ] Relatório em `output/validation/scenarios_report.json`.

**Resultado esperado**  
Relatório automático de integridade dos cenários, executável antes de cada demo.

---

**Resultado esperado do ÉPICO E2 (conjunto)**  
Planta simulada CA01–CA10 com perfis reprodutíveis e validação automática de ITs.

---

## ÉPICO E3 — Memória e continuidade do agente

> **Objetivo:** o agente lembra o turno, evita spam e mantém contexto útil entre ciclos.

---

### E3-T1 — Memória de turno (TurnMemory)

**User story**  
Como **operador**, quero receber cada alerta crítico uma vez, para não ser bombardeado a cada 60 segundos.

**Negócio**  
Operador real ignora sistema que repete o mesmo aviso; agente deve ser inteligente socialmente.

**Técnico**

1. Criar `core/turn_memory.py`:
   - `notified_alerts: set[str]` — chave `{process_id}:{sensor_id}:{level}`;
   - `notified_step_transitions: set[str]`;
   - `last_fp_proposals: dict` — evitar re-perguntar mesmo campo.
2. Injetar resumo compacto no trigger de cada ciclo (não no system prompt estático):
   ```
   Memória do turno: alertas já enviados: CA02/SEN-BRT-02/warning; ...
   ```
3. `notify_user` registra alerta na memória; system prompt instrui a consultar memória.

**Critérios de aceite**

- [ ] Mesmo alerta CA02/warning não dispara 2× seguidas.
- [ ] Novo desvio (normal→critical) dispara novamente.
- [ ] Reset de memória ao `export_fp` ou comando `sim reset-turn`.

**Resultado esperado**  
Comportamento de notificação “humano” + testes de deduplicação.

---

### E3-T2 — Histórico seletivo entre ciclos

**User story**  
Como **agente**, quero lembrar decisões recentes do operador, para não repetir perguntas já respondidas.

**Negócio**  
`reset_cycle()` apaga tudo — perde-se confirmação de FP dada há 2 minutos.

**Técnico**

1. Alterar `AgentState.reset_cycle()`:
   - Manter: system prompt + últimas N mensagens (config `CYCLE_HISTORY_KEEP = 6`);
   - OU manter só mensagens marcadas `persistent=True` (tool results de FP, ask_user).
2. Adicionar resumo automático se histórico > token budget (compactação simples em texto).

**Critérios de aceite**

- [ ] Resposta de `ask_user` persiste entre ciclos.
- [ ] Histórico não cresce indefinidamente (limite configurável).
- [ ] Sem regressão nos testes de formato de mensagem API.

**Resultado esperado**  
Agente mantém continuidade conversacional e operacional dentro do turno.

---

### E3-T3 — Estado persistente em disco (opcional session resume)

**User story**  
Como **desenvolvedor**, quero retomar simulação após reiniciar o processo, para demos longas.

**Técnico**

1. Serializar `SimulationEngine` + `TurnMemory` + `FpStore` em `output/session/state.json`.
2. Flag `--resume` em `main.py`.
3. Documentar limitações (não resume histórico LLM completo — só estado operacional).

**Critérios de aceite**

- [ ] Reiniciar `main.py --resume` continua passo IT e FP parcial.
- [ ] Estado corrompido → fallback limpo com log.

**Resultado esperado**  
Sessão resumível para demos > 1h ou defesa presencial.

---

**Resultado esperado do ÉPICO E3 (conjunto)**  
Agente com memória de turno, histórico útil e sessão resumível — comportamento profissional e defensável.

---

## ÉPICO E4 — Folha de Processo (FP) inteligente

> **Objetivo:** FP alinhada ao IT, com preenchimento assistido e validação.

---

### E4-T1 — Preenchimento `auto_validated` a partir de sensores

**User story**  
Como **operador**, quero que o agente proponha valores de sensores automaticamente nos campos auto_validated, para eu só confirmar coerência.

**Negócio**  
IT define `fill_type: auto_validated` — hoje o agente trata tudo como manual.

**Técnico**

1. Em `FillFpFieldTool` ou camada pré-agente:
   - detectar `fill_type == auto_validated`;
   - resolver valor via `sensors()` + mapeamento sensor→campo no IT (se existir `sensor_id` no fp_field).
2. System prompt: para auto_validated, propor valor e pedir confirmação simplificada (“Valor X da balança confere?”).
3. Testes com passo IT que tenha fp_field auto_validated.

**Critérios de aceite**

- [ ] Campo auto_validated recebe valor do sensor correspondente.
- [ ] `operator_confirmed=false` continua bloqueando gravação.
- [ ] Log programador mostra origem do valor (sensor_id).

**Resultado esperado**  
Fluxo FP fiel ao modelo de negócio da IT v2.0 para campos automáticos.

---

### E4-T2 — Campos `conditional` e `on_completion`

**User story**  
Como **operador**, quero que campos condicionais só apareçam quando há desvio, para a FP refletir a realidade.

**Técnico**

1. Parser de `condition` no fp_field (texto livre do IT → eval seguro ou regras pré-mapeadas).
2. Agente só chama `fill_fp_field` se condição verdadeira (instrução no prompt + helper `fp_rules.py`).
3. `on_completion`: preencher ao detectar `step_advanced` do passo que continha o campo.

**Critérios de aceite**

- [ ] Campo conditional ignorado em operação normal.
- [ ] Campo conditional preenchido quando perfil simula desvio.
- [ ] on_completion dispara na transição de passo.

**Resultado esperado**  
Cobertura dos `fill_trigger` e `fill_type` principais do schema IT 2.0.

---

### E4-T3 — Seção D — log de caminhões (row_id)

**User story**  
Como **operador de recebimento**, quero registrar múltiplos caminhões na seção D, cada um em sua linha.

**Técnico**

1. Validar `row_id` incremental em `FpStore.fill_field`.
2. `get_fp_status` lista rows existentes na seção D.
3. Cenário CA01 com 3 `vehicle_event` → 3 rows.

**Critérios de aceite**

- [ ] 3 caminhões → 3 conjuntos de campos seção D no JSON exportado.
- [ ] PDF exibe rows separadas.

**Resultado esperado**  
Demo CA01 recebimento multi-caminhão exportável em JSON/PDF.

---

### E4-T4 — Validação de FP contra ground truth

**User story**  
Como **pesquisador**, quero comparar FP exportada com FP esperada do cenário, para medir acurácia.

**Técnico**

1. Arquivos `evaluation/ground_truth/fp/CA01_shift1.json` com campos esperados.
2. Função `evaluate_fp(actual, expected) → {precision, recall, missing, extra}`.
3. Integrar na suite de avaliação (ÉPICO E6).

**Critérios de aceite**

- [ ] Métricas calculadas para CA01 e CA02.
- [ ] Relatório JSON + resumo legível.

**Resultado esperado**  
Métrica objetiva de qualidade de preenchimento FP para a monografia.

---

**Resultado esperado do ÉPICO E4 (conjunto)**  
FP operacionalmente correta, validada quantitativamente, exportável por turno.

---

## ÉPICO E5 — RAG reprodutível e corpus completo

> **Objetivo:** consulta ao manual defensável academicamente, reprodutível do zero.

---

### E5-T1 — Organizar corpus versionado

**User story**  
Como **pesquisador**, quero todos os documentos RT/FP/PDS/IT versionados no repo (ou submodule), para qualquer pessoa reindexar.

**Negócio**  
Sem corpus, RAG vira caixa-preta dependente de `chroma_db` opaco.

**Técnico**

1. Estrutura alvo:
   ```
   data/processo_ouro/
     CA01/
       DOC_CA01_RT_FP_PDS.pdf   (ou .docx)
       IT_CA01.pdf
       IT_CA01.json             (já existe)
     ...
   ```
2. Se PDFs não puderem ir ao Git (tamanho/licença): pacote zip documentado + hash SHA256 em `data/CORPUS_MANIFEST.json`.
3. Atualizar `.gitignore` — não commitar `chroma_db/` gerado; commitar manifest.

**Critérios de aceite**

- [ ] Manifest lista todos os arquivos por CA01–CA10.
- [ ] Instrução de download alternativa documentada.

**Resultado esperado**  
Corpus rastreável, citável na metodologia do TCC.

---

### E5-T2 — Ingestão incluindo JSON IT como documento

**User story**  
Como **desenvolvedor**, quero indexar ITs JSON além de PDF, para RAG funcionar mesmo sem PDFs.

**Técnico**

1. Estender `rag/ingest.py`:
   - suportar `.json` (IT) via reader customizado que flatten sequências/passos em texto;
   - OU exportar IT→txt automático no ingest.
2. Metadados: `doc_type=IT`, `procedimento=CAxx`.

**Critérios de aceite**

- [ ] `python scripts/ingest.py --docs data/processo_ouro --reset` indexa ≥ 10 procedimentos sem PDF.
- [ ] `consult_manual("CA01", "Quais sensores no passo A.2?")` retorna resposta coerente.

**Resultado esperado**  
RAG funcional só com JSONs — PDFs viram enrichment, não dependência.

---

### E5-T3 — Avaliação de qualidade RAG (retrieval)

**User story**  
Como **pesquisador**, quero medir se o RAG recupera o chunk certo, independente do agente.

**Técnico**

1. Dataset `evaluation/rag/queries.jsonl`:
   ```json
   {"process_id":"CA01","query":"...","expected_doc_type":"IT","expected_keywords":["SEN-BAL-P1"]}
   ```
2. Script `scripts/eval_rag.py`: hit rate @k, MRR.
3. Baseline mínimo documentado (ex.: hit@3 ≥ 70%).

**Critérios de aceite**

- [ ] ≥ 20 queries anotadas.
- [ ] Relatório em `output/evaluation/rag_report.json`.

**Resultado esperado**  
Seção de resultados RAG com números, não só qualitativo.

---

### E5-T4 — Integração agente × RAG com citações

**User story**  
Como **operador**, quero ver de onde veio a informação quando o agente cita o manual.

**Técnico**

1. `notify_user` ou resposta final inclui `source_file` quando resposta usou `consult_manual`.
2. Modo programador: exibir `source_chunks` no log.
3. Prompt: citar fonte ao usar manual.

**Critérios de aceite**

- [ ] Pergunta que exige manual → resposta menciona IT ou RT de origem.
- [ ] Chunks visíveis no modo programador.

**Resultado esperado**  
Rastreabilidade das respostas — requisito de confiança em IA industrial.

---

**Resultado esperado do ÉPICO E5 (conjunto)**  
RAG reprodutível, avaliado quantitativamente, integrado ao agente com citações.

---

## ÉPICO E6 — Framework de avaliação científica

> **Objetivo:** evidência numérica para a monografia — o coração acadêmico do TCC.

---

### E6-T1 — Definir cenários gold

**User story**  
Como **orientador**, quero cenários com comportamento esperado explícito, para julgar se o agente cumpre o papel.

**Técnico**

1. Arquivo `evaluation/scenarios/gold/*.yaml`, exemplo:
   ```yaml
   id: CA02_bearing_warning
   profile: CA02/bearing_overheat.yaml
   max_cycles: 3
   expectations:
     - type: notify
       level: warning
       contains: "mancal"
     - type: tool_called
       name: sensors
       args: {process_id: CA02}
     - type: no_notify_duplicate
       within_cycles: 3
   ```
2. Mínimo **15 cenários** cobrindo: alerta sensor, step_advanced, FP fill, consult_manual, idle process, overdue step.

**Critérios de aceite**

- [ ] 15 cenários versionados com descrição em português.
- [ ] Cada cenário mapeado a seção do IT.

**Resultado esperado**  
Matriz cenário × expectativa — anexável à monografia.

---

### E6-T2 — Runner de avaliação offline (com LLM mockável)

**User story**  
Como **desenvolvedor**, quero rodar cenários gold em batch, para regressão após mudanças.

**Técnico**

1. `scripts/run_eval.py`:
   - inicializa simulação com perfil;
   - executa N ciclos do agente (ou mock LLM determinístico para CI);
   - captura trace: tools chamadas, notifies, FP state;
   - compara com expectations.
2. Modo `--mock-llm`: respostas gravadas em `evaluation/fixtures/llm_traces/`.
3. Modo `--live-llm`: usa DeepSeek (marca custo/tokens no relatório).

**Critérios de aceite**

- [ ] CI roda com mock-llm (< 2 min).
- [ ] Live-llm gera relatório completo opcional.

**Resultado esperado**  
Pipeline de eval repetível; base para gráficos de acurácia.

---

### E6-T3 — Baseline de regras fixas

**User story**  
Como **pesquisador**, quero comparar ReAct vs. if/else, para provar valor do agente.

**Técnico**

1. `evaluation/baseline/rule_agent.py`:
   - mesmo input (simulação);
   - regras: if sensor.status==warning → notify; if step_advanced → notify; etc.;
   - **sem** LLM.
2. Runner executa baseline nos mesmos cenários gold.
3. Relatório comparativo: ReAct vs baseline (acurácia, falsos positivos, latência, custo tokens).

**Critérios de aceite**

- [ ] Baseline roda nos 15 cenários.
- [ ] Tabela comparativa gerada automaticamente.

**Resultado esperado**  
Gráfico/tabela ReAct > baseline em cenários complexos (FP + manual + decisão).

---

### E6-T4 — Métricas e relatório final de experimentos

**User story**  
Como **autor do TCC**, quero CSV/JSON prontos para virar gráfico na monografia.

**Técnico**

Métricas mínimas:

| Métrica | Descrição |
|---------|-----------|
| `detection_rate` | % alertas esperados emitidos |
| `false_positive_rate` | notificações não esperadas |
| `fp_field_accuracy` | campos FP corretos / esperados |
| `tool_sequence_match` | ordem tools vs. gold |
| `cycles_to_resolution` | ciclos até cumprir expectativa |
| `token_cost` | tokens por cenário (live LLM) |
| `latency_p95` | tempo por ciclo |

Output: `output/evaluation/report_{timestamp}.json` + `summary.csv`.

**Critérios de aceite**

- [ ] Relatório gerado por comando único documentado.
- [ ] ≥ 90% cenários gold passando (meta G3).

**Resultado esperado**  
Pacote de resultados experimentais pronto para capítulo de Resultados.

---

**Resultado esperado do ÉPICO E6 (conjunto)**  
Validação científica completa — ReAct medido, comparado e reprodutível.

---

## ÉPICO E7 — Dashboard de demonstração (Web UI)

> **Objetivo:** interface visual para banca e operador simulado.

---

### E7-T1 — API backend (FastAPI)

**User story**  
Como **apresentador**, quero uma API que exponha estado da simulação e do agente, para alimentar dashboard.

**Técnico**

1. `dashboard/api.py` (FastAPI):
   - `GET /processes` — snapshot monitor_process;
   - `GET /processes/{id}/sensors`;
   - `GET /fp/{id}` — status FP;
   - `GET /agent/log` — últimas N ações (ring buffer);
   - `POST /sim/...` — proxy para sim_ctl;
   - WebSocket `/ws/events` — notifies e step_advanced em tempo real.
2. Agente escreve no ring buffer via hook em `core/agent.py` (não quebrar terminal UI).

**Critérios de aceite**

- [ ] API roda paralela a `main.py` ou integrada via thread.
- [ ] WebSocket entrega notify em < 1s após tool.

**Resultado esperado**  
Backend documentado (OpenAPI /docs) consumível pelo frontend.

---

### E7-T2 — Frontend operacional

**User story**  
Como **membro da banca**, quero ver planta, sensores e alertas visualmente, sem ler log de terminal.

**Técnico**

1. Stack sugerida: **Streamlit** (rápido) ou **React+Vite** (se quiser pontos frontend no TCC).
2. Telas mínimas:
   - **Visão planta**: cards CA01–CA10 (status, passo, overdue);
   - **Detalhe processo**: sensores com cores normal/warning/critical;
   - **FP**: campos preenchidos/pendentes;
   - **Agente**: timeline ReAct simplificada;
   - **Chat**: enviar mensagem ao agente (POST → event_queue).
3. Modo “demo”: botões para disparar perfis de anomalia.

**Critérios de aceite**

- [ ] Dashboard atualiza via WebSocket/polling.
- [ ] Operador responde `ask_user` pelo browser.
- [ ] Funciona Chrome/Edge local.

**Resultado esperado**  
Demo visual profissional — substitui terminal na apresentação.

---

### E7-T3 — Modo apresentação (kiosk)

**User story**  
Como **apresentador**, quero layout fullscreen sem distrações, para projeção.

**Técnico**

1. Rota `/presentation` — fontes grandes, só alertas + passo + 3 sensores críticos.
2. Toggle no UI; oculta controles de debug.

**Critérios de aceite**

- [ ] Legível a 3m de distância (projetor).
- [ ] Transição suave entre processos em alerta.

**Resultado esperado**  
Modo defesa pronto — um clique para apresentação.

---

**Resultado esperado do ÉPICO E7 (conjunto)**  
Demonstração visual completa, chat integrado, controle de simulação na UI.

---

## ÉPICO E8 — Observabilidade e auditoria

> **Objetivo:** rastreabilidade para análise pós-turno e capítulo de resultados.

---

### E8-T1 — Log estruturado JSONL

**User story**  
Como **pesquisador**, quero cada ciclo gravado em JSONL, para analisar offline.

**Técnico**

1. `output/logs/agent_{date}.jsonl` — uma linha por:
   - cycle_start, trigger, tool_call, tool_result, notify, ask_user, final_answer, errors, tokens, duration_ms.
2. Config `LOG_JSONL=true` em `config.py`.
3. Rotação diária automática.

**Critérios de aceite**

- [ ] 1 ciclo completo → ≥ 1 linha JSON válida por evento.
- [ ] Script `scripts/analyze_logs.py` gera estatísticas básicas.

**Resultado esperado**  
Dataset de execução do agente para gráficos e debugging.

---

### E8-T2 — Trace visual exportável

**User story**  
Como **autor**, quero exportar trace ReAct em HTML/PDF, para anexo da monografia.

**Técnico**

1. `scripts/export_trace.py --log output/logs/agent_2026-08-09.jsonl --cycle 5 --format html`.
2. Template com Trigger → Actions → Observations → Thought.

**Critérios de aceite**

- [ ] HTML auto-contido (sem deps externas).
- [ ] Exemplo anexado em `docs/examples/trace_CA02_warning.html`.

**Resultado esperado**  
Figura pronta para monografia ilustrando ciclo ReAct real.

---

### E8-T3 — Métricas de runtime (Prometheus-style opcional)

**User story**  
Como **desenvolvedor**, quero contadores de ciclos, erros e tool latency, para monitorar saúde.

**Técnico**

1. Contadores in-memory expostos em `GET /metrics` (texto simples) ou log a cada 10 ciclos.
2. Métricas: `agent_cycles_total`, `tool_errors_total`, `api_retries_total`.

**Critérios de aceite**

- [ ] Métricas incrementam corretamente em eval batch.

**Resultado esperado**  
Visibilidade operacional durante testes longos.

---

**Resultado esperado do ÉPICO E8 (conjunto)**  
Auditoria completa — cada decisão do agente rastreável e exportável.

---

## ÉPICO E9 — Confiabilidade do agente (prompt + guardrails)

> **Objetivo:** reduzir variabilidade do LLM e falhas conhecidas.

---

### E9-T1 — Guardrails pós-LLM

**User story**  
Como **operador**, quero que o sistema bloqueie ações perigosas (FP sem confirmação), mesmo se o LLM errar.

**Técnico**

1. `core/guardrails.py`:
   - interceptar `fill_fp_field` se `operator_confirmed != true` → rejeitar com mensagem clara;
   - interceptar `notify_user(level=critical)` sem `sensors()` prévio no ciclo → warning no log;
   - limitar max `ask_user` por ciclo (ex.: 3).
2. Integrar em `registry.dispatch` ou `agent.py` antes do dispatch.

**Critérios de aceite**

- [ ] LLM tentando fill sem confirmação → bloqueado 100% no teste.
- [ ] Guardrail logado no JSONL.

**Resultado esperado**  
Camada de segurança independente do prompt — argumento forte na defesa.

---

### E9-T2 — Refinar system prompt com exemplos few-shot

**User story**  
Como **desenvolvedor**, quero exemplos concretos de ciclos corretos no prompt, para aumentar aderência.

**Técnico**

1. Adicionar seção `## Exemplos de ciclos` em `system_prompt.py`:
   - ciclo normal (tudo OK);
   - ciclo alerta warning;
   - ciclo step_advanced + FP;
   - ciclo ask_user → fill_fp_field.
2. Medir delta na eval (E6) antes/depois — documentar no TCC.

**Critérios de aceite**

- [ ] Eval live-llm melhora ≥ 5 pp detection_rate OU documentar que não melhorou (resultado negativo válido).

**Resultado esperado**  
Prompt engineering evidenciado com A/B test na monografia.

---

### E9-T3 — Fallback quando LLM falha tool calling

**User story**  
Como **sistema**, quero recuperação automática quando o modelo responde texto em vez de tool_calls.

**Técnico**

1. Já existe `_parse_fallback_tool_calls` — expandir patterns e testes.
2. Se fallback falhar 2× consecutivas → ciclo default seguro:
   - `monitor_process` → `sensors` (active) → notify se warning/critical hardcoded.
3. Registrar `recovery_mode=true` no log.

**Critérios de aceite**

- [ ] Teste simula resposta sem tool_calls → recovery executa monitoramento básico.
- [ ] Agente não entra em loop infinito.

**Resultado esperado**  
Degradation graceful — operação mínima garantida.

---

**Resultado esperado do ÉPICO E9 (conjunto)**  
Agente mais previsível, seguro e mensurável após refinamento de prompt e guardrails.

---

## ÉPICO E10 — Testes automatizados e CI

> **Objetivo:** regressão contínua e credibilidade de engenharia.

---

### E10-T1 — Migrar testes para pytest

**User story**  
Como **desenvolvedor**, quero `pytest` com um comando, para validar tudo antes de commit.

**Técnico**

1. Estrutura:
   ```
   tests/
     unit/
     integration/
     evaluation/   # cenários gold com mock-llm
   ```
2. Migrar `test_*.py` da raiz → `tests/unit/`.
3. `pyproject.toml` ou `pytest.ini` com markers: `unit`, `integration`, `live_llm`.

**Critérios de aceite**

- [ ] `pytest -m unit` passa 100% offline.
- [ ] `live_llm` skipped por default sem API key.

**Resultado esperado**  
Suite pytest organizada e documentada no README.

---

### E10-T2 — CI GitHub Actions (ou equivalente)

**User story**  
Como **autor**, quero CI verde no repositório, para mostrar maturidade na banca.

**Técnico**

1. `.github/workflows/ci.yml`:
   - install deps;
   - pytest unit + integration (mock);
   - validate_its;
   - lint opcional (ruff).
2. Badge no README.

**Critérios de aceite**

- [ ] Push na main roda CI automaticamente.
- [ ] Falha se eval mock-llm < limiar configurado.

**Resultado esperado**  
Pipeline CI funcional — evidência de engenharia de software.

---

### E10-T3 — Testes de contrato das tools (schema stability)

**User story**  
Como **desenvolvedor**, quero garantir que schemas OpenAI das tools não quebrem silenciosamente.

**Técnico**

1. Snapshot tests dos JSON schemas em `tests/unit/test_tool_schemas.py`.
2. Validar round-trip: kwargs → pydantic → run (mock) → output schema.

**Critérios de aceite**

- [ ] 9 tools com snapshot aprovado.
- [ ] Breaking change exige update explícito do snapshot.

**Resultado esperado**  
Estabilidade de contrato LLM ↔ tools.

---

**Resultado esperado do ÉPICO E10 (conjunto)**  
Qualidade contínua — nenhuma refatoração quebra eval ou schemas sem alerta.

---

## ÉPICO E11 — Entrada por voz (opcional, diferencial)

> **Objetivo:** integrar STT já esboçado em `ask_voice.py` ao fluxo do operador.

---

### E11-T1 — Integrar transcrição ao ask_user

**User story**  
Como **operador em campo**, quero responder perguntas do agente por voz, para simular ambiente industrial.

**Técnico**

1. Flag `--voice` ou comando `/voice` grava áudio → `rag/transcribe.py` → texto → broker.
2. Dependência `faster-whisper` opcional em `requirements-voice.txt`.

**Critérios de aceite**

- [ ] Resposta transcrita chega ao agente como texto.
- [ ] Fallback para teclado se STT falhar.

**Resultado esperado**  
Demo diferenciada na defesa — interação multimodal documentada.

---

**Resultado esperado do ÉPICO E11 (conjunto)**  
Entrada por voz funcional como enhancement, não bloqueante do TCC.

---

## ÉPICO E12 — Documentação acadêmica (artefatos fora do código)

> **Objetivo:** material pronto para monografia, slides e defesa — não confundir com README técnico.

---

### E12-T1 — Documento de arquitetura

**User story**  
Como **autor**, quero diagramas e descrição de camadas, para capítulo de Metodologia/Implementação.

**Entregáveis**

1. `docs/ARCHITECTURE.md`:
   - diagrama de componentes (Mermaid);
   - fluxo ReAct;
   - fluxo simulação IT;
   - fluxo RAG;
   - fluxo FP human-in-the-loop.
2. Diagrama de sequência: ciclo autônomo típico.

**Resultado esperado**  
Figuras exportáveis (PNG/SVG) para Word/LaTeX.

---

### E12-T2 — Documento de metodologia experimental

**User story**  
Como **autor**, quero protocolo experimental reprodutível descrito passo a passo.

**Entregáveis**

1. `docs/METHODOLOGY.md`:
   - hipóteses (ex.: “ReAct supera baseline em cenários com FP+manual”);
   - variáveis independentes/dependentes;
   - cenários gold (referência E6);
   - procedimento de execução (`run_eval.py`);
   - ameaças à validade (LLM não determinístico, simulação vs. SCADA real).

**Resultado esperado**  
Seção Metodologia da monografia ~80% pronta em Markdown.

---

### E12-T3 — Capítulo de resultados (template)

**User story**  
Como **autor**, quero template com tabelas/gráficos alimentados pelos JSON de eval.

**Entregáveis**

1. `docs/RESULTS.md` — placeholders para:
   - tabela ReAct vs baseline;
   - gráfico detection_rate por cenário;
   - gráfico token_cost;
   - qualitativo: 2 traces exportados (E8-T2);
   - RAG hit@k (E5-T3).
2. Script opcional `scripts/results_to_latex.py`.

**Resultado esperado**  
Capítulo Resultados preenchível após rodar experimentos finais.

---

### E12-T4 — Roteiro de demonstração para banca

**User story**  
Como **apresentador**, quero roteiro minuto-a-minuto da demo ao vivo.

**Entregáveis**

1. `docs/DEMO_SCRIPT.md`:
   - setup prévio (API key, ingest, perfil);
   - 5–7 min: cenário normal;
   - 3 min: injetar anomalia CA02;
   - 3 min: preenchimento FP com confirmação;
   - 2 min: consulta manual + resposta com fonte;
   - 2 min: export FP PDF;
   - plano B se API falhar (mock-llm + trace gravado).

**Resultado esperado**  
Demo ensaiável com plano de contingência — confiança na defesa.

---

### E12-T5 — Limitações e trabalhos futuros

**User story**  
Como **banca**, quero honestidade sobre limites do trabalho.

**Entregáveis**

1. `docs/LIMITATIONS.md`:
   - simulação vs. integração SCADA/MES real;
   - dependência DeepSeek API;
   - variabilidade LLM;
   - corpus parcial / idioma;
   - escopo 10 processos simulados.
2. Trabalhos futuros: OPC-UA, fine-tuning, modelo local, digital twin.

**Resultado esperado**  
Seção Conclusão/Limitações madura — evita perguntas desarmantes.

---

**Resultado esperado do ÉPICO E12 (conjunto)**  
Pacote acadêmico completo paralelo ao código — monografia e defesa aceleradas.

---

## ÉPICO E13 — Hardening final e checklist de entrega

> **Objetivo:** fechar G1–G10 e preparar repositório para entrega TCC.

---

### E13-T1 — README de entrega unificado

**Técnico**

1. Atualizar `README.md` com:
   - quick start 5 min;
   - links para TCC_SPEC.md, ARCHITECTURE, DEMO_SCRIPT;
   - tabela de comandos (main, eval, ingest, dashboard);
   - requisitos mínimos de hardware (GPU opcional embeddings).

**Resultado esperado**  
Qualquer avaliador roda o projeto seguindo só o README.

---

### E13-T2 — Checklist G1–G10 automatizado

**Técnico**

1. `scripts/tcc_readiness_check.py` verifica:
   - [ ] 10 processos configurados;
   - [ ] eval mock ≥ 90%;
   - [ ] corpus manifest presente;
   - [ ] pytest unit green;
   - [ ] dashboard responde /health;
   - [ ] logs JSONL gerados;
   - [ ] docs/ completo.

**Resultado esperado**  
Comando único `python scripts/tcc_readiness_check.py` → relatório pass/fail.

---

### E13-T3 — Congelamento de versão e tag de entrega

**Técnico**

1. Tag git `tcc-v1.0.0` após readiness 100%.
2. `CHANGELOG.md` com features por épico.
3. Export zip offline: código + corpus + traces exemplo + resultados eval.

**Resultado esperado**  
Artefato de entrega congelado citável na monografia (“implementação versão tcc-v1.0.0”).

---

**Resultado esperado do ÉPICO E13 (conjunto)**  
Projeto fechado, verificável e entregável — **TCC 100%**.

---

## 4. Mapa de dependências entre épicos

```
E1 Simulação unificada
 ├── E2 CA01–CA10
 ├── E4 FP inteligente
 ├── E6 Avaliação científica
 └── E7 Dashboard

E3 Memória ──► E6, E7, E9

E5 RAG ──► E6 (queries manuais), E12

E6 Avaliação ──► E12 Resultados, E13 Readiness

E8 Observabilidade ──► E6, E12

E9 Guardrails ──► E6 (melhora metrics)

E10 CI ──► E13

E11 Voz (opcional, paralelo)

E12 Docs (paralelo, sincronizar após E6)

E13 Entrega (último)
```

**Ordem sugerida de execução (não é sprint — é sequência lógica):**

1. E1 → E2 → E3  
2. E4 → E5 (paralelo possível)  
3. E6 → E9  
4. E8 → E10  
5. E7  
6. E12 → E13  
7. E11 se sobrar capacidade  

---

## 5. Matriz de rastreabilidade — lacuna → task

| Lacuna identificada | Task(s) |
|---------------------|---------|
| Sensores desacoplados do IT | E1-T1, E1-T2 |
| Gatilhos IT não simulados | E1-T3, E1-T4 |
| Só 3 processos ativos | E2-T1, E2-T2 |
| Sem métricas acadêmicas | E6-T1…T4, E4-T4 |
| RAG não reprodutível | E5-T1, E5-T2, E5-T3 |
| Reset de histórico a cada ciclo | E3-T2 |
| Alertas duplicados | E3-T1 |
| FP sempre manual | E4-T1, E4-T2 |
| Sem dashboard | E7-T1…T3 |
| Sem logs exportáveis | E8-T1, E8-T2 |
| LLM imprevisível | E9-T1…T3 |
| Testes ad hoc | E10-T1…T3 |
| Monografia sem material | E12-T1…T5 |
| Entrega não formalizada | E13-T1…T3 |

---

## 6. Glossário

| Termo | Significado |
|-------|-------------|
| **IT** | Instrução de Trabalho — roteiro operacional detalhado (JSON v2.0) |
| **FP** | Folha de Processo — formulário de registro do turno |
| **RT / PDS** | Roteiro de Processo / Painel de Dados de Sensores |
| **CAxx** | Código do processo (CA01 = Recebimento ROM, CA02 = Britagem, …) |
| **ReAct** | Padrão Reasoning + Acting via tool calling |
| **Cenário gold** | Perfil simulado + expectativas formais de comportamento |
| **Baseline** | Agente de regras fixas sem LLM, para comparação |
| **Turno** | Período operacional simulado; reset ao export_fp |
| **Human-in-the-loop** | Operador confirma antes de gravar FP |

---

## 7. Referências internas do repositório

| Artefato | Caminho |
|----------|---------|
| Loop agente | `core/agent.py` |
| System prompt | `core/prompts/system_prompt.py` |
| Scenario engine | `tools/tool1_monitor_process/scenario_engine.py` |
| ITs runtime | `CENARIOS_0_10/IT_CAxx.json` |
| FP store | `tools/tool6_full_FP/fp_store.py` |
| RAG query | `rag/query.py` |
| Config global | `config.py` |
| Testes atuais | `test_*.py` (migrar para `tests/`) |

---

*Documento gerado como backlog técnico-acadêmico do projeto Agent ReAct. Versão: 1.0.*
