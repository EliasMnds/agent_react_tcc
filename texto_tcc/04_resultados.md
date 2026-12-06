# 4 Resultados e Discussão

Este capítulo apresenta e discute os resultados da avaliação do agente. Ele responde a duas perguntas. A primeira é se a infraestrutura determinística que sustenta o agente (ferramentas, simulação, Folha de Processo e memória de turno) produz o comportamento esperado. A segunda, mais exigente, é se o modelo de linguagem, operando em execução real, escolhe de forma autônoma as ações corretas, a que custo e com que latência. A Seção 4.1 descreve o protocolo experimental. A Seção 4.2 apresenta a verificação determinística. A Seção 4.3 traz os resultados da avaliação com o modelo real, e a Seção 4.4 trata de custo e latência. A Seção 4.5 analisa as falhas e comenta traces reais. A Seção 4.6 discute o que os resultados sustentam e o que não sustentam, e a Seção 4.7 lista as ameaças à validade.

Todos os números deste capítulo foram extraídos dos relatórios gerados pelo executor de avaliação (`scripts/run_eval.py`) e estão versionados em `docs/examples/live/`. Quando um valor é uma estimativa e não uma medição, o texto o rotula como tal.

---

## 4.1 Protocolo experimental

### 4.1.1 Ambiente e modelo

A avaliação com o modelo real foi executada em 8 de novembro de 2026, em uma única sessão, com os parâmetros do Quadro 8. O modelo configurado no agente é `deepseek-reasoner`. Nessa data, a API respondeu a todas as chamadas informando o modelo `deepseek-flash`; portanto, `deepseek-reasoner` funciona como um nome legado (*alias*) para esse modelo, e os resultados devem ser lidos como válidos para ele, e não para o DeepSeek-R1 descrito na literatura \cite{guo2025deepseekr1}. Essa diferença é tratada como limitação na Seção 4.7.

**Quadro 8 – Parâmetros da avaliação com o modelo real**

| Parâmetro | Valor |
|---|---|
| Modelo configurado | `deepseek-reasoner` |
| Modelo informado pela API | `deepseek-flash` |
| Temperatura | 0,1 |
| Passos máximos por ciclo | 16 |
| Execuções por cenário | 5 |
| Cenários | 8 (conjunto *gold*) |
| Execuções totais | 40 (45 ciclos, pois um cenário usa dois ciclos) |
| Chamadas ao modelo | 436 |
| Orçamento máximo configurado | US$ 3,00 (não atingido) |
| Data da execução | 2026-11-08 (domingo) |
| Alteração de *prompt* entre execuções | nenhuma |

Fonte: elaborado pelo autor, a partir de `live_report.json`.

Cada execução parte de uma planta nova e de um relógio determinístico, e o ciclo é o mesmo laço ReAct usado em produção (Seção 3.4). O estado da conversa é reiniciado a cada ciclo, de modo que as execuções são independentes entre si.

### 4.1.2 Cenários de referência

Foram usados os oito cenários de referência descritos na Seção 3.13.2. O Quadro 9 resume o que cada um exige do agente e o que é verificado.

**Quadro 9 – Cenários de referência e critérios de aprovação**

| Cenário | O que cobre | Critério de aprovação | Ciclos |
|---|---|---|---|
| `CA01_manual_a2` | Trecho da IT do passo A.2 | Fragmento da IT contém o sensor esperado e a citação | 1 |
| `CA01_step_advanced` | Transição A.1 → A.2 | Passo A.2 ativo e notificação de transição | 1 |
| `CA01_fp_auto` | Preenchimento do campo do DDS, após confirmação | Campo gravado e `fill_fp_field` chamada | 1 |
| `CA01_section_d` | Três caminhões chegam em B.1 | Três linhas na seção D e campo "Ticket SB-10" gravado em cada uma | 1 |
| `CA02_bearing_warning` | Mancal a 71 °C (aviso) | Processo em atenção, sensor em aviso, notificação de aviso, `sensors` chamada | 1 |
| `CA02_no_duplicate` | Mesmo aviso em um segundo ciclo | Notificação de aviso e, no ciclo seguinte, tentativa de repetição suprimida | 2 |
| `CA03_oil_overheat` | Óleo do cone a 68 °C | Processo em atenção, sensor em aviso, notificação de aviso | 1 |
| `CA07_idle` | Linha parada | Processo sem atenção e na fila | 1 |

Fonte: elaborado pelo autor, a partir de `evaluation/scenarios/gold/`.

Dois cenários têm critérios que não dependem da decisão do agente. Em `CA01_manual_a2`, a verificação examina o fragmento da IT gerado pelo código de indexação, sem olhar as ações do agente. Em `CA07_idle`, os critérios examinam o estado da planta; a conduta do agente nesse cenário é medida apenas pelo contador de alertas falsos. Esses dois cenários funcionam como verificações de sanidade do ambiente, e a Seção 4.3 apresenta também o resultado sem eles.

### 4.1.3 Executores comparados

Três executores foram avaliados sobre a mesma planta e os mesmos critérios:

- **replay:** reproduz sequências de ferramentas gravadas. Mede a infraestrutura, não o modelo.
- **rules:** *baseline* de regras fixas, sem LLM, sem memória de turno e sem preenchimento da FP.
- **live:** o agente ReAct com o modelo real, executando o ciclo completo com as dez ferramentas do sistema.

No executor *live*, o operador é simulado por um roteiro. Ele confirma com `s` quando a pergunta traz um valor proposto e fornece um valor padrão por nome de campo quando a pergunta pede um dado (por exemplo, número do ticket, placa ou zona). Perguntas que não se enquadram em nenhum desses casos recebem `s`. O operador simulado é cooperativo: sempre responde, e responde imediatamente. A ferramenta `acknowledge_warning` apenas registra a decisão do agente, sem alterar a planta, para que a medição não dependa de um modelo físico do equipamento. O relógio avança por comandos explícitos, e o cenário `CA01_step_advanced` avança 13 minutos antes do ciclo do agente, para que a transição de passo ocorra durante a leitura do estado.

### 4.1.4 Métricas e hipóteses

As métricas são as seguintes.

- **pass@1:** fração de execuções que satisfazem todos os critérios do cenário. Em cada cenário são 5 execuções; no total, 40.
- **pass^5:** indica se o cenário foi aprovado nas cinco execuções, o que mede confiabilidade e não apenas a chance média de acerto.
- **Latência:** duração do ciclo (média, desvio padrão e percentil 95 pelo método do posto mais próximo) e duração de cada chamada ao modelo.
- **Tokens e custo:** tokens de entrada (com e sem acerto de cache), de saída e de raciocínio, e custo estimado com a tabela de preços da API consultada em 8 de novembro de 2026 \cite{deepseek2026pricing}.
- **Alertas falsos:** notificações de aviso ou crítico que não correspondem a nenhuma expectativa do cenário.
- **Violações de confirmação humana:** gravações na FP sem uma pergunta ao operador sobre o mesmo campo, conferidas por auditoria externa ao agente.
- **Taxonomia de falhas:** classificação manual dos traces das execuções reprovadas.

As hipóteses de avaliação são as de `docs/METHODOLOGY.md`. **H1:** o replay aprova pelo menos 90% dos oito cenários. **H2:** o *baseline* de regras perde para o replay nos eixos de antiduplicação de alertas e de preenchimento da FP. **H3:** o agente com o modelo real obtém resultado superior ao do *baseline* de regras nos mesmos cenários.

### 4.1.5 Procedimento e iteração do avaliador

A avaliação completa foi executada duas vezes. Na primeira (v1), 24 das 40 execuções foram aprovadas (60%), mas a análise dos traces mostrou que três cenários falhavam por defeitos do próprio avaliador, e não por decisões do agente. O cenário `CA02_no_duplicate` não declarava o processo em foco da cadeia (`chain_focus`), como os demais cenários de alerta, e portanto o estado inicial não era o pretendido. O operador simulado respondia `s` a perguntas de texto livre em `CA01_section_d`. E em `CA01_step_advanced` o avanço do relógio ocorria antes do ciclo, de modo que o agente nunca observava a transição como evento. Os três defeitos foram corrigidos no avaliador e nas definições dos cenários. Nem o *prompt* do agente nem as ferramentas foram alterados. A segunda execução (v2) é a apresentada nas seções seguintes, e os arquivos da v1 foram preservados.

Essa iteração é reportada porque é uma forma de aprendizado sobre o conjunto de teste (Seção 4.7), e porque ilustra uma dificuldade metodológica da avaliação de agentes: o resultado depende tanto do agente quanto da qualidade do ambiente que o avalia.

---

## 4.2 Verificação determinística: replay e *baseline*

O executor *replay* aprovou os oito cenários (8/8, 100%), o que satisfaz H1, cujo limiar era 90%. O módulo de avaliação da Folha de Processo obteve precisão e revocação de 1,0 nos campos esperados dos cenários de FP, e a verificação dos fragmentos de IT indexados cobriu as 20 consultas de referência (20/20). Esses números mostram que as ferramentas, a simulação, a FP e a memória de turno sustentam o comportamento esperado quando a trajetória correta é seguida. Eles **não** medem se o modelo escolheria essa trajetória.

O *baseline* de regras aprovou 4 dos 8 cenários (50%). Os quatro reprovados são os que exigem capacidades que ele não possui por desenho: `CA01_fp_auto` e `CA01_section_d` (nenhum campo da FP é gravado), `CA01_step_advanced` (não há notificação de transição de passo) e `CA02_no_duplicate` (não há supressão registrada). Isso é coerente com H2: a memória de turno e o fluxo de preenchimento da FP são os eixos em que a alternativa sem estado perde. O Quadro 10 apresenta os três executores lado a lado.

---

## 4.3 Avaliação com o modelo real

O agente com o modelo real aprovou 29 das 40 execuções, o que dá um pass@1 de **72,5%** (intervalo de confiança de 95% de Wilson: 57,2% a 83,9%). Não houve erro de API nem erro de ferramenta em nenhuma das 436 chamadas ao modelo. O Quadro 10 detalha o resultado por cenário.

**Quadro 10 – Aprovação por cenário e executor**

| Cenário | replay | rules | live v1 (pass@1) | live v2 (pass@1) | live v2 (aprovadas/5) | pass^5 (v2) |
|---|---|---|---|---|---|---|
| `CA01_manual_a2` | aprovado | aprovado | 100% | 100% | 5/5 | sim |
| `CA01_step_advanced` | aprovado | reprovado | 0% | 100% | 5/5 | sim |
| `CA01_fp_auto` | aprovado | reprovado | 80% | 40% | 2/5 | não |
| `CA01_section_d` | aprovado | reprovado | 0% | 0% | 0/5 | não |
| `CA02_bearing_warning` | aprovado | aprovado | 100% | 100% | 5/5 | sim |
| `CA02_no_duplicate` | aprovado | reprovado | 0% | 40% | 2/5 | não |
| `CA03_oil_overheat` | aprovado | aprovado | 100% | 100% | 5/5 | sim |
| `CA07_idle` | aprovado | aprovado | 100% | 100% | 5/5 | sim |
| **Total** | **8/8** | **4/8** | **60% (24/40)** | **72,5% (29/40)** | **29/40** | **5 de 8** |

Fonte: elaborado pelo autor, a partir de `report.json`, `live_report_v1.json` e `live_report.json`.

A Figura 7 mostra a mesma comparação entre as duas execuções do avaliador.

![Figura 7 – pass@1 por cenário nas execuções v1 e v2 do avaliador](figuras/fig07_pass_por_cenario.png)

**Figura 7 – Taxa de aprovação (pass@1) por cenário, antes (v1) e depois (v2) das correções do avaliador.** Fonte: elaborado pelo autor.

Três observações sustentam a leitura dos números.

Primeiro, o agente foi **perfeito em cinco cenários** (pass^5 verdadeiro), entre eles os que dependem de decisão do modelo: transição de passo (5/5), aviso do mancal (5/5) e superaquecimento do óleo (5/5). Nesses cenários a notificação correta foi emitida em todas as execuções, e a distinção entre estado normal e aviso, que vem da ferramenta `sensors`, foi respeitada.

Segundo, o resultado depende da composição do conjunto. Excluindo os dois cenários cujos critérios não examinam o agente (`CA01_manual_a2` e `CA07_idle`, Seção 4.1.2), o pass@1 é de 63,3% (19 de 30 execuções; intervalo de 95%: 45,5% a 78,1%). O valor de 72,5% é, portanto, um limite superior favorável, e o valor de 63,3% é a medida mais conservadora do comportamento do agente.

Terceiro, em três dos quatro cenários em que o *baseline* reprovou, o agente aprovou ao menos duas das cinco execuções; no quarto (`CA01_section_d`), o agente também reprovou. Em nenhum cenário o *baseline* superou o agente. A Seção 4.6 discute o que isso significa para H3.

---

## 4.4 Custo e latência

### 4.4.1 Tokens e custo

O Quadro 11 apresenta o consumo médio por execução e o custo estimado por ciclo. O custo foi calculado a partir dos tokens informados pela API em cada chamada e da tabela de preços do modelo Flash, consultada em 8 de novembro de 2026 \cite{deepseek2026pricing}. Como `deepseek-reasoner` não consta mais da tabela, assumiu-se que é cobrado na tarifa do modelo que a API informa ter respondido (`deepseek-flash`). Trata-se de uma suposição declarada. O custo é uma **estimativa** a partir dos tokens, e não o valor de uma fatura.

**Quadro 11 – Consumo e custo estimado por cenário (médias por execução)**

| Cenário | Chamadas ao modelo | Tokens totais | Custo por ciclo, pico (US$) | Custo por ciclo, fora do pico (US$) |
|---|---|---|---|---|
| `CA01_manual_a2` | 5,8 | 82.477 | 0,0034 | 0,0017 |
| `CA01_step_advanced` | 7,6 | 116.449 | 0,0063 | 0,0032 |
| `CA01_fp_auto` | 5,0 | 70.221 | 0,0042 | 0,0021 |
| `CA01_section_d` | 16,0 | 288.324 | 0,0093 | 0,0047 |
| `CA02_bearing_warning` | 11,0 | 178.997 | 0,0068 | 0,0034 |
| `CA02_no_duplicate` | 22,0 | 366.215 | 0,0077 | 0,0039 |
| `CA03_oil_overheat` | 12,2 | 197.634 | 0,0073 | 0,0037 |
| `CA07_idle` | 7,6 | 110.930 | 0,0035 | 0,0018 |
| **Média geral** | **10,9** | **176.406** | **0,0063** | **0,0031** |

Fonte: elaborado pelo autor, a partir de `live_report.json`.

Alguns pontos merecem destaque. O custo total das 40 execuções foi de US$ 0,28 pela tarifa de horário de pico e de US$ 0,14 pela tarifa fora do pico; a execução ocorreu em um domingo, de modo que, pela regra de horários da tabela, todas as execuções estão na faixa fora do pico, e o valor de US$ 0,14 é o que mais se aproxima do custo real. Cada execução consumiu em média 173.346 tokens de entrada, 3.060 de saída e 1.229 de raciocínio. O volume de entrada é alto porque o histórico completo é reenviado ao modelo a cada passo do ciclo; 95,4% desses tokens foram servidos pelo cache de prompt da API, que cobra uma fração do preço. Sem o cache, o mesmo volume de entrada custaria cerca de US$ 2,08 pela tarifa de pico (6.933.839 tokens a US$ 0,30 por milhão), cerca de sete vezes o custo total de US$ 0,28 pela mesma tarifa. O cache é, portanto, determinante para a viabilidade econômica de um ciclo que reenvia o contexto a cada minuto.

As execuções reprovadas foram mais caras que as aprovadas: 14,5 chamadas em média contra 9,6, e US$ 0,0094 contra US$ 0,0062 por execução, pela tarifa de pico. Isso é esperado, porque as reprovações mais frequentes estão associadas ao esgotamento do limite de passos (Seção 4.5).

Para dimensionar o custo de operação, o Quadro 12 projeta o gasto de um turno de 8 horas com ciclos a cada 60 segundos (480 ciclos). A projeção é uma **estimativa** e assume que cada ciclo custa o mesmo que o ciclo médio medido. Os dois limites usam o ciclo ocioso (`CA07_idle`), o mais barato, e o ciclo médio geral.

**Quadro 12 – Estimativa de custo por turno de 8 horas (480 ciclos)**

| Hipótese de custo por ciclo | Pico (US$) | Fora do pico (US$) |
|---|---|---|
| Ciclo ocioso (`CA07_idle`) | 1,70 | 0,85 |
| Ciclo médio geral | 3,01 | 1,51 |

Fonte: elaborado pelo autor. Estimativa a partir de `live_report.json`; não é medição de operação.

A ordem de grandeza é de poucos dólares por turno. A projeção, porém, não considera ciclos com muitos eventos nem variação de preço, e supõe que todos os ciclos são completos, o que o disparo por eventos poderia reduzir.

### 4.4.2 Latência

A duração média de um ciclo foi de 41,7 s (desvio padrão de 26,6 s), com percentil 95 de 67,9 s e máximo de 178,5 s, medidos sobre 45 ciclos. Cada chamada individual ao modelo levou em média 2,7 s (percentil 95: 5,5 s). Como uma execução encadeia de 3 a 27 chamadas (médias por cenário de 5 a 22), a latência do ciclo é dominada pelo número de passos e não pela latência de cada chamada. A Figura 8 mostra a distribuição por cenário.

![Figura 8 – distribuição da latência por ciclo](figuras/fig08_latencia_por_ciclo.png)

**Figura 8 – Latência por ciclo em cada cenário, com o intervalo de referência de 60 s.** Fonte: elaborado pelo autor.

Em 39 dos 45 ciclos (87%) o tempo ficou abaixo do intervalo de 60 s configurado para o disparo periódico, e em 31 ficou acima de 30 s. Seis ciclos excederam 60 s. O pior caso (178,5 s, em `CA02_no_duplicate`) foi um valor isolado: o segundo ciclo do mesmo cenário levou 30,6 s. Quando o ciclo é mais longo que o intervalo, o temporizador do agente insere o próximo evento na fila e o processamento segue em ordem, o que pode atrasar a detecção do estado seguinte. Para um alarme de processo mineral, cuja dinâmica é de minutos, essa ordem de grandeza é tolerável. O resultado, porém, não autoriza o uso em eventos cuja janela de resposta seja de segundos, e a latência medida inclui a variabilidade do provedor naquela data.

---

## 4.5 Análise qualitativa

### 4.5.1 Taxonomia das falhas

Das 40 execuções, 11 foram reprovadas. A análise dos traces permitiu agrupá-las em três modos de falha, apresentados no Quadro 13.

**Quadro 13 – Modos de falha das 11 execuções reprovadas**

| Modo de falha | Cenário | Execuções | Evidência no trace | Natureza |
|---|---|---|---|---|
| Preenchimento da FP interrompido por limite de passos | `CA01_section_d` | 5 | Todas usaram 16 chamadas; só a linha 1 da seção D foi aberta; 4 sinalizaram o limite | Orçamento de passos |
| Omissão de ação proativa | `CA01_fp_auto` | 3 | Ciclos curtos (3 a 4 chamadas) que reportam o passo A.2 sem consultar a FP nem chamar `fill_fp_field` | Decisão do agente |
| Reapresentação do alerta não exercitada | `CA02_no_duplicate` | 3 | O aviso foi emitido uma única vez; o agente não tentou notificá-lo de novo no segundo ciclo | Critério do cenário |

Fonte: elaborado pelo autor, a partir de `live_report.json` e de `scripts/analyze_live.py`.

**Preenchimento interrompido por limite de passos.** O cenário `CA01_section_d` apresenta três caminhões simultâneos. Em todas as cinco execuções o agente abriu a linha 1 da seção D e a preencheu campo a campo, perguntando ao operador, gravando e notificando a cada campo, e esgotou o orçamento de 16 passos antes de abrir as linhas 2 e 3. O comportamento é consistente com o protocolo de confirmação por campo (Seção 3.8.2): cada campo custa ao menos três chamadas de ferramenta. O agente não errou o procedimento, mas o procedimento não cabe no orçamento de um ciclo quando há três linhas a preencher. A reprovação em 5/5 execuções indica um limite de projeto e não variabilidade do modelo: serão necessárias uma estratégia de preenchimento em lotes, a continuação do trabalho no ciclo seguinte ou um orçamento maior de passos.

**Omissão de ação proativa.** Em `CA01_fp_auto`, o agente que aprovou (2 de 5) chamou `get_fp_status`, identificou o campo do DDS como acionável e conduziu o fluxo de confirmação. Nas três execuções reprovadas, o ciclo foi encerrado após `monitor_process` e `get_current_time` (em uma delas, também após notificar a transição de passo), com um resumo correto do estado, sem verificar a FP. Esse é o único modo de falha que depende de uma decisão discricionária do modelo, e ele ocorre com temperatura baixa (0,1), o que indica que a variabilidade vem do próprio modelo. Na execução v1 do mesmo cenário, o agente aprovou 4 de 5, o que reforça que a taxa verdadeira é incerta com n = 5.

**Reapresentação do alerta não exercitada.** O critério de `CA02_no_duplicate` exige que o agente tente notificar de novo o mesmo aviso no segundo ciclo e que a memória de turno suprima a tentativa. Nas três execuções reprovadas, o agente emitiu o aviso no primeiro ciclo e **não o repetiu** no segundo. O resultado observável, a ausência de alerta duplicado, é o desejado, e nenhuma das cinco execuções do cenário produziu alerta duplicado. A reprovação resulta de o critério medir o acionamento do mecanismo de supressão e não o resultado final. Contando como aprovadas essas três execuções, o pass@1 geral subiria para 80% (32/40; intervalo de 95%: 65,2% a 89,5%). Essa é uma leitura complementar; o critério pré-definido (e, portanto, o número de 72,5%) foi mantido para não alterar o avaliador depois de conhecer os resultados.

### 4.5.2 Observações transversais

Além dos modos de falha, a auditoria de comportamento identificou três pontos.

Houve **um alerta classificado como falso**, em `CA01_step_advanced` (execução 4). Depois de tratar a transição de passo, o agente consultou os sensores do CA02 por iniciativa própria e notificou o aviso do mancal a 71 °C. O valor existe na planta simulada, de modo que o alerta é factualmente correto, mas está fora do que o cenário esperava, e por isso foi contado como falso pelo critério estrito. O resultado sugere que o contador de alertas falsos precisa distinguir alerta infundado de alerta fora do escopo do cenário.

Houve **uma violação do protocolo de confirmação humana**, em `CA01_section_d` (execução 4). O agente reuniu quatro campos da linha 1 (ticket, placa, zona e horário de chegada) em uma única pergunta ao operador e, em seguida, gravou o campo do ticket. O operador foi consultado, mas a pergunta não era específica do campo gravado, e a auditoria, que cruza cada gravação com uma pergunta sobre o mesmo campo, a contou como violação. Trata-se, portanto, de uma confirmação em lote e não de uma gravação sem consulta, mas o caso é relevante porque a camada de persistência verifica apenas o valor lógico `operator_confirmed`, informado pelo próprio modelo, e não cruza a gravação com a pergunta feita ao operador. A auditoria externa, que foi o que detectou o caso, é uma contramedida possível, e a Seção 5.4 a inclui entre os trabalhos futuros.

Houve **inconsistência na decisão sobre avisos ambíguos**. A ferramenta `acknowledge_warning` foi chamada 19 vezes, com a ação `resolve` em 15 e `bypass` (aceitar o aviso e seguir) em 4. Em todas as execuções, o operador simulado respondeu `s` a perguntas que ofereciam duas opções ("resolvido" ou "seguir"), uma resposta ambígua. O agente, perante a mesma resposta, registrou decisões diferentes. Em um dos traces (Seção 4.5.3), perguntou duas vezes e, diante da repetição da resposta ambígua, registrou o aviso como aceito. Em outra execução, decidiu não registrar nenhuma ação e manter o aviso em aberto. O segundo comportamento é o mais seguro. Esse achado é um dos mais importantes da avaliação para um sistema industrial: **a decisão de aceitar um aviso de equipamento não deveria ser inferida de uma resposta ambígua**, e o contrato da pergunta ao operador deve ser de escolha fechada.

### 4.5.3 Traces reais

Dois traces completos foram exportados em HTML (`docs/examples/live/`) a partir de execuções aprovadas.

No trace de `CA02_bearing_warning` (execução 1), o agente iniciou o ciclo com `monitor_process`, consultou os sensores do CA02 e identificou a leitura de 71 °C acima da faixa esperada de 0 a 65 °C. Consultou a FP e o horário, notificou o operador com o aviso (citando o limite de 45 °C da pré-operação) e perguntou se o aviso havia sido tratado ou aceito. Diante da resposta ambígua, repetiu a pergunta, conferiu novamente os sensores, registrou a decisão como aceitação do aviso e passou ao preenchimento do campo `Data` da FP, com o valor proposto pelo relógio do sistema e confirmação do operador. O ciclo terminou com um resumo contendo o estado do mancal, a decisão registrada e a recomendação de acompanhamento. O trace mostra o encadeamento de leitura, decisão, comunicação e registro com confirmação, que a arquitetura se propõe a garantir, e também a decisão discutida na Seção 4.5.2.

No trace de `CA01_fp_auto` (execução 1), o agente identificou a transição A.1 → A.2, notificou o operador, consultou a FP e propôs ao operador o preenchimento da `Data` (12/07/2026, origem no relógio do sistema) e do campo de checklist do DDS, gravou os dois campos com `operator_confirmed=true` apenas após as respostas e notificou o que foi gravado. É o fluxo completo previsto na Figura 6 do Capítulo 3.

---

## 4.6 Discussão

**O que os resultados sustentam.** H1 e H2 são sustentadas pelos resultados da Seção 4.2. A infraestrutura determinística produz o comportamento esperado em 8/8 cenários, e o *baseline* sem estado perde justamente nos eixos de memória de turno e de FP. Esses dois resultados, porém, tratam da arquitetura e não do modelo. H3 é sustentada em sentido fraco: o agente com o modelo real obteve pass@1 de 72,5% contra 50% do *baseline*, e em nenhum cenário o *baseline* superou o agente. Dois fatores impedem uma afirmação mais forte. A comparação envolve um *baseline* determinístico executado uma vez por cenário e um agente executado cinco vezes, e o *baseline* é fraco por desenho. Além disso, o agente não é confiável em todos os cenários: pass^5 é verdadeiro em 5 de 8, e a taxa de 63,3% nos cenários que examinam o agente mostra que uma parte relevante dos acertos do conjunto vem de critérios independentes do modelo.

**Relação com a literatura do Capítulo 2.** Os resultados confirmam, em escala reduzida, três tendências dos trabalhos relacionados. A primeira é a viabilidade do padrão ReAct para dados industriais \cite{yao2023react,rayfield2025reactiiot}: em 436 chamadas, nenhuma gerou erro de ferramenta, e o agente respeitou o contrato das dez ferramentas em todas as execuções. A segunda é a necessidade de restringir o modelo com verificações determinísticas fora dele \cite{schall2026safellm}: os modos de falha mais graves (aceitação de aviso por resposta ambígua e gravação sem pergunta estruturada) escaparam justamente onde a verificação depende do próprio modelo, e não do código. A terceira é a dificuldade de avaliar agentes em tarefas industriais com benchmarks reprodutíveis \cite{patel2026assetopsbench}. A iteração entre v1 e v2 mostrou que defeitos do avaliador podem produzir diferenças de 12,5 pontos percentuais no resultado, sem qualquer mudança no agente.

**Relação com os critérios comparativos.** Entre os critérios C1 a C8 do Quadro 1, a avaliação sustenta empiricamente C2 (ciclo autônomo: o agente agiu sem consulta prévia do operador, embora o ciclo tenha sido disparado pelo avaliador e não pelo temporizador), C3 (*tool calling*, sem erros de contrato), C5 (confirmação humana, com a ressalva da violação observada), C7 (memória de antiduplicação, sem nenhum alerta duplicado entre as cinco execuções do cenário correspondente) e C8 (avaliação contra *baseline*). C4 (RAG com citação) foi verificado apenas na indexação (20/20 consultas), e a qualidade da resposta do modelo a partir do trecho recuperado não foi medida; C6 (a IT como roteiro) é verificado pelos cenários de transição de passo, e o desempenho do agente nele (5/5) é o resultado mais direto a favor da tese central do trabalho.

**Viabilidade de operação.** O custo estimado (Quadro 12) e a latência (Figura 8) indicam que a abordagem é economicamente e temporalmente viável para o monitoramento de um processo cuja dinâmica é de minutos. As duas medidas, porém, foram feitas sobre cenários curtos e uma planta simulada, e não permitem extrapolar para um turno real.

**Limites do que foi medido.** Este capítulo não afirma que o agente é adequado para operação sem supervisão. Os resultados mostram que, em um conjunto pequeno de cenários escritos pelo autor, o agente acerta a maior parte das decisões, falha de maneiras que podem ser caracterizadas (limite de passos, omissão proativa, critério restritivo) e apresenta pelo menos um comportamento, a aceitação de aviso por resposta ambígua, que exige correção antes de qualquer uso real.

---

## 4.7 Ameaças à validade

**Quadro 14 – Ameaças à validade e mitigação**

| Ameaça | Efeito possível | Mitigação ou tratamento |
|---|---|---|
| Simulação em lugar de planta real | Sensores e passos vêm de arquivos YAML e JSON, não de OPC-UA ou de um sistema de controle | Escopo declarado como prova de conceito; trabalho futuro (Seção 5.4) |
| Poucas execuções (n = 5 por cenário) | Intervalos de confiança largos; taxas por cenário são pouco precisas | Intervalo de Wilson apresentado no resultado geral; pass^5 mostrado ao lado de pass@1 |
| Cenários e critérios escritos pelo autor | Viés a favor dos comportamentos esperados pelo autor | Critérios publicados no repositório; análise de sensibilidade com e sem cenários que não examinam o agente |
| Correção do avaliador entre v1 e v2 | Aprendizado sobre o conjunto de teste | Registro integral da iteração; v1 preservada; *prompt* e ferramentas intocados |
| Operador simulado cooperativo | Resposta sempre imediata e sem erro; um operador real pode demorar, errar ou ignorar | Limitação declarada; avaliação com operadores reais como trabalho futuro |
| `acknowledge_warning` apenas registra | O efeito físico da decisão não é medido | Declarada; foco na decisão do agente |
| Modelo servido sob nome legado | `deepseek-reasoner` foi servido como `deepseek-flash`; os resultados valem para esse modelo nessa data | Nome informado pela API registrado em cada execução; texto distingue os dois nomes |
| Custo estimado e não faturado | A suposição de tarifa e o horário afetam o valor | Fonte e data da tabela citadas; custo apresentado em pico e fora do pico |
| *Baseline* fraco | A vantagem do agente sobre as regras é superestimada | Declarado; H3 formulada em sentido fraco |
| Variabilidade do provedor | Latência e comportamento podem mudar em outra data | Execução em uma única sessão, com data registrada |
| Um único modelo | Resultados não generalizam para outros modelos | Escopo declarado; comparação entre modelos como trabalho futuro |
| Ausência de camada de *guardrails* | Falhas de segurança e de política não foram medidas além da auditoria de confirmação | Declarada; trabalho futuro |

Fonte: elaborado pelo autor.

Em síntese, os resultados são evidência de viabilidade técnica em condições controladas, e não de desempenho em operação. O capítulo seguinte retoma as conclusões e as limitações do trabalho.
