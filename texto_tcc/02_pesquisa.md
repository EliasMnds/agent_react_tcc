# 2 Pesquisa

Este capítulo reúne a pesquisa tecnológica que fundamenta o desenvolvimento do agente proposto. Por se tratar de um trabalho de conclusão de curso de natureza tecnológica, a pesquisa não tem o propósito de testar hipóteses científicas, mas de levantar o estado da técnica, identificar soluções já propostas para problemas semelhantes e extrair delas critérios objetivos para as decisões de projeto. O capítulo está organizado em cinco partes: o procedimento adotado na pesquisa (Seção 2.1), a fundamentação tecnológica dos conceitos empregados (Seção 2.2), a análise de trabalhos relacionados (Seção 2.3), uma comparação sistemática entre esses trabalhos e a solução proposta (Seção 2.4) e, por fim, a síntese das decisões de projeto derivadas da pesquisa (Seção 2.5).

> [COMPLEMENTAR: se o seu sumário precisar manter "2.1 Trabalhos Relacionados" como primeira seção, basta mover a Seção 2.3 para o início; as demais seções não dependem da ordem.]

---

## 2.1 Procedimento de pesquisa tecnológica

A pesquisa foi conduzida como um levantamento dirigido do estado da técnica, com foco em soluções implementadas e verificáveis. O objetivo não foi esgotar a literatura sobre modelos de linguagem, mas identificar trabalhos que respondessem a três perguntas de projeto:

1. Quais padrões arquiteturais permitem que um modelo de linguagem de grande porte (*Large Language Model*, LLM) atue de forma autônoma sobre um ambiente industrial, consultando dados e executando ações?
2. Como a documentação técnica de procedimentos operacionais pode ser disponibilizada ao modelo de forma rastreável?
3. Quais mecanismos garantem que decisões críticas permaneçam sob controle humano e que o comportamento do sistema seja auditável?

**Bases consultadas.** IEEE Xplore, ACM Digital Library, ACL Anthology, arXiv, ScienceDirect, SpringerLink, MDPI e Google Scholar. Também foram consultadas documentações técnicas oficiais das bibliotecas e APIs utilizadas, tratadas como literatura cinzenta.

**Termos de busca.** As buscas combinaram termos em inglês, idioma predominante na área: *"LLM agent" AND (industrial OR "process industry" OR manufacturing)*, *"ReAct" AND (IoT OR SCADA OR "sensor data")*, *"retrieval-augmented generation" AND ("standard operating procedure" OR maintenance OR manual)*, *"human-in-the-loop" AND LLM*, *"agentic AI" AND ("mineral processing" OR mining)* e *"tool calling" OR "function calling" AND LLM*.

**Recorte temporal.** Foi priorizado o período de 2021 a 2026, que concentra o surgimento dos LLMs de uso geral, dos agentes baseados em LLM e das primeiras aplicações industriais desses sistemas. Trabalhos anteriores foram mantidos apenas quando fundacionais para a área, como a proposta original de geração aumentada por recuperação \cite{lewis2020rag}.

**Critérios de inclusão.** Foram selecionados trabalhos que (i) propõem ou avaliam um artefato de software concreto, (ii) tratam de ambiente industrial, de dados de sensores ou de documentação técnica operacional, ou (iii) consolidam, na forma de levantamento (*survey*), conceitos diretamente empregados neste projeto. Trabalhos puramente conceituais sem relação com o domínio industrial foram descartados.

> [COMPLEMENTAR: se desejar, informe aqui o número aproximado de resultados retornados em cada base e quantos trabalhos foram lidos na íntegra. Isso reforça a rastreabilidade do levantamento, mas não é obrigatório em um TCC tecnológico.]

---

## 2.2 Fundamentação tecnológica

### 2.2.1 Modelos de linguagem de grande porte e modelos de raciocínio

Modelos de linguagem de grande porte são redes neurais treinadas sobre grandes volumes de texto para prever a continuação de uma sequência. A partir de determinada escala, esses modelos passam a resolver tarefas para as quais não foram explicitamente treinados, como responder perguntas, resumir documentos e seguir instruções em linguagem natural. Um marco relevante foi a constatação de que solicitar ao modelo que explicite passos intermediários de raciocínio, técnica conhecida como *Chain-of-Thought* (CoT), melhora significativamente o desempenho em problemas de múltiplas etapas \cite{wei2022cot}.

Mais recentemente surgiram os chamados modelos de raciocínio, treinados para produzir cadeias de raciocínio extensas antes da resposta final. O DeepSeek-R1 demonstrou que essa capacidade pode ser incentivada por aprendizado por reforço, sem depender de trajetórias de raciocínio anotadas manualmente, com desempenho competitivo em tarefas verificáveis de matemática, programação e ciências \cite{guo2025deepseekr1}. Este trabalho usa a família de modelos de raciocínio da DeepSeek por meio da API, com o identificador `deepseek-reasoner`; esse nome é um identificador legado, e na data da avaliação (novembro de 2026) a API o serviu como `deepseek-flash` (Seção 4.1.1). Para um agente de monitoramento, a vantagem prática é a capacidade de ponderar múltiplos sinais (estado do processo, leitura de sensor, passo corrente da instrução de trabalho) antes de decidir qual ação executar.

Essa capacidade, porém, vem acompanhada de uma limitação central: a **alucinação**, isto é, a geração de conteúdo plausível, mas factualmente incorreto ou não sustentado pelas fontes disponíveis \cite{huang2025hallucination}. Em ambiente industrial, uma leitura de sensor inventada ou um procedimento inexistente têm consequências operacionais diretas. Por essa razão, a literatura recomenda que o modelo não seja usado como fonte de fatos sobre o processo, mas como orquestrador que obtém os fatos de fontes determinísticas \cite{huang2025hallucination, dimaggio2026pdmmcp}. Esse princípio orienta toda a arquitetura descrita no Capítulo 3.

Outro aspecto relevante é o local de execução do modelo. LLMs de grande porte normalmente são consumidos como serviço em nuvem, o que implica dependência de conectividade e envio de dados operacionais a terceiros. \citeonline{wang2025edgellm} revisam as técnicas que permitem executar modelos menores em dispositivos de borda, como destilação, quantização e modelos de linguagem pequenos (*Small Language Models*, SLMs). Essa linha de pesquisa é relevante para o domínio de mineração, no qual plantas frequentemente operam em locais remotos, e é discutida como trabalho futuro deste projeto.

### 2.2.2 Agentes baseados em LLM

Na literatura de inteligência artificial, um agente é uma entidade capaz de perceber o ambiente, tomar decisões e agir sobre ele. Os agentes baseados em LLM usam o modelo de linguagem como núcleo de decisão e o complementam com componentes externos. Os levantamentos de \citeonline{wang2024agentsurvey} e \citeonline{xi2025agentsurvey} convergem em uma arquitetura de referência composta por quatro módulos:

- **Perfil:** a definição do papel do agente, normalmente expressa no *prompt* de sistema.
- **Percepção:** os canais pelos quais o agente recebe informação do ambiente, como resultados de ferramentas e mensagens do usuário.
- **Memória:** o mecanismo que preserva informação entre interações. \citeonline{zhang2025agentmemory} distinguem a memória de curto prazo, contida na janela de contexto do modelo, da memória de longo prazo, armazenada externamente e reinjetada quando necessária.
- **Ação:** a capacidade de alterar o ambiente ou obter informação por meio de ferramentas.

Uma distinção útil para projetos de engenharia é a que separa **fluxos de trabalho** (*workflows*), nos quais o caminho de execução é predefinido em código, de **agentes**, nos quais o próprio modelo decide dinamicamente quais ferramentas usar e em que ordem \cite{anthropic2024effectiveagents}. Agentes oferecem maior flexibilidade diante de situações não previstas, ao custo de maior imprevisibilidade, latência e consumo de recursos. A recomendação prática é adotar a solução mais simples que resolva o problema e acrescentar autonomia apenas quando ela trouxer benefício mensurável \cite{anthropic2024effectiveagents}. No contexto deste trabalho, a autonomia se justifica porque a combinação de eventos possíveis em dez processos simultâneos (alertas de sensor, transições de passo, chegada de caminhões, campos de formulário pendentes) torna inviável codificar todas as sequências de decisão como regras fixas.

### 2.2.3 O padrão ReAct e variantes

O padrão ReAct (*Reasoning and Acting*), proposto por \citeonline{yao2023react}, intercala passos de raciocínio em linguagem natural (*Thought*) com ações sobre o ambiente (*Action*) e as observações resultantes (*Observation*). O ciclo se repete até que o modelo considere ter informação suficiente para produzir uma resposta final. A contribuição central do ReAct é combinar duas capacidades que antes eram exploradas separadamente: o raciocínio, que permite planejar e interpretar resultados, e a ação, que permite obter informação atualizada e reduzir a alucinação por falta de conhecimento. Nos experimentos originais, o ReAct superou abordagens baseadas apenas em raciocínio ou apenas em ação em tarefas de perguntas e respostas com consulta a fontes externas e em ambientes interativos \cite{yao2023react}.

Diversas variantes estendem o padrão:

- **Reflexion** acrescenta uma etapa de autorreflexão verbal após falhas, armazenada em memória e usada nas tentativas seguintes \cite{shinn2023reflexion}.
- **Plan-and-Solve** separa explicitamente a elaboração de um plano da sua execução, o que reduz erros por passos omitidos \cite{wang2023planandsolve}.
- **ReActXen**, proposto para dados de IoT industrial, combina ReAct com decomposição de perguntas compostas, componentes de revisão e reflexão e exemplos de trajetórias curadas no contexto \cite{rayfield2025reactiiot}.

Este trabalho adota o ReAct em sua forma direta, sem etapas adicionais de planejamento ou reflexão. A escolha se justifica pela natureza do problema: cada ciclo de monitoramento é curto e reativo (verificar a planta, investigar o que exige atenção e agir), e a confiabilidade é obtida por mecanismos determinísticos externos ao modelo, descritos no Capítulo 3, e não por autocorreção do próprio modelo.

### 2.2.4 Uso de ferramentas e contratos de função

A capacidade de um LLM invocar ferramentas externas, como APIs, bancos de dados e funções de código, é o que permite a um agente agir sobre o mundo. \citeonline{schick2023toolformer} mostraram, com o Toolformer, que modelos podem aprender por autossupervisão quando e como chamar APIs simples. \citeonline{patil2024gorilla} evidenciaram que a principal dificuldade não é decidir chamar uma ferramenta, mas gerar argumentos corretos, e que o acesso à documentação atualizada da API reduz significativamente a alucinação de chamadas. \citeonline{qin2024toolllm} ampliaram a escala do problema para milhares de APIs reais.

Atualmente, os principais provedores de LLM oferecem *function calling* nativo: o desenvolvedor declara cada ferramenta com nome, descrição e esquema de parâmetros em JSON Schema, e o modelo responde com uma estrutura de chamada em vez de texto livre \cite{deepseek2026api}. Esse mecanismo transforma a interface entre o modelo e o sistema em um **contrato tipado**, que pode ser validado antes da execução e testado de forma automatizada. Protocolos como o *Model Context Protocol* (MCP) padronizam esse contrato entre aplicações e servidores de ferramentas \cite{mcp2025spec}, e começam a ser usados em aplicações industriais para restringir o modelo a um perímetro explícito de ferramentas determinísticas \cite{dimaggio2026pdmmcp}.

### 2.2.5 Geração aumentada por recuperação

A geração aumentada por recuperação (*Retrieval-Augmented Generation*, RAG) combina um componente de busca com o modelo gerador: dada uma consulta, trechos relevantes de um acervo documental são recuperados e inseridos no contexto do modelo, que então produz a resposta fundamentada nesses trechos \cite{lewis2020rag}. As vantagens são permitir o uso de conhecimento específico do domínio sem retreinar o modelo, manter o conhecimento atualizado por simples reindexação e possibilitar a citação da fonte \cite{gao2024ragsurvey}.

O levantamento de \citeonline{gao2024ragsurvey} organiza o pipeline de RAG em três etapas: **indexação**, em que os documentos são divididos em fragmentos (*chunks*) e convertidos em vetores; **recuperação**, em que a consulta é vetorizada e os fragmentos mais similares são selecionados; e **geração**, em que o modelo produz a resposta a partir dos fragmentos. A estratégia de fragmentação é determinante para a qualidade do resultado. Fragmentos de tamanho fixo podem separar informações que deveriam estar juntas, como um passo operacional e seus limites de segurança. Por essa razão, documentos com estrutura explícita se beneficiam de fragmentação guiada pela própria estrutura \cite{gao2024ragsurvey, lin2026soprag}.

A vetorização depende de um modelo de *embeddings*. O BGE-M3, adotado neste trabalho, é multilíngue (mais de 100 idiomas, incluindo o português), aceita entradas de até 8.192 *tokens* e suporta recuperação densa, esparsa e multivetorial em um único modelo \cite{chen2024bgem3}. Essas características são adequadas a um acervo técnico em português com terminologia especializada.

A avaliação da recuperação usa métricas de ranqueamento. As mais comuns são o *hit rate* em *k* (hit@k), proporção de consultas em que o fragmento correto aparece entre os *k* primeiros resultados, e o *Mean Reciprocal Rank* (MRR), média do inverso da posição do primeiro resultado correto \cite{gao2024ragsurvey}.

### 2.2.6 Humano no loop, gestão de alarmes e rastreabilidade

O paradigma humano no loop (*human-in-the-loop*, HITL) designa sistemas nos quais pessoas participam ativamente do processo de decisão da máquina, seja supervisionando, corrigindo ou autorizando ações \cite{mosqueirarey2023hitl}. Em aplicações industriais de LLMs, o HITL deixa de ser uma técnica de treinamento e passa a ser um requisito de segurança: ações com efeito sobre registros oficiais ou sobre o processo físico devem ser confirmadas por um operador qualificado. \citeonline{schall2026safellm} formaliza esse princípio em uma arquitetura na qual a inferência do LLM é confinada a uma camada de observação e proposta, enquanto a validação e a execução ficam a cargo de componentes determinísticos, com encaminhamento para aprovação humana conforme a criticidade.

Um segundo aspecto relevante é a **gestão de alarmes**. A norma ANSI/ISA-18.2 estabelece que todo alarme deve indicar uma condição anormal que exige resposta do operador e caracteriza como inundação de alarmes (*alarm flood*) a situação em que a taxa de alarmes excede a capacidade de resposta do operador, tomando como referência mais de dez alarmes em dez minutos \cite{isa2016alarm}. Um assistente que repete o mesmo aviso a cada ciclo de verificação contribui para esse problema e tende a ser ignorado. Por isso, a supressão de notificações repetidas é tratada neste trabalho como requisito funcional, e não como refinamento de interface.

Por fim, a **rastreabilidade** é condição para a aceitação de sistemas de IA em ambiente industrial. Os trabalhos analisados convergem em registrar cada invocação de ferramenta com entradas, parâmetros e resultados \cite{dimaggio2026pdmmcp} e em exigir que respostas baseadas em documentação indiquem a fonte consultada \cite{walker2025raguard, lin2026soprag}.

### 2.2.7 Contexto industrial: Indústria 4.0, Indústria 5.0 e mineração

O conceito de Indústria 4.0 descreve a digitalização da produção por meio de sensores conectados, sistemas ciberfísicos, integração de dados e automação inteligente. Na mineração, esse movimento é denominado Mineração 4.0 e envolve Internet das Coisas industrial, gêmeos digitais, análise de dados e operação remota \cite{zhironkin2023mining40}. A Comissão Europeia propôs o conceito complementar de Indústria 5.0, que desloca o foco da eficiência para três pilares: centralidade no ser humano, sustentabilidade e resiliência \cite{breque2021industry50}. A tecnologia passa a ser vista como meio de ampliar a capacidade do trabalhador, e não de substituí-lo, perspectiva coerente com um agente que assiste o operador sem retirar dele a decisão final.

\citeonline{chen2024smartmining} propõem uma arquitetura em três níveis para minas inteligentes no contexto da Indústria 5.0, composta por plataforma de IoT, sistema operacional de mineração e modelos de fundação, e apontam os LLMs como componente de apoio à decisão. No beneficiamento mineral, porém, a adoção de LLMs e agentes ainda é incipiente. \citeonline{chelgani2026agenticmineral} observa que a inteligência artificial nesse setor se desenvolveu quase inteiramente em torno de modelos preditivos numéricos, e identifica como oportunidades os copilotos de processo agênticos, a síntese de conhecimento por recuperação aumentada e os gêmeos digitais com interface em linguagem natural. O mesmo autor aponta como barreiras a fragmentação dos dados, a ausência de metodologia consolidada de verificação e a lacuna de qualificação da força de trabalho.

Nas plantas de beneficiamento, a operação é orientada por documentos padronizados. A **Instrução de Trabalho (IT)** descreve, passo a passo, a sequência de atividades, os sensores relevantes, os limites operacionais e os registros exigidos em cada etapa do processo. A **Folha de Processo (FP)** é o formulário no qual o operador registra, ao longo do turno, as verificações, medições e eventos ocorridos. A supervisão em tempo real é tipicamente realizada por sistemas SCADA (*Supervisory Control and Data Acquisition*), que exibem variáveis de processo e alarmes, enquanto sistemas MES (*Manufacturing Execution System*) registram a execução da produção.

> [COMPLEMENTAR: vincule este parágrafo à seção de Terminologia do Beneficiamento de Ouro da sua Introdução. Se tiver acesso, descreva brevemente como a IT e a FP são usadas na prática na planta de referência (formato em papel ou digital, frequência de preenchimento, responsável pela conferência). Esse relato fortalece a motivação do trabalho.]

---

## 2.3 Trabalhos relacionados

Esta seção apresenta os trabalhos mais próximos da solução proposta. Para cada um são descritos o objetivo, a abordagem, os principais resultados e a relação com este TCC. Os trabalhos estão agrupados em quatro eixos: agentes para operações industriais, integração segura de LLMs ao controle de processos, RAG sobre documentação operacional e IA agêntica no processamento mineral.

### 2.3.1 Agentes para operações e ativos industriais

**AssetOpsBench** \cite{patel2026assetopsbench}. Desenvolvido pela IBM Research e publicado no KDD 2026, o AssetOpsBench é um *framework* unificado para construir, orquestrar e avaliar agentes de IA em gestão de ativos industriais. Ele disponibiliza quatro agentes especializados (dados de IoT, modos de falha, séries temporais e ordens de serviço), um conjunto de mais de 140 consultas em linguagem natural elaboradas por especialistas a partir de cenários industriais reais e um ambiente de IoT simulado. O trabalho compara os paradigmas de orquestração em que o agente é tratado como ferramenta e o de planejamento seguido de execução, e propõe um procedimento para identificar automaticamente modos de falha dos agentes, como a declaração de tarefas como concluídas sem que o tenham sido e a recuperação ineficaz após erros. *Relação com este trabalho:* o AssetOpsBench reforça duas decisões adotadas aqui: o uso de um ambiente simulado para avaliação reprodutível e a análise das trajetórias do agente (sequência de ferramentas chamadas), e não apenas da resposta final. Diferentemente dele, este TCC opera em ciclo contínuo e autônomo e não responde apenas a consultas pontuais.

**ReAct Meets Industrial IoT** \cite{rayfield2025reactiiot}. Apresentado na trilha industrial do EMNLP 2025, o trabalho propõe o ReActXen, agente baseado em ReAct para consultar dados de sensores industriais em linguagem natural. O agente acessa sistemas SCADA para responder a perguntas como o consumo de energia de um equipamento em determinada data. Os autores introduzem o IoTBench, com mais de 400 tarefas em cinco plantas industriais, e mostram que agentes no estilo ReAct enriquecidos com exemplos de trajetórias no contexto superam significativamente as estratégias de *prompting* convencionais, inclusive com modelos menores. *Relação com este trabalho:* é a evidência mais direta de que o padrão ReAct é adequado à interação com dados de sensores industriais. O ReActXen, no entanto, é reativo, pois só age quando o usuário pergunta, enquanto o agente deste TCC executa ciclos de monitoramento por iniciativa própria.

**MindRAG** \cite{lowenmark2025mindrag}. O trabalho integra agentes baseados em LLM ao fluxo de monitoramento de condição de máquinas na indústria de processo, com o objetivo de reduzir alarmes falsos, estimar a severidade de falhas e apoiar decisões de manutenção. A abordagem combina RAG multimodal (sinais, textos de anotações e hierarquia de máquinas) com estruturas de armazenamento vetorial específicas para esse tipo de dado e usa as ordens de serviço existentes como rótulos substitutos. Os resultados preliminares, avaliados com um analista experiente, indicam apoio significativo à gestão de alarmes. *Relação com este trabalho:* compartilha a preocupação com o excesso de alarmes e com decisões explicáveis ao operador. O foco do MindRAG, porém, é o diagnóstico de falhas a partir de sinais de vibração, e não o acompanhamento de procedimentos operacionais.

**CausalPulse** \cite{shyalika2026causalpulse}. Copiloto multiagente para análise de causa raiz em manufatura inteligente, construído com MCP, protocolo Agent2Agent e LangGraph. Os agentes executam pré-processamento, detecção de anomalias, descoberta causal e análise de causa raiz em um fluxo neurossimbólico. *Relação com este trabalho:* ilustra a tendência de estruturar a integração entre LLM e ferramentas por meio de protocolos padronizados. O escopo é diagnóstico *a posteriori*, enquanto o agente deste TCC atua durante a execução do turno.

**Sistema de produção modular com agentes LLM** \cite{xia2023autonomous}. Um dos primeiros trabalhos a integrar agentes LLM a um sistema de automação real, publicado no IEEE ETFA 2023. Os autores adaptaram uma instalação de produção modular para expor funcionalidades e habilidades como interfaces executáveis, registradas em um gêmeo digital, e mostraram que agentes LLM podem planejar e executar tarefas não previstas orquestrando essas interfaces. *Relação com este trabalho:* demonstra o princípio de expor o sistema físico ao LLM por meio de interfaces bem definidas, equivalente às ferramentas deste projeto. Os próprios autores, entretanto, destacam as limitações de confiabilidade quando o LLM atua diretamente sobre o controle, razão pela qual este TCC restringe o agente a monitorar, notificar e registrar, sem atuar sobre equipamentos.

**LLM4PLC** \cite{fakih2024llm4plc}. Pipeline para geração de programas de controladores lógicos programáveis (CLPs) por LLMs, com verificação por analisadores sintáticos, compiladores e verificação formal de modelos em ciclo iterativo com o usuário. A taxa de geração bem-sucedida subiu de 47% para 72%. *Relação com este trabalho:* embora trate de outra tarefa (geração de código de controle), o trabalho reforça um princípio central aqui adotado: a saída do LLM só é aceita depois de verificada por mecanismos determinísticos e pelo usuário.

### 2.3.2 Integração segura de LLMs ao controle de processos

**Predictive Maintenance MCP** \cite{dimaggio2026pdmmcp}. Prova de conceito de um servidor MCP de código aberto para monitoramento de condição e manutenção preditiva de máquinas rotativas. O servidor restringe o LLM a um perímetro explícito de ferramentas determinísticas (análise espectral, análise de envelope para defeitos de rolamento, avaliação de severidade conforme a norma ISO 20816-3 e detecção de anomalias). O LLM atua como orquestrador: seleciona recursos, configura parâmetros, invoca ferramentas e sintetiza conclusões ancoradas nas evidências calculadas. Cada invocação produz registros estruturados das entradas, parâmetros e resultados. *Relação com este trabalho:* é o trabalho arquiteturalmente mais próximo. Compartilha a regra de que o modelo não produz fatos sobre o equipamento, apenas os obtém por ferramentas, e a exigência de rastreabilidade de cada chamada. O escopo, porém, é o diagnóstico de vibração sob demanda, e não o acompanhamento contínuo de procedimentos com preenchimento de registros.

**Integração segura com validação baseada em P&ID** \cite{schall2026safellm}. O trabalho propõe a arquitetura AAE (*Autonomous Action Execution*), com quatro camadas, na qual a inferência do LLM é confinada a uma camada de monitoramento sem permissão de escrita no SCADA. Agentes determinísticos de verificação validam cada proposta contra a topologia do diagrama de tubulação e instrumentação (P&ID), as restrições do SCADA e os procedimentos operacionais, e uma camada de execução encaminha a ação por caminhos graduados: execução automática, notificação ao operador, aprovação do supervisor ou bloqueio. Em um estudo com 50 execuções, mesmo quando o LLM propôs ações inseguras em 10% a 70% dos casos, a camada de validação bloqueou todas as propostas inválidas nas categorias cobertas. A conclusão central é que a integração segura de LLMs na indústria de processo é, antes de tudo, um problema de arquitetura, resolvido por separação de responsabilidades e camadas independentes de proteção. *Relação com este trabalho:* fornece a fundamentação mais sólida para a decisão de manter o LLM em papel consultivo e de impor a confirmação do operador na própria ferramenta de gravação da FP, e não apenas no *prompt*. O AAE também agrega procedimentos operacionais ao contexto do modelo, de forma análoga ao uso da IT neste projeto.

### 2.3.3 RAG sobre procedimentos e documentação técnica

**SOPRAG** \cite{lin2026soprag}. O trabalho argumenta que procedimentos operacionais padrão (*Standard Operating Procedures*, SOPs) industriais têm características que o RAG semântico convencional não atende bem: estruturas proprietárias rígidas, relevância dependente de condições e necessidade de execução em ordem. Os autores substituem a fragmentação plana por três especialistas baseados em grafos (entidades, relações causais e fluxo), coordenados por uma camada de "cartões de procedimento" que reduz o espaço de busca e por um mecanismo de roteamento guiado pelo LLM. Em quatro domínios industriais, o SOPRAG superou abordagens léxicas, densas e baseadas em grafos tanto na precisão da recuperação quanto na utilidade das respostas. *Relação com este trabalho:* confirma que a estrutura do procedimento deve orientar a fragmentação. Este TCC adota uma solução mais simples, compatível com o escopo: cada passo da IT é convertido deterministicamente em um fragmento autocontido, preservando sequência, gatilho, sensores, verificações e campos da FP.

**RAGuard** \cite{walker2025raguard}. Proposto para manutenção de parques eólicos marítimos, o RAGuard realiza consultas paralelas a dois índices, um de conhecimento técnico e outro de documentos de segurança, com orçamentos de recuperação separados para garantir que informações de segurança sempre estejam presentes no contexto. A recuperação de documentos de segurança subiu de quase 0% no RAG convencional para mais de 50%, mantendo a recuperação técnica acima de 60%. *Relação com este trabalho:* evidencia que, em domínios críticos, o RAG convencional pode omitir justamente a informação de segurança. Neste TCC, os limites operacionais e as verificações de cada passo ficam no mesmo fragmento que a descrição do passo, o que reduz esse risco por construção.

### 2.3.4 IA agêntica no processamento mineral

**Roteiro para IA agêntica no processamento mineral** \cite{chelgani2026agenticmineral}. Artigo de posicionamento que compara a trajetória da IA no processamento mineral com a de áreas vizinhas, como química, ciência de materiais e geociências. O autor identifica cinco áreas de oportunidade, entre elas os copilotos de processo agênticos e a síntese de conhecimento por recuperação aumentada, e cinco barreiras estruturais para a adoção, entre elas a fragmentação dos dados e a falta de metodologia de verificação. Propõe, por fim, uma agenda de pesquisa em fases. *Relação com este trabalho:* situa este TCC em uma lacuna explicitamente reconhecida pela literatura do setor. O agente proposto é uma instância concreta de copiloto de processo e trata diretamente da barreira de verificação por meio de uma suíte de avaliação reprodutível.

**Mineração inteligente na Indústria 5.0** \cite{chen2024smartmining}. Propõe uma arquitetura em três níveis para minas inteligentes, na qual modelos de fundação apoiam a decisão sobre uma plataforma de IoT e um sistema operacional de mineração, com validação em transporte autônomo. *Relação com este trabalho:* confirma o interesse do setor em modelos de linguagem como camada de apoio à decisão, embora aplicados à lavra e ao transporte, e não ao beneficiamento.

> [COMPLEMENTAR: se você conhecer iniciativas comerciais ou internas (por exemplo, copilotos de fornecedores de automação ou projetos de mineradoras brasileiras), vale citá-las aqui como literatura cinzenta, com URL e data de acesso. Isso aproxima o levantamento da realidade do mercado.]

---

## 2.4 Análise comparativa

O Quadro 1 compara os trabalhos relacionados com a solução proposta segundo critérios derivados dos requisitos do projeto. Os critérios são:

- **C1, domínio mineral:** aplicação ao beneficiamento ou à mineração.
- **C2, ciclo autônomo:** o agente age por iniciativa própria, em intervalos regulares, e não apenas quando consultado.
- **C3, *tool calling*:** o LLM obtém fatos e age exclusivamente por meio de ferramentas com contrato definido.
- **C4, RAG sobre procedimentos:** recuperação sobre documentação operacional com citação da fonte.
- **C5, HITL obrigatório:** ações com efeito sobre registros ou processo exigem confirmação humana imposta pelo sistema.
- **C6, procedimento como roteiro de execução:** a IT/SOP determina o estado esperado do processo, e não apenas o texto consultado.
- **C7, memória antiduplicação:** mecanismo explícito para não repetir alertas já apresentados.
- **C8, avaliação contra *baseline*:** comparação reprodutível com uma alternativa de referência.

**Quadro 1 – Comparação entre trabalhos relacionados e a solução proposta**

| Trabalho | C1 | C2 | C3 | C4 | C5 | C6 | C7 | C8 |
|---|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|
| AssetOpsBench \cite{patel2026assetopsbench} | – | – | ● | ◐ | – | – | – | ● |
| ReActXen \cite{rayfield2025reactiiot} | – | – | ● | – | – | – | – | ● |
| MindRAG \cite{lowenmark2025mindrag} | – | – | ● | ◐ | ◐ | – | ◐ | ◐ |
| CausalPulse \cite{shyalika2026causalpulse} | – | – | ● | – | – | – | – | ● |
| Xia et al. \cite{xia2023autonomous} | – | – | ● | – | – | ◐ | – | – |
| LLM4PLC \cite{fakih2024llm4plc} | – | – | ◐ | – | ● | – | – | ● |
| PdM MCP \cite{dimaggio2026pdmmcp} | – | – | ● | ◐ | ◐ | – | – | ◐ |
| AAE \cite{schall2026safellm} | – | ● | ◐ | ◐ | ● | ◐ | – | ● |
| SOPRAG \cite{lin2026soprag} | – | – | – | ● | – | ◐ | – | ● |
| RAGuard \cite{walker2025raguard} | – | – | – | ● | – | – | – | ● |
| Chelgani \cite{chelgani2026agenticmineral} | ● | – | – | – | – | – | – | – |
| **Este trabalho** | ● | ● | ● | ● | ● | ● | ● | ● |

Legenda: ● atende; ◐ atende parcialmente; – não atende ou não se aplica.
Fonte: elaborado pelo autor.

> [COMPLEMENTAR: revise as marcações do quadro após a leitura integral dos artigos. Os valores foram atribuídos com base nos resumos, nas seções de arquitetura e nas seções de avaliação de cada trabalho, e devem ser conferidos antes da entrega.]

A análise do quadro evidencia três constatações. Primeiro, nenhum dos trabalhos analisados aplica agentes baseados em LLM ao beneficiamento mineral. O único trabalho do setor é um artigo de posicionamento, que reconhece a lacuna, mas não propõe um artefato. Segundo, a maior parte das soluções industriais com agentes é **reativa**, pois responde a consultas pontuais do usuário. A exceção é a arquitetura AAE, que monitora continuamente, mas o faz para propor ações de controle, e não para acompanhar procedimentos. Terceiro, nos trabalhos analisados, os procedimentos operacionais aparecem como **texto a ser consultado**, e não como **roteiro que define o estado esperado do processo** ao longo do tempo.

A contribuição tecnológica deste trabalho situa-se na interseção dessas lacunas: um agente ReAct de ciclo autônomo, aplicado ao beneficiamento de ouro, no qual a Instrução de Trabalho cumpre dupla função, a de roteiro executável que determina o passo corrente, os sensores esperados e os campos obrigatórios da FP, e a de acervo documental consultável com citação. Essa combinação é complementada por confirmação humana imposta na camada de ferramentas, por memória de turno que suprime alertas repetidos e por uma suíte de avaliação reprodutível comparada com um *baseline* de regras fixas.

É importante delimitar o alcance dessa contribuição. Os trabalhos analisados, em especial AssetOpsBench, ReActXen e AAE, empregam bases de avaliação mais amplas e, em alguns casos, dados industriais reais. Este TCC opera sobre uma planta simulada e uma suíte de avaliação de menor escala. A contribuição está, portanto, na integração e na adequação ao domínio, e não em superar esses trabalhos em escala de avaliação.

---

## 2.5 Síntese e decisões de projeto derivadas da pesquisa

O Quadro 2 relaciona as principais decisões de projeto, detalhadas no Capítulo 3, com a fundamentação que as justifica.

**Quadro 2 – Decisões de projeto e fundamentação**

| Decisão de projeto | Fundamentação |
|---|---|
| Adotar o padrão ReAct com *function calling* nativo, em vez de regras fixas ou de um fluxo predefinido | Intercalar raciocínio e ação reduz alucinação e permite lidar com combinações de eventos não previstas \cite{yao2023react}; o ReAct já se mostrou eficaz com dados de IoT industrial \cite{rayfield2025reactiiot}; a autonomia se justifica quando o espaço de decisões é grande demais para ser codificado \cite{anthropic2024effectiveagents}. |
| O LLM nunca produz fatos sobre o processo; sensores, passos e campos da FP vêm sempre de ferramentas determinísticas | Mitigação de alucinação \cite{huang2025hallucination}; confinamento do modelo a um perímetro de ferramentas determinísticas \cite{dimaggio2026pdmmcp, schall2026safellm}. |
| A Instrução de Trabalho é executada por um motor de simulação que determina o passo corrente; o modelo apenas interpreta o estado | Separação entre inferência probabilística e lógica determinística \cite{schall2026safellm}; uso de ambiente simulado para avaliação reprodutível \cite{patel2026assetopsbench}. |
| Fragmentação do acervo por passo da IT, com citação no formato `IT_CAxx.json · passo` | A estrutura do procedimento deve orientar a fragmentação \cite{lin2026soprag, gao2024ragsurvey}; limites de segurança devem acompanhar o conteúdo técnico \cite{walker2025raguard}; exigência de citação da fonte. |
| Embeddings multilíngues BGE-M3 | Suporte ao português e a entradas longas em um único modelo \cite{chen2024bgem3}. |
| Confirmação do operador exigida pela própria ferramenta de gravação da FP, e não apenas pelo *prompt* | HITL como requisito de segurança \cite{mosqueirarey2023hitl}; validação determinística independente do LLM \cite{schall2026safellm, fakih2024llm4plc}. |
| Memória de turno que suprime alertas já notificados no mesmo nível de severidade | Prevenção de inundação de alarmes \cite{isa2016alarm}; memória externa de longo prazo em agentes \cite{zhang2025agentmemory}. |
| Registro estruturado de cada ciclo, chamada de ferramenta e resultado em JSONL | Rastreabilidade de invocações \cite{dimaggio2026pdmmcp}; análise de trajetórias para identificar falhas do agente \cite{patel2026assetopsbench}. |
| Avaliação por cenários de referência comparada com um *baseline* de regras fixas | Prática comum nos trabalhos analisados \cite{patel2026assetopsbench, rayfield2025reactiiot, schall2026safellm}; resposta à barreira de verificação no setor mineral \cite{chelgani2026agenticmineral}. |
| O agente monitora, notifica e registra, mas não atua sobre equipamentos | Limitações de confiabilidade do LLM atuando diretamente sobre o controle \cite{xia2023autonomous, schall2026safellm}; perspectiva da Indústria 5.0 centrada no trabalhador \cite{breque2021industry50}. |

Fonte: elaborado pelo autor.

Em síntese, a pesquisa indica que agentes baseados em LLM são uma tecnologia viável para apoiar operadores industriais, desde que o modelo atue como orquestrador de ferramentas determinísticas, e não como fonte de fatos, e que as decisões com consequência operacional permaneçam sob controle humano. O capítulo seguinte descreve como esses princípios foram materializados na arquitetura do agente desenvolvido.
