# Agent ReAct — Monitoramento de Processos Industriais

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

```bash
python scripts/ingest.py --docs data/processo_ouro --reset
```

## Como rodar

```bash
cd agent_react
python main.py
```

O agente inicia imediatamente um ciclo de análise e repete automaticamente a cada 60 segundos. Para forçar um ciclo ou enviar uma pergunta, basta digitar no terminal a qualquer momento.

## O que acontece ao iniciar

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
  .env.example                    # DeepSeek + Chroma
  core/
    agent.py                      # loop ReAct principal
    reasoning.py                  # chamada ao DeepSeek e interpretação de tool_calls
    state.py                      # histórico de mensagens
    prompts/
      system_prompt.py            # prompt de sistema do agente
  tools/
    base.py                       # BaseTool (contrato comum)
    registry.py                   # ToolRegistry (despacho de chamadas)
    tool1_monitor_process/        # consulta estado dos processos
    tool2_sensors/                # leitura de sensores
    tool3_manual_rag/             # consulta ao manual via RAG (Chroma + DeepSeek)
    tool4_user_io/                # notificações e perguntas ao operador
  rag/                            # pipeline RAG (ingest, query, embeddings)
  scripts/
    ingest.py                     # indexação offline de documentos
    ask.py                        # teste manual do RAG
  data/
    processo_ouro/                # documentos RT/FP/PDS para ingestão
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

Edite `config.py` para ajustar intervalo e verbose:

| Variável | Padrão | Descrição |
|---|---|---|
| `DEEPSEEK_MODEL` | `deepseek-reasoner` | Modelo DeepSeek a usar |
| `TIMER_INTERVAL_SECONDS` | `60` | Intervalo entre ciclos autônomos |
| `VERBOSE` | `True` | Exibe Thought/Action/Observation |

## Simulando cenários

Os dados de processo e sensores são editáveis:

- **Processos**: `tools/tool1_monitor_process/mock_data.json`
- **Sensores**: `tools/tool2_sensors/mock_data.json`

Altere os valores de `status` (`"normal"`, `"warning"`, `"critical"`) ou os `value` dos sensores para simular diferentes situações e observar o comportamento do agente.

## Tool 3 — consult_manual (RAG)

O agente invoca `consult_manual` com `process_id` e `query` em texto quando precisa de contexto do manual técnico. A tool chama `rag.query.ask()` internamente (retrieval no Chroma + geração via DeepSeek API).

Teste isolado do RAG:

```bash
python scripts/ask.py "Descreva o procedimento CA01" --show-sources
```
