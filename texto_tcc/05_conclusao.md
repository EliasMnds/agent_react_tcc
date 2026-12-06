# 5 Conclusão

Este trabalho propôs e avaliou o Árgos, um agente autônomo baseado no padrão ReAct que monitora uma planta simulada de beneficiamento de ouro, acompanha a execução das Instruções de Trabalho (ITs), consulta a documentação operacional com citação da fonte e registra a Folha de Processo (FP) mediante confirmação do operador. Este capítulo sintetiza o que foi feito e o que foi medido (Seção 5.1), registra as contribuições (Seção 5.2), declara as limitações (Seção 5.3), aponta trabalhos futuros (Seção 5.4) e encerra com as considerações finais (Seção 5.5).

---

## 5.1 Síntese e resposta aos objetivos

O objetivo geral foi construir e avaliar um agente ReAct capaz de apoiar o acompanhamento de processos da indústria do ouro, usando a IT como roteiro executável e mantendo o humano no ciclo de decisão. O Quadro 15 relaciona cada um dos objetivos específicos com o que foi entregue e com a evidência correspondente.

> [COMPLEMENTAR: alinhar a primeira coluna do Quadro 15 com a redação exata dos objetivos específicos da Introdução. Os cinco itens abaixo seguem o conteúdo dos capítulos 2 a 4 e podem exigir ajuste de ordem ou de verbo.]

**Quadro 15 – Objetivos específicos, entregas e evidências**

| Objetivo | O que foi entregue | Evidência | Atendimento |
|---|---|---|---|
| Mapear o estado da arte de agentes de linguagem e de RAG aplicados a processos industriais | Procedimento de pesquisa, oito critérios comparativos (C1 a C8) e identificação da lacuna: nenhum trabalho combina domínio mineral, ciclo autônomo, RAG, confirmação humana imposta e avaliação contra *baseline* (Capítulo 2, Quadro 1) | Capítulo 2 | Atendido |
| Projetar a arquitetura do agente a partir dos requisitos | Arquitetura em seis camadas, 12 requisitos funcionais e 6 não funcionais, rastreados até os componentes (Capítulo 3, Quadro 7) | Capítulo 3 | Atendido |
| Implementar o agente com ferramentas de contrato definido, simulação guiada pela IT e RAG com citação | Agente com dez ferramentas, motor de simulação que executa a IT, indexação por passo e citação no formato `IT_CA01.json · A.2` | Código; 20/20 consultas de referência com o fragmento esperado; 0 erros de ferramenta em 436 chamadas ao modelo | Atendido |
| Implementar o humano no loop e o registro da FP | Protocolo de confirmação por campo, bloqueio de gravação sem confirmação, memória de turno contra alertas repetidos | Replay 8/8 com precisão e revocação 1,0 nos campos da FP; nenhum alerta duplicado nas cinco execuções do cenário de antiduplicação | Atendido, com ressalvas (Seção 5.3) |
| Avaliar o agente contra um *baseline*, com métricas de acerto, custo e latência | Executor de avaliação com três atores, oito cenários, cinco execuções por cenário com o modelo real, custo e latência | pass@1 de 72,5% (63,3% nos cenários que examinam o agente) contra 50% das regras; custo estimado de US$ 0,0031 a US$ 0,0063 por ciclo; latência média de 41,7 s por ciclo | Atendido parcialmente: o agente supera o *baseline*, mas não é confiável em todos os cenários |

Fonte: elaborado pelo autor.

Os resultados permitem três conclusões, cada uma com seu alcance.

**A arquitetura funciona como projetada.** A infraestrutura determinística (ferramentas, simulação, FP e memória de turno) aprovou os oito cenários de referência e é o que sustenta os resultados do agente. O modelo de linguagem usou as dez ferramentas sem violar nenhum contrato de entrada ou saída ao longo de 40 execuções. A decisão de usar a IT como roteiro executável se mostrou acertada: o cenário que depende dela (avanço de passo e notificação de transição) foi aprovado em todas as execuções.

**O agente com o modelo real supera o *baseline*, mas ainda não é confiável.** O pass@1 foi de 72,5% em 40 execuções e a aprovação nas cinco repetições (pass^5) ocorreu em 5 dos 8 cenários. Em nenhum cenário o *baseline* superou o agente. Os três cenários em que o agente falhou produziram três diagnósticos distintos: um limite de projeto (o preenchimento campo a campo de três linhas da FP não cabe no orçamento de 16 passos), uma omissão proativa do modelo (o ciclo termina sem verificar a FP, em 3 de 5 execuções de um cenário) e um critério restritivo do avaliador (o alerta não foi repetido, o que impediu o acionamento da supressão, embora não tenha havido duplicação). Cada diagnóstico leva a uma ação diferente, e isso é um resultado em si: a avaliação identificou onde melhorar.

**O custo e a latência são compatíveis com o monitoramento de processos de dinâmica lenta.** O ciclo médio custou cerca de US$ 0,006 pela tarifa de horário de pico e US$ 0,003 fora do pico, e durou 41,7 s em média, com 87% dos ciclos abaixo do intervalo de 60 s. A estimativa de poucos dólares por turno de 8 horas depende de um cache de contexto que serviu 95,4% dos tokens de entrada. Esses valores foram medidos em uma planta simulada e não podem ser extrapolados para a operação real.

---

## 5.2 Contribuições

As contribuições do trabalho são de quatro naturezas.

1. **Um agente de referência para o domínio mineral.** A revisão do Capítulo 2 não encontrou trabalho anterior que combine, para o beneficiamento de ouro, agente ReAct com ciclo autônomo, consulta a procedimentos com citação, confirmação humana imposta pelo sistema e avaliação reprodutível contra *baseline*.
2. **A IT como roteiro de execução.** O motor de simulação deriva do procedimento os passos, os sensores esperados e os campos da FP, de modo que o procedimento determina o estado esperado do processo e não apenas o texto consultado.
3. **Um método de avaliação de agentes com o modelo real.** O executor de avaliação reúne cenários verificáveis, repetições, taxa de acerto por execução e por cenário, custo e latência, auditoria de confirmação humana e taxonomia de falhas, com código e relatórios versionados no repositório do projeto. O registro da iteração entre as duas execuções do avaliador (Seção 4.1.5) documenta os defeitos de ambiente que mascaram o comportamento do agente.
4. **Evidências empíricas, inclusive negativas.** O trabalho entrega medições de custo, de latência e de modos de falha de um agente com um modelo de raciocínio, e também achados que a literatura de agentes costuma omitir, como o efeito da ambiguidade das perguntas ao operador sobre decisões de segurança (Seção 4.5.2).

---

## 5.3 Limitações

As limitações abaixo delimitam o que os resultados permitem afirmar.

**Simulação em lugar de planta real.** A verdade operacional vem de um motor de simulação e de arquivos de IT, e não de um sistema de controle. Não há integração com OPC-UA, controladores programáveis ou historiador de dados. Os resultados mostram a viabilidade da arquitetura, e não o desempenho em operação.

**Amostra pequena e cenários do autor.** Foram usados oito cenários escritos pelo autor, com cinco execuções cada, em uma única planta e em uma única data. Os intervalos de confiança são largos (de 57,2% a 83,9% para o resultado geral), e dois dos oito cenários têm critérios que não examinam o agente. A amostra não representa a variedade de situações de uma operação de dez processos.

**Um único modelo, servido sob nome legado.** A avaliação usou `deepseek-reasoner`, que a API serviu como `deepseek-flash` na data do experimento. Os resultados não se generalizam para outros modelos, nem para o modelo descrito na literatura, e podem mudar quando o provedor atualizar o alias.

**Operador simulado cooperativo.** O operador do experimento responde sempre, imediatamente e sem erro. Um operador real pode demorar, errar, discordar ou ignorar um aviso. A interação humana, que é a hipótese central do desenho, foi testada apenas no sentido de que o agente pergunta e grava de acordo com a resposta.

**Confirmação humana verificada apenas pelo valor lógico.** A camada de persistência da FP recusa gravações sem `operator_confirmed=true`, mas esse valor é informado pelo próprio modelo, e o código não cruza a gravação com a pergunta feita ao operador. O comportamento correto depende, portanto, do *prompt* e da conduta do modelo, e a avaliação identificou um caso de pergunta em lote que a auditoria externa contou como violação.

**Decisão sobre avisos a partir de resposta ambígua.** A ferramenta `acknowledge_warning` registrou aceitação (*bypass*) de um aviso de equipamento em 4 de 19 chamadas, em situações em que a resposta do operador não distinguia entre "resolvido" e "seguir". Antes de qualquer uso em operação, esse ponto exige uma pergunta de escolha fechada e a recusa de respostas ambíguas.

**Limite de passos do ciclo.** O orçamento de 16 passos não comporta o preenchimento campo a campo de várias linhas da seção de caminhões. O cenário correspondente foi reprovado em todas as execuções.

**Ausência de camada de *guardrails*.** Não há uma camada transversal que limite o número de chamadas, recuse solicitações fora de escopo ou proteja dados pessoais. As falhas de segurança e de política não foram medidas além da auditoria de confirmação.

**Corpus de procedimentos em JSON.** A recuperação opera sobre trechos gerados a partir dos arquivos de IT. Os manuais em PDF não fazem parte do corpus, e a qualidade da resposta do modelo a partir do trecho recuperado, bem como a métrica de acerto dos trechos recuperados pela busca semântica, não foram medidas.

**Custo estimado e não faturado.** Os custos derivam dos tokens informados pela API e da tabela de preços consultada em 8 de novembro de 2026, com a suposição de que o nome legado do modelo é cobrado na tarifa do modelo que respondeu.

---

## 5.4 Trabalhos futuros

Os trabalhos futuros decorrem diretamente das limitações e dos diagnósticos do Capítulo 4, e estão ordenados por impacto esperado.

1. **Corrigir os três modos de falha medidos.** Para o limite de passos, avaliar o preenchimento em lote (uma pergunta cobrindo vários campos, com confirmação campo a campo no registro), a continuação do trabalho no ciclo seguinte e a elevação do orçamento de passos. Para a omissão proativa, avaliar alterações no *prompt* ou uma verificação obrigatória da FP ao detectar transição de passo. Para o critério restritivo, redefinir o cenário para medir o resultado (ausência de alerta duplicado) e, em separado, o acionamento da supressão. Cada alteração deve ser seguida de nova avaliação completa, com registro, como feito no Capítulo 4.
2. **Impor a confirmação humana no código.** Vincular cada gravação da FP a uma pergunta respondida pelo operador, no intermediador de entrada, em vez de confiar no valor lógico informado pelo modelo. Tornar a pergunta sobre avisos uma escolha fechada.
3. **Camada transversal de *guardrails*.** Limites de chamadas por ciclo, recusa de solicitações fora de escopo e proteção de dados, com métricas próprias.
4. **Avaliação com operadores reais.** Sessões com operadores da planta ou com estudantes da área, medindo tempo de resposta, erros de confirmação, aceitação do assistente e carga cognitiva, para além da avaliação com operador simulado.
5. **Mais cenários, mais execuções e mais modelos.** Ampliar o conjunto para os quinze cenários especificados originalmente, com mais de cinco execuções por cenário, e comparar modelos de raciocínio e modelos menores, inclusive modelos locais ou de borda \cite{wang2025edgellm}, que reduziriam a dependência de uma API externa.
6. **Integração com sistemas reais.** Substituir o motor de simulação por uma interface OPC-UA para leitura de sensores, mantendo o simulador como ambiente de teste.
7. **Avaliar a recuperação semântica.** Indexar os manuais em PDF, medir o acerto dos trechos recuperados (hit@k) e a fidelidade da resposta gerada, e verificar o efeito de respostas com alucinação \cite{huang2025hallucination}.
8. **Dimensionar o custo em operação.** Medir turnos completos e avaliar disparo orientado a eventos, reuso de contexto entre ciclos e modelos mais baratos para ciclos ociosos.

---

## 5.5 Considerações finais

A pergunta que motivou o trabalho foi se um agente de linguagem pode acompanhar, com autonomia limitada e supervisão humana, a execução de procedimentos de uma planta de beneficiamento de ouro. Os resultados sustentam uma resposta cautelosa. Em condições controladas, o agente identifica estados anormais, notifica o operador, consulta os procedimentos e registra informações com confirmação, a um custo de alguns milésimos de dólar por ciclo, e supera uma alternativa de regras fixas. Ao mesmo tempo, a avaliação com o modelo real mostrou que o desempenho é irregular entre cenários, que parte das falhas vem do projeto e não do modelo, e que há pontos (a decisão sobre avisos e a verificação da confirmação humana) que não devem ser delegados ao modelo sem uma contramedida no código.

Dois aprendizados metodológicos merecem registro. O primeiro é que a avaliação de agentes com modelos reais precisa de repetições e de análise dos traces: a execução única de um replay, que aprova 8 de 8 cenários, diz muito sobre a infraestrutura e quase nada sobre o modelo. O segundo é que o ambiente de avaliação faz parte do experimento e precisa ser avaliado: três defeitos do avaliador, e não do agente, produziram uma diferença de 12,5 pontos percentuais na primeira execução.

O sistema desenvolvido, o conjunto de cenários e os relatórios da avaliação estão disponíveis no repositório do projeto, o que permite reproduzir os resultados e estender o trabalho nas direções da Seção 5.4.
