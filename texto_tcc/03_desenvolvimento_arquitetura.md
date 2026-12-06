# 3 Desenvolvimento e Arquitetura da Solução

Este capítulo descreve o artefato desenvolvido: um agente autônomo baseado no padrão ReAct que monitora os processos de uma planta simulada de beneficiamento de ouro, acompanha a execução das Instruções de Trabalho, interage com o operador e registra a Folha de Processo com confirmação humana. A descrição segue do geral para o específico. Primeiro são apresentados os requisitos e a pilha tecnológica (Seções 3.1 e 3.2), depois a arquitetura em camadas (Seção 3.3) e, em seguida, cada componente em profundidade (Seções 3.4 a 3.12). A Seção 3.13 trata da garantia de qualidade, e a Seção 3.14 resume as decisões de engenharia do capítulo.

Os princípios que orientam a arquitetura foram derivados da pesquisa apresentada no Capítulo 2 e podem ser resumidos em quatro regras:

1. **O modelo de linguagem orquestra, mas não é fonte de fatos.** Toda informação sobre a planta (estado dos processos, leituras de sensores, passo corrente da IT, campos da FP) é obtida por ferramentas determinísticas.
2. **A Instrução de Trabalho é o roteiro de execução.** O avanço de passos, os sensores esperados e os campos obrigatórios da FP são determinados por um motor de simulação que executa a IT, e não pelo modelo.
3. **Registros oficiais exigem confirmação humana, imposta pelo código.** A gravação de campos da FP é recusada pela própria camada de persistência se não houver confirmação do operador (a verificação é feita pelo indicador `operator_confirmed`, informado pelo modelo; ver a limitação correspondente na Seção 5.3).
4. **Tudo é rastreável.** Cada ciclo, chamada de ferramenta, resultado e notificação é registrado de forma estruturada.

---

## 3.1 Visão geral e requisitos

O sistema atua como um supervisor digital do turno. A cada intervalo de tempo, ou quando o operador envia uma mensagem, o agente consulta o estado da planta, investiga os processos que exigem atenção, notifica o operador sobre desvios e transições de etapa, propõe o preenchimento de campos da FP e aguarda confirmação antes de gravá-los. Ao final do turno, a FP é exportada em JSON e PDF.

A planta simulada é composta por dez processos da rota de beneficiamento de ouro, identificados de CA01 a CA10 (Quadro 3). Cada processo possui uma IT própria em formato JSON, com sequências de passos, gatilhos de transição, sensores, verificações e campos da FP. O acervo completo reúne cerca de 180 passos.

**Quadro 3 – Processos da planta simulada**

| Código | Processo |
|---|---|
| CA01 | Recebimento de ROM na planta |
| CA02 | Britagem primária |
| CA03 | Britagem secundária e terciária |
| CA04 | Moagem (moinho SAG e de bolas) |
| CA05 | Classificação por hidrociclones |
| CA06 | Concentração gravimétrica (Knelson/Falcon) |
| CA07 | Flotação de sulfetos |
| CA08 | Lixiviação CIL (cianetação) |
| CA09 | Eluição, lavagem ácida e eletrodeposição |
| CA10 | Fusão e refino (produção de doré) |

Fonte: elaborado pelo autor a partir das Instruções de Trabalho `IT_CA01.json` a `IT_CA10.json`.

> [COMPLEMENTAR: indique a origem das ITs (elaboradas pelo autor com base em literatura técnica, adaptadas de documentos de uma planta real, validadas por especialista etc.). Essa informação é importante para a banca avaliar o realismo da simulação.]

### 3.1.1 Requisitos funcionais

| Id | Requisito |
|---|---|
| RF01 | Executar ciclos de monitoramento autônomos em intervalo configurável (padrão de 60 s) e ciclos sob demanda a partir de mensagens do operador. |
| RF02 | Consultar o estado de todos os processos, incluindo passo corrente da IT, tempo decorrido, sensores esperados e indicação de necessidade de atenção. |
| RF03 | Ler sensores apenas dos processos que exigem atenção e compará-los com os limites do passo corrente. |
| RF04 | Notificar o operador em três níveis de severidade (informativo, aviso e crítico) sobre desvios de sensor, transições de passo, atraso de etapa e passagem entre processos. |
| RF05 | Não repetir, no mesmo turno, alertas já notificados no mesmo nível de severidade. |
| RF06 | Propor valores para campos da FP (a partir de sensores ou do contexto do passo) e gravá-los somente após confirmação do operador. |
| RF07 | Registrar múltiplas linhas na seção de controle de caminhões da FP, uma por evento de chegada de veículo. |
| RF08 | Consultar a documentação técnica dos processos e citar a fonte (arquivo e passo) na resposta. |
| RF09 | Registrar a decisão do operador sobre avisos de sensor em aberto (resolvido ou seguir mesmo assim), sem que o agente tome essa decisão sozinho. |
| RF10 | Exportar a FP do turno em JSON e PDF. |
| RF11 | Oferecer interface de terminal (modo operador e modo programador) e painel web espelhando o estado da planta. |
| RF12 | Permitir que o apresentador injete desvios e eventos na simulação sem reiniciar o sistema. |

### 3.1.2 Requisitos não funcionais

| Id | Requisito |
|---|---|
| RNF01 | **Rastreabilidade:** cada ciclo e cada chamada de ferramenta devem ser registrados em formato estruturado e exportável. |
| RNF02 | **Reprodutibilidade:** o comportamento da planta deve ser determinístico dado o mesmo perfil de simulação, e a avaliação deve rodar sem acesso ao LLM. |
| RNF03 | **Robustez:** falhas da API do LLM ou de ferramentas não podem interromper o monitoramento; o ciclo deve ser encerrado de forma controlada e retomado no próximo evento. |
| RNF04 | **Estabilidade de contrato:** alterações nos esquemas das ferramentas devem ser detectadas automaticamente. |
| RNF05 | **Idioma:** toda interação com o operador deve ocorrer em português. |
| RNF06 | **Segurança operacional:** o agente não atua sobre equipamentos; limita-se a monitorar, notificar, perguntar e registrar. |

---

## 3.2 Pilha tecnológica e justificativas

**Quadro 4 – Tecnologias adotadas**

| Camada | Tecnologia | Justificativa |
|---|---|---|
| Linguagem | Python 3.10+ | Ecossistema maduro para LLMs, RAG e APIs web; tipagem opcional com anotações. |
| Modelo de raciocínio do agente | DeepSeek `deepseek-reasoner` (modelo de raciocínio da DeepSeek \cite{guo2025deepseekr1}, servido pela API como `deepseek-flash` na avaliação do Capítulo 4) | Modelo de raciocínio com *function calling* compatível com o protocolo da OpenAI \cite{deepseek2026api} e custo por *token* reduzido. |
| Modelo de geração do RAG | DeepSeek `deepseek-chat` | Respostas curtas e rápidas a partir dos trechos recuperados, sem necessidade de raciocínio extenso. |
| Cliente de API | SDK `openai` para Python | A API DeepSeek adota o mesmo protocolo, o que reduz o acoplamento ao provedor. |
| Contratos das ferramentas | Pydantic | Validação de entrada e saída e geração automática do JSON Schema enviado ao modelo. |
| Pipeline de RAG | LlamaIndex \cite{liu2022llamaindex} | Abstrações de indexação, recuperação e síntese com integração nativa a bases vetoriais. |
| Base vetorial | Chroma \cite{chroma2026} | Execução local e persistência em disco, sem necessidade de servidor dedicado. |
| *Embeddings* | BAAI/bge-m3 \cite{chen2024bgem3} | Multilíngue, com suporte ao português e a entradas longas. |
| Interface de terminal | Rich | Painéis e cores que diferenciam o modo operador do modo programador. |
| Painel web | FastAPI \cite{fastapi2026} e HTML estático | API assíncrona com documentação OpenAPI automática; o painel dispensa *framework* de *front-end*. |
| Exportação da FP | fpdf2 | Geração de PDF em Python puro, sem dependências nativas, para arquivamento do turno. |
| Testes e integração contínua | pytest e GitHub Actions | Execução automatizada a cada envio ao repositório. |

Fonte: elaborado pelo autor.

---

## 3.3 Arquitetura em camadas

A solução é organizada em seis camadas com responsabilidades separadas (Quadro 5 e Figura 1). A regra estrutural mais importante é que **só existe uma planta** e **só existe um canal de entrada humana**. O motor de simulação é instanciado uma única vez (padrão *singleton*) e é a única fonte de verdade sobre o estado operacional. O terminal e o painel web alimentam o mesmo intermediador de entrada, o que garante que uma confirmação dada pelo navegador tenha exatamente o mesmo efeito que a dada pelo teclado.

**Quadro 5 – Camadas da arquitetura**

| Camada | Módulos | Responsabilidade |
|---|---|---|
| Interface | `core/ui/`, `dashboard/` | Exibir notificações e perguntas ao operador; exibir o log ReAct no modo programador; espelhar a planta no navegador. |
| Agente | `core/agent.py`, `core/reasoning.py`, `core/state.py`, `core/turn_memory.py` | Executar o ciclo ReAct, manter o histórico de mensagens e a memória do turno. |
| Ferramentas | `tools/` | Dez funções expostas ao modelo com contrato tipado; única via pela qual o agente lê ou altera o sistema. |
| Mundo simulado | `simulation/` | Executar as ITs, gerar leituras de sensores coerentes com o passo corrente, avaliar gatilhos e aplicar comandos de simulação. |
| Folha de Processo | `tools/tool6_full_FP/` | Armazenar campos da FP, determinar quais estão pendentes e exigir confirmação para gravar. |
| Conhecimento | `rag/` | Converter as ITs em fragmentos por passo, indexá-los e responder consultas com citação. |

Fonte: elaborado pelo autor.

```mermaid
flowchart TB
  subgraph ui [Interface]
    terminal[Terminal Rich: operador e programador]
    dash[Painel web FastAPI]
  end
  broker[UserInputBroker]
  timer[Timer de 60 s]
  queue[Fila de eventos]
  subgraph agentLayer [Agente]
    loop[Loop ReAct]
    llm[DeepSeek reasoner]
    mem[TurnMemory]
    log[AgentLog JSONL]
  end
  subgraph toolsLayer [Ferramentas]
    tMon[monitor_process]
    tSen[sensors]
    tMan[consult_manual]
    tIO[notify_user e ask_user]
    tTime[get_current_time]
    tFp[get_fp_status, fill_fp_field, export_fp]
    tAck[acknowledge_warning]
  end
  subgraph world [Mundo simulado e dados]
    sim[SimulationEngine]
    fp[FpStore]
    rag[RAG: flatten + Chroma]
  end
  terminal --> broker
  dash -->|"POST resposta, chat, /sim"| broker
  dash -->|"GET somente leitura"| sim
  dash -->|"GET somente leitura"| fp
  broker --> queue
  timer --> queue
  queue --> loop
  loop <--> llm
  loop --> mem
  loop --> log
  loop --> toolsLayer
  tMon --> sim
  tSen --> sim
  tAck --> sim
  tTime --> sim
  tMan --> rag
  tFp --> fp
  tFp --> sim
  tIO --> terminal
  tIO --> mem
```

**Figura 1 – Diagrama de componentes da solução.** Fonte: elaborado pelo autor.

O painel web tem uma fronteira deliberadamente restrita: as rotas de leitura (`GET`) apenas consultam a planta, a FP e o log, e as rotas de escrita (`POST`) se limitam a entradas humanas, como respostas, mensagens e comandos de simulação, encaminhadas ao mesmo intermediador usado pelo terminal. O painel não constitui um segundo motor de planta e não toma decisões.

---

## 3.4 Ciclo ReAct

### 3.4.1 Disparo por eventos

O ponto de entrada (`main.py`) inicia três *threads*: um temporizador que insere o evento `tick` na fila imediatamente e depois a cada 60 segundos; um leitor da entrada padrão que encaminha cada linha digitada ao intermediador de entrada (`UserInputBroker`); e, opcionalmente, o servidor do painel web. O intermediador classifica cada entrada. Mensagens de conversa vão para a fila de eventos do agente. Comandos prefixados por `/sim` são aplicados diretamente à simulação, sem passar pelo modelo. Respostas `s` ou `n` são entregues à pergunta pendente do agente.

O laço principal (`core/agent.py`) consome a fila de forma bloqueante e, para cada evento, executa um ciclo ReAct completo. No caso de um `tick`, a mensagem de disparo instrui o agente a verificar processos, sensores, horário, campos pendentes da FP e transições de passo, e inclui um resumo da memória do turno (Seção 3.9). No caso de uma mensagem do operador, o texto é repassado integralmente.

### 3.4.2 Passos de raciocínio e ação

Dentro de um ciclo, o agente executa até 16 passos (`MAX_REACT_STEPS`). Em cada passo, o histórico de mensagens é enviado ao modelo junto com a lista de ferramentas em formato JSON Schema. O modelo responde de uma de duas formas: com uma ou mais chamadas de ferramenta (`tool_calls`), que são executadas pelo registro de ferramentas e cujos resultados são anexados ao histórico como observações; ou com texto sem chamadas, interpretado como conclusão do ciclo. A temperatura de amostragem é fixada em 0,1 para reduzir a variabilidade entre execuções.

```mermaid
sequenceDiagram
  participant Q as Fila de eventos
  participant A as Loop ReAct
  participant M as DeepSeek
  participant R as ToolRegistry
  participant T as Ferramenta
  Q->>A: tick ou mensagem do operador
  A->>A: reset_cycle e trigger com memória do turno
  loop até 16 passos
    A->>M: histórico e esquemas das ferramentas
    alt modelo solicita ferramentas
      M-->>A: tool_calls
      A->>R: dispatch(nome, argumentos)
      R->>T: validação Pydantic e execução
      T-->>R: saída tipada
      R-->>A: observação em JSON
      A->>A: anexa observação ao histórico
    else modelo conclui
      M-->>A: texto final
      A->>A: registra resposta e encerra ciclo
    end
  end
```

**Figura 2 – Sequência de um ciclo ReAct.** Fonte: elaborado pelo autor.

O *prompt* de sistema (`core/prompts/system_prompt.py`) define o papel do agente, descreve as ferramentas e estabelece um ciclo operacional recomendado:

1. chamar `monitor_process` para obter o estado da planta;
2. chamar `sensors` somente para o processo ativo com `needs_attention=true`;
3. chamar `get_current_time` quando o passo tiver gatilho de horário fixo ou houver janela de turno;
4. chamar `get_fp_status` nos processos em atenção e tratar apenas os campos acionáveis;
5. propor cada campo com `ask_user`, gravar com `fill_fp_field` após a confirmação e informar o que foi gravado com `notify_user`;
6. chamar `export_fp` na passagem ou no encerramento do turno.

O *prompt* também reúne 22 regras de comportamento, entre elas: nunca inventar valores de sensores ou procedimentos; responder sempre em português; repetir a citação da fonte ao usar o manual; não repetir alertas já notificados; e usar exclusivamente o mecanismo nativo de *function calling*. Quando o índice vetorial está disponível, o *prompt* é complementado dinamicamente com o catálogo de documentos indexados.

### 3.4.3 Histórico entre ciclos

Reenviar todo o histórico a cada ciclo tornaria o contexto crescente e caro, e reter as observações antigas da planta induziria o modelo a raciocinar sobre estados desatualizados. Por outro lado, descartar tudo faria o agente esquecer respostas recentes do operador. A solução adotada (`AgentState.reset_cycle`) é uma retenção seletiva: no início de cada ciclo, são preservados o *prompt* de sistema, as mensagens do operador e os pares de chamada e resultado das ferramentas `ask_user` e `fill_fp_field`. Os disparos de `tick` e as observações da planta são descartados. O histórico persistente é limitado às oito mensagens mais recentes (`CYCLE_HISTORY_KEEP`), e o corte é feito de modo a nunca deixar uma chamada de ferramenta sem o respectivo resultado, condição que a API rejeitaria.

---

## 3.5 Catálogo de ferramentas

Todas as ferramentas herdam de uma classe base comum (`tools/base.py`), que define nome, descrição, esquema de entrada (modelo Pydantic) e método de execução. O registro de ferramentas (`tools/registry.py`) converte essas definições no formato de funções da API, valida os argumentos recebidos do modelo e serializa a saída em JSON. As descrições apresentadas ao modelo ficam em arquivos `prompt.py` separados, o que permite ajustar a redação sem alterar a lógica.

**Quadro 6 – Ferramentas disponíveis ao agente**

| Ferramenta | Entrada principal | Saída principal | Papel no ciclo |
|---|---|---|---|
| `monitor_process` | `process_id` opcional | Lista de processos com status, passo corrente, tempo decorrido, sensores esperados, campos da FP do passo, `needs_attention`, `step_advanced` e informações de passagem | Primeira chamada de todo ciclo; executa o avanço da simulação. |
| `sensors` | `process_id` | Leituras com valor, unidade, faixa esperada e status (normal, aviso ou crítico) | Investigação do processo em atenção. |
| `consult_manual` | `process_id`, `query` | Resposta, trechos recuperados e citação (`IT_CAxx.json · passo`) | Contexto documental sob demanda. |
| `notify_user` | `message`, `level`, `process_id`, `sensor_id`, `kind`, passos anterior e atual | `action`: `notified` ou `suppressed` | Comunicação com o operador, com supressão de repetições. |
| `ask_user` | `question` e, para a FP, seção, campo, valor proposto e origem | `action`: `answered` ou `skipped`; resposta do operador | Pergunta com espera pela resposta humana. |
| `get_current_time` | – | Data e hora no mesmo relógio da simulação | Avaliação de gatilhos de horário fixo e de janelas de turno. |
| `get_fp_status` | `process_id` | Campos preenchidos, pendentes e **acionáveis**, com valor proposto e origem; próxima linha da seção de caminhões | Seleção do que deve ser proposto ao operador agora. |
| `fill_fp_field` | `process_id`, seção, campo, valor, `operator_confirmed`, `row_id` | Campo gravado e origem do valor (sensor ou operador) | Gravação na FP, recusada sem confirmação. |
| `export_fp` | `process_id` | Caminhos dos arquivos JSON e PDF gerados | Encerramento do turno. |
| `acknowledge_warning` | `process_id`, `sensor_id`, `action` (`resolve` ou `bypass`), observação | Registro da decisão | Registro da decisão do operador sobre um aviso em aberto. |

Fonte: elaborado pelo autor.

Dois aspectos de projeto merecem destaque. O primeiro é que as saídas das ferramentas já trazem informação **pré-interpretada** pelo código determinístico, como `needs_attention`, `step_advanced`, `actionable_fields` e `proposed_value`. Isso reduz o raciocínio exigido do modelo e, consequentemente, a chance de erro. O segundo é que a ferramenta `acknowledge_warning` apenas registra uma decisão já tomada pelo operador; o *prompt* proíbe o agente de escolher entre `resolve` e `bypass` por conta própria.

---

## 3.6 Motor de simulação guiado pela Instrução de Trabalho

### 3.6.1 A IT como roteiro executável

Cada arquivo `IT_CAxx.json` descreve o processo em sequências de passos. Cada passo contém identificador (por exemplo, `A.2`), nome, duração típica, gatilho de transição, sensores com papel, variável e limiar, verificações esperadas, ações do operador e campos da FP com o tipo de preenchimento. Os tipos de gatilho presentes no acervo são: tempo decorrido (`elapsed_time`), horário fixo (`fixed_time`), alerta de sensor (`sensor_alert`), evento de veículo (`vehicle_event`) e conclusão de etapa (`step_completion`). Os tipos de preenchimento de campo são: manual, validado automaticamente a partir de sensor (`auto_validated`), caixa de verificação (`checkbox`) e condicional (`conditional`).

> [COMPLEMENTAR: inclua aqui um trecho curto de um passo real de `IT_CA01.json` como figura ou listagem, para que a banca visualize a estrutura do documento.]

O `SimulationEngine` (`simulation/engine.py`) encapsula o `ScenarioEngine`, responsável pelo tempo e pela progressão de passos, um repositório de sensores, uma fila de eventos, uma fila de comandos de simulação e um motor de gatilhos. Cada chamada de `monitor_process` executa `tick_all()`, que realiza, em ordem:

1. aplicação dos comandos de simulação pendentes (por exemplo, forçar um sensor em aviso);
2. sincronização das leituras de sensores com o passo corrente;
3. avanço do tempo simulado do processo ativo, exceto se houver aviso em aberto que retenha o passo;
4. atualização do estado de passagem entre processos;
5. nova sincronização de sensores e avaliação dos gatilhos de evento.

```mermaid
flowchart TD
  mp[monitor_process] --> tick[SimulationEngine.tick_all]
  tick --> cmds[Aplica comandos /sim pendentes]
  cmds --> sync1[Sincroniza sensores com o passo]
  sync1 --> held{Aviso em aberto no processo ativo?}
  held -->|sim| hold[Passo retido; cronômetro segue]
  held -->|não| adv[ScenarioEngine.tick: avança tempo simulado]
  adv --> typical{Tempo atingiu a duração típica?}
  typical -->|sim| next[Promove passo e marca step_advanced]
  typical -->|não| stay[Mantém passo]
  hold --> handoff[Atualiza passagem entre processos]
  next --> handoff
  stay --> handoff
  handoff --> sync2[Sincroniza sensores e avalia gatilhos]
  sync2 --> out[get_monitor_output]
```

**Figura 3 – Fluxo de avanço da simulação a cada chamada de `monitor_process`.** Fonte: elaborado pelo autor.

O tempo simulado é acelerado por um fator configurável (`SCENARIO_TIME_SCALE`, padrão 12): um minuto real corresponde a doze minutos de cenário. Com isso, um passo de duração típica de 12 minutos avança em cerca de um minuto de demonstração.

### 3.6.2 Sensores derivados do passo

As leituras expostas pela ferramenta `sensors` são compostas pelos sensores declarados no passo corrente da IT e pelos sensores ambientes do processo, equivalentes aos que ficam permanentemente em um painel SCADA. As faixas numéricas são extraídas dos limiares textuais da IT (por exemplo, "0-65 °C" ou ">= 4 h") por um analisador dedicado (`simulation/threshold_parser.py`) ou, na ausência deles, de valores padrão definidos em `simulation/bootstrap/sensor_defaults.json`. Perfis em YAML (`simulation/profiles/`) permitem forçar desvios de forma declarativa, sem alterar código. O perfil de demonstração do britador primário, por exemplo, coloca a temperatura do mancal (`SEN-BRT-02`) em 71 °C, acima do limite de 65 °C, o que gera um aviso.

### 3.6.3 Cadeia sequencial de processos

A planta opera como uma cadeia sequencial: apenas um processo tem status `active` e avança no roteiro; os demais aguardam em `queued`, com relógio parado, ou já estão em `finished`. Quando o processo ativo conclui o roteiro, o motor sinaliza uma única vez a condição `handoff_ready`, e o agente notifica o operador de que o próximo processo pode ser iniciado. A liberação do próximo processo, entretanto, é feita pelo operador por um botão no painel web, e não pelo agente. Essa escolha mantém sob controle humano uma decisão com efeito operacional relevante.

### 3.6.4 Retenção de passo por aviso em aberto

Quando um sensor do processo ativo entra em aviso (`warning`), o aviso fica em aberto e o passo é retido: o cronômetro continua contando, mas o processo não avança para o passo seguinte. O agente deve notificar o operador e perguntar se o desvio foi resolvido ou se a operação deve seguir mesmo assim. Somente após a resposta ele registra a decisão com `acknowledge_warning` (`resolve` ou `bypass`). Um aviso com decisão `bypass` não volta a ser perguntado. Condições críticas (`critical`) são notificadas imediatamente e não retêm o passo, pois a resposta a elas cabe aos sistemas de proteção e ao operador, e não ao roteiro.

```mermaid
stateDiagram-v2
  [*] --> normal
  normal --> aviso_aberto: sensor cruza limite de aviso
  aviso_aberto --> aviso_aberto: passo retido, agente notifica e pergunta
  aviso_aberto --> normal: operador responde resolvido, action resolve
  aviso_aberto --> aviso_ignorado: operador decide seguir, action bypass
  aviso_ignorado --> normal: sensor volta à faixa
  normal --> critico: sensor cruza limite crítico
  critico --> normal: sensor volta à faixa
```

**Figura 4 – Estados de um sensor e efeito sobre a progressão do passo.** Fonte: elaborado pelo autor.

### 3.6.5 Controle da simulação

Para demonstrações e testes, o apresentador pode alterar a simulação em tempo de execução por comandos `/sim` no terminal, por um *script* independente (`scripts/sim_ctl.py`) ou pelo painel web. Os comandos permitem consultar o estado, forçar o valor e o status de um sensor, disparar eventos (por exemplo, a chegada de um caminhão), avançar o tempo de um processo e reiniciar a memória do turno. Todos os comandos são enfileirados e aplicados no início do próximo `tick_all()`, o que preserva a ordem e evita condições de corrida com o ciclo do agente.

---

## 3.7 RAG sobre as Instruções de Trabalho

### 3.7.1 Fragmentação determinística por passo

A estratégia de fragmentação segue a estrutura do documento. O módulo `rag/it_flatten.py` percorre cada IT e gera exatamente **um fragmento de texto por passo**, contendo o código e o nome do processo, a sequência, o passo, o gatilho, os sensores com papel e limiar, as ações do operador, as verificações e os campos da FP. Cada fragmento carrega metadados de procedimento, passo, nome do arquivo e tipo de documento. Essa decisão garante que os limites operacionais de um passo nunca sejam separados da sua descrição, problema recorrente na fragmentação por tamanho fixo \cite{lin2026soprag, walker2025raguard}.

### 3.7.2 Indexação, consulta e citação

A ingestão (`scripts/ingest.py`) vetoriza os fragmentos com o modelo BGE-M3 e os persiste no Chroma. Um manifesto versionado (`data/CORPUS_MANIFEST.json`) registra o *hash* SHA-256 de cada IT, o que permite verificar se o índice corresponde ao acervo atual. Documentos em PDF, quando presentes na pasta de dados, são indexados como enriquecimento, mas não são necessários para o funcionamento.

A ferramenta `consult_manual` recebe o processo e a pergunta e restringe a busca, por filtro de metadados, ao procedimento correspondente. Quando o código do procedimento não é explícito, o escopo é identificado por expressão regular na pergunta ou, em último caso, pelo próprio modelo a partir do catálogo de procedimentos indexados. Em seguida, a ferramenta recupera os fragmentos mais similares e produz uma resposta curta com o modelo `deepseek-chat`. A observação devolvida ao agente contém a resposta, os trechos recuperados e uma **citação** no formato `IT_CA01.json · A.2`. O *prompt* do agente exige que essa citação seja repetida na fala ao operador.

```mermaid
flowchart LR
  it[IT_CAxx.json] --> flat[flatten_step: 1 fragmento por passo]
  flat --> emb[BGE-M3]
  emb --> chroma[(Chroma)]
  manifest[CORPUS_MANIFEST.json] -.->|verificação SHA-256| it
  q[consult_manual: processo e pergunta] --> ret[Recuperação filtrada por procedimento]
  chroma --> ret
  ret --> gen[deepseek-chat]
  gen --> obs[Resposta, trechos e citação]
```

**Figura 5 – Pipeline de indexação e consulta da documentação.** Fonte: elaborado pelo autor.

Vale distinguir os dois usos que a IT tem no sistema. Como **roteiro**, ela é lida pelo motor de simulação e determina o estado corrente, informação que chega ao agente por `monitor_process`. Como **acervo documental**, ela é consultada por `consult_manual` para responder perguntas contextuais, como "quais sensores são verificados no passo A.2?". O *prompt* deixa explícito que o estado em tempo real vem sempre do monitoramento, e nunca da consulta ao manual.

---

## 3.8 Folha de Processo com humano no loop

### 3.8.1 Campos acionáveis

A FP de cada processo é mantida pelo `FpStore`, independente das demais. A ferramenta `get_fp_status` devolve, além dos campos preenchidos e pendentes, a lista de **campos acionáveis**: o subconjunto que deve ser apresentado ao operador naquele momento. São acionáveis os campos validados automaticamente do passo corrente, os campos de conclusão do passo que acabou de terminar, os campos condicionais cuja condição de desvio está presente e os campos da seção de caminhões quando há evento de chegada de veículo. Essa filtragem evita que o agente pergunte, a cada ciclo, todos os campos pendentes de todos os processos, como data e turno, o que tornaria a interação improdutiva.

Para campos validados automaticamente, a proposta já vem preenchida com o valor do sensor correspondente (`proposed_value`) e a sua origem (`proposed_source`). O operador apenas confirma a coerência da leitura.

### 3.8.2 Protocolo de confirmação

O preenchimento segue um protocolo fixo (Figura 6): o agente pergunta com `ask_user`, informando seção, campo, valor proposto e origem; o operador responde `s` para confirmar, `n` para recusar ou digita outro valor para substituí-lo; em caso de confirmação ou substituição, o agente chama `fill_fp_field` com `operator_confirmed=true`; por fim, notifica o operador sobre o que foi gravado.

```mermaid
sequenceDiagram
  participant A as Agente
  participant G as get_fp_status
  participant Q as ask_user
  participant O as Operador
  participant F as fill_fp_field
  participant S as FpStore
  A->>G: process_id
  G-->>A: actionable_fields com proposed_value
  A->>Q: seção, campo, valor proposto e origem
  Q->>O: painel no terminal ou no navegador
  O-->>Q: s, n ou novo valor
  Q-->>A: answered ou skipped
  alt confirmado ou substituído
    A->>F: valor e operator_confirmed=true
    F->>S: fill_field
    S-->>F: gravado
    A->>O: notify_user com o que foi registrado
  else recusado
    A->>A: não grava e não pergunta de novo
  end
```

**Figura 6 – Protocolo de preenchimento da FP com confirmação do operador.** Fonte: elaborado pelo autor.

A confirmação não depende apenas da obediência do modelo ao *prompt*. O método `FpStore.fill_field` recusa a gravação, com erro explícito, sempre que `operator_confirmed` é falso. Assim, mesmo que o modelo tente gravar sem perguntar, a camada de persistência bloqueia a operação. Essa é a materialização, no código, do princípio de validação determinística independente do LLM discutido no Capítulo 2 \cite{schall2026safellm}.

### 3.8.3 Seção de controle de caminhões e exportação

No recebimento de minério (CA01), cada chegada de caminhão gera um evento que abre uma nova linha na seção de controle de veículos, identificada por `row_id` incremental. O agente solicita a confirmação dos campos da linha, como ticket, horário de chegada, placa e zona de descarga. Ao final do turno, `export_fp` gera um JSON e um PDF com todos os campos gravados, incluindo o passo em que cada um foi preenchido e a origem do valor.

> [COMPLEMENTAR: inclua como figura uma página do PDF da FP exportada (pasta `output/fp/`).]

---

## 3.9 Memória de turno e supressão de alertas repetidos

O `TurnMemory` (`core/turn_memory.py`) é uma memória externa ao modelo que registra o que o operador já viu ou confirmou durante o turno. Ele mantém três conjuntos de chaves:

- **alertas notificados**, no formato `processo:sensor:nível` (por exemplo, `CA02:SEN-BRT-02:warning`);
- **transições de passo notificadas**, no formato `processo:passo_anterior:passo_novo`;
- **campos da FP já propostos ou gravados**, no formato `processo:seção:campo[:linha]`.

A supressão é feita na própria ferramenta `notify_user`. Antes de exibir um alerta ou uma transição, a ferramenta consulta a memória: se a chave já existe, a notificação não é exibida, o evento é registrado no log como suprimido e o modelo recebe `action: suppressed`. Uma mudança de nível, por exemplo de aviso para crítico, gera uma chave nova e, portanto, uma nova notificação. Além disso, um resumo da memória é inserido na mensagem de disparo de cada ciclo, para que o modelo evite tentar notificações redundantes.

Essa combinação implementa, em pequena escala, o princípio de gestão de alarmes da ISA-18.2: cada notificação deve corresponder a uma condição que exige ação, e a repetição de avisos já reconhecidos contribui para a sobrecarga do operador \cite{isa2016alarm}. A memória é reiniciada na exportação da FP ou pelo comando `/sim reset-turn`.

---

## 3.10 Interfaces com o operador

**Modo operador.** Interface minimalista no terminal. Durante ciclos sem ocorrências, a tela permanece silenciosa. São exibidos apenas painéis de notificação, com cor por nível de severidade, e perguntas que exigem resposta.

**Modo programador.** Exibe o log ReAct completo, com o disparo, cada ação e observação em JSON formatado e o raciocínio do modelo. É usado no desenvolvimento e na demonstração técnica do funcionamento interno.

**Painel web.** Página HTML servida pelo FastAPI, atualizada por consulta periódica a cada segundo. Apresenta cartões dos dez processos com status, passo corrente e indicação de atenção; detalhes de sensores por processo; estado da FP; log recente do agente; área de conversa; controles de simulação; e o botão de confirmação do próximo processo da cadeia. As perguntas pendentes do agente podem ser respondidas pelo navegador, com o mesmo efeito da resposta no terminal. Um modo de apresentação (`/?kiosk=1`) exibe apenas os processos em atenção, com fonte ampliada para projeção. A documentação OpenAPI da API fica disponível em `/docs`.

> [COMPLEMENTAR: inclua capturas de tela do modo operador, do modo programador e do painel web (visão geral e modo de apresentação), com legenda e fonte "elaborado pelo autor".]

---

## 3.11 Observabilidade e auditoria

O `AgentLog` (`core/agent_log.py`) registra cada evento do ciclo em dois destinos: um *buffer* circular em memória, lido pelo painel web, e um arquivo JSONL diário (`output/logs/agent_AAAA-MM-DD.jsonl`), com uma linha por evento. Os tipos de evento registrados são: início de ciclo, disparo, chamada de ferramenta, resultado de ferramenta, raciocínio, notificação (incluindo as suprimidas), pergunta ao operador, resposta final e erro.

Sobre esse registro foram construídos dois utilitários: `scripts/analyze_logs.py`, que calcula estatísticas do arquivo, como número de ciclos, chamadas por ferramenta e erros; e `scripts/export_trace.py`, que converte um ciclo em uma página HTML autocontida, com a sequência de disparo, ações, observações e conclusão, adequada para inclusão como anexo. O painel também expõe contadores de execução em `/metrics`, como total de ciclos e de erros de ferramenta.

> [COMPLEMENTAR: inclua como figura ou anexo o trace HTML `docs/examples/trace_CA02_warning.html`, que ilustra um ciclo completo com o alerta do mancal do britador.]

---

## 3.12 Confiabilidade e tratamento de erros

A dependência de uma API externa e a natureza probabilística do modelo exigem mecanismos para que falhas não interrompam o monitoramento:

- **Novas tentativas com espera exponencial.** Chamadas à API são repetidas até três vezes, com intervalos crescentes (fator 2), antes de serem consideradas falhas.
- **Tratamento por tipo de erro.** Falhas de autenticação, limite de taxa, conexão e requisição malformada recebem mensagens e registros específicos, e o erro é classificado como recuperável ou não.
- **Limites por ciclo.** Três erros consecutivos de raciocínio, ou dois erros críticos consecutivos, encerram o ciclo corrente de forma controlada; o monitoramento é retomado no próximo evento. O limite de 16 passos impede laços indefinidos.
- **Isolamento de falhas de ferramenta.** Uma exceção durante a execução de uma ferramenta é convertida em observação de erro e devolvida ao modelo, que pode tentar outra abordagem. O restante do ciclo continua.
- **Saneamento de mensagens.** Antes de cada chamada, o histórico é validado para garantir que conteúdos sejam texto, que toda chamada de ferramenta tenha identificador e que argumentos estejam serializados, prevenindo rejeições da API.
- **Recuperação de chamadas em texto.** Se o modelo escrever a chamada de ferramenta como JSON no texto, em vez de usar o mecanismo nativo, um analisador de contingência extrai a chamada e a executa normalmente.

Somam-se a esses mecanismos as salvaguardas de domínio já descritas: a recusa de gravação na FP sem confirmação (Seção 3.8), a supressão de alertas repetidos na ferramenta de notificação (Seção 3.9) e a exigência de decisão humana para liberar o próximo processo e para encerrar avisos (Seção 3.6).

> [COMPLEMENTAR: se no seu corte final ainda não houver uma camada transversal de *guardrails* (por exemplo, limite de perguntas por ciclo ou verificação de que um alerta crítico foi precedido de leitura de sensor), mencione isso aqui como limitação e remeta ao capítulo de trabalhos futuros.]

---

## 3.13 Garantia de qualidade e protocolo de avaliação

### 3.13.1 Testes automatizados e integração contínua

O repositório possui uma suíte pytest com 32 arquivos de teste, organizados por marcadores: `unit` (componentes isolados), `integration` (fluxos entre componentes) e `evaluation` (cenários de referência). Testes que dependem da API do LLM são marcados como `live_llm` e ignorados automaticamente na ausência de chave. Os esquemas JSON das dez ferramentas são comparados com *snapshots* versionados (`tests/fixtures/tool_schemas/`), de modo que qualquer alteração no contrato apresentado ao modelo seja detectada e exija atualização explícita. Um *script* de validação (`scripts/validate_its.py`) verifica a integridade das dez ITs, conferindo passos, durações, sensores e campos da FP, e executa um ciclo de simulação por processo.

O fluxo de integração contínua no GitHub Actions instala dependências reduzidas (sem PyTorch nem Chroma), executa os testes, valida as ITs e roda a avaliação por cenários, falhando se a taxa de aprovação ficar abaixo de 90%.

### 3.13.2 Avaliação por cenários de referência

A avaliação usa cenários de referência (*gold*) definidos em YAML (`evaluation/scenarios/gold/`). Cada cenário declara a configuração da planta, o número máximo de ciclos, as ações de preparação e as expectativas verificáveis, como: um processo deve estar em atenção; um sensor deve estar em aviso; uma notificação deve ser emitida ou suprimida; uma ferramenta específica deve ser chamada; um campo da FP deve ser preenchido; ou a seção de caminhões deve conter um número definido de linhas. O conjunto atual tem oito cenários, que cobrem o aviso do mancal do britador primário, a supressão do alerta repetido, o processo parado, a transição de passo, o preenchimento automático da FP, as três linhas de caminhão, a consulta ao manual e o superaquecimento do óleo do britador cônico.

Três executores são comparados sobre a mesma planta e os mesmos cenários:

- **replay:** reproduz sequências de chamadas de ferramentas gravadas previamente (`evaluation/fixtures/traces/`). Verifica se as ferramentas, a simulação e a FP produzem o comportamento esperado quando o agente segue a trajetória correta.
- **rules:** *baseline* de regras fixas, sem LLM (`evaluation/baseline/rule_agent.py`), que notifica todo aviso e toda condição crítica a cada ciclo, sem memória de turno, sem preenchimento da FP e sem consulta ao manual.
- **live:** o próprio agente, com o modelo DeepSeek em execução real (`evaluation/live_runner.py`). Cada execução monta uma planta nova, com relógio determinístico, e roda o ciclo ReAct completo (o mesmo código de produção, extraído para a função `run_cycle`) com as dez ferramentas. O operador é simulado por um roteiro cooperativo, que confirma propostas e fornece valores padrão por nome de campo, e a ferramenta `acknowledge_warning` apenas registra a decisão. Cada cenário é executado várias vezes (cinco no experimento do Capítulo 4), e o executor registra tokens, latência, custo estimado, alertas falsos e violações da confirmação humana.

O executor é acionado por um único comando (`scripts/run_eval.py --actor both` para *replay* e *rules*, e `--actor live --runs 5` para o modelo real) e gera um relatório JSON e um resumo CSV com taxa de aprovação, taxa de detecção, precisão e revocação dos campos da FP, resultado da verificação dos fragmentos do RAG e, no executor *live*, as métricas pass@1 e pass^k, a latência por ciclo, o consumo de *tokens* e o custo estimado.

É necessário delimitar o que cada executor mede. O *replay* verifica que a infraestrutura determinística (ferramentas, simulação, FP e memória de turno) sustenta o comportamento esperado; ele **não** mede se o modelo escolheria, de forma autônoma, a mesma sequência de ferramentas. Essa pergunta é respondida pelo executor *live*, cujo protocolo, resultados e ameaças à validade são apresentados no Capítulo 4.

---

## 3.14 Síntese do capítulo

A arquitetura descrita distribui as responsabilidades de modo que o modelo de linguagem faça aquilo em que é mais útil (interpretar um estado composto por múltiplos sinais, decidir quais informações buscar e comunicar-se com o operador em linguagem natural) e que o código determinístico faça o que exige garantia: executar o roteiro da IT, calcular o estado dos sensores, filtrar os campos pertinentes da FP, bloquear gravações não confirmadas, suprimir alertas repetidos e registrar toda a atividade. O Quadro 7 relaciona os requisitos da Seção 3.1 com os componentes que os atendem.

**Quadro 7 – Rastreabilidade entre requisitos e componentes**

| Requisito | Componentes |
|---|---|
| RF01 | `main.py` (temporizador e leitor de entrada), `UserInputBroker`, `core/agent.py` |
| RF02, RF03 | `monitor_process`, `sensors`, `SimulationEngine` |
| RF04, RF05 | `notify_user`, `TurnMemory` |
| RF06, RF07, RF10 | `get_fp_status`, `ask_user`, `fill_fp_field`, `export_fp`, `FpStore` |
| RF08 | `consult_manual`, `rag/it_flatten.py`, Chroma |
| RF09 | `acknowledge_warning`, retenção de passo no `SimulationEngine` |
| RF11 | `core/ui/`, `dashboard/` |
| RF12 | Comandos `/sim`, `scripts/sim_ctl.py`, perfis YAML |
| RNF01 | `AgentLog`, JSONL, `export_trace.py`, `/metrics` |
| RNF02 | Perfis de simulação, `run_eval.py` com *replay*, manifesto do acervo |
| RNF03 | `core/error_handling.py`, limites de passos e de erros por ciclo |
| RNF04 | *Snapshots* de esquema das ferramentas, integração contínua |
| RNF05 | Regras do *prompt* de sistema |
| RNF06 | Catálogo de ferramentas sem atuação sobre equipamentos; decisões de passagem e de avisos com o operador |

Fonte: elaborado pelo autor.
