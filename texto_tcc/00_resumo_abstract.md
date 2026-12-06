# Resumo e Abstract (proposta de substituição)

Texto para colar no projeto LaTeX no lugar do Resumo e do Abstract atuais. Os números vêm de `docs/examples/live/live_report.json` (avaliação de 2026-11-08). As palavras-chave são sugestões; ajuste-as ao padrão da universidade.

## Resumo

Operações de beneficiamento de ouro seguem Instruções de Trabalho (ITs) e registram a execução em Folhas de Processo (FPs), tarefas que dependem da atenção contínua de operadores. Este trabalho apresenta o Árgos, um agente autônomo baseado no padrão ReAct que acompanha uma planta simulada de dez processos de beneficiamento, usa a IT como roteiro executável, consulta os procedimentos por recuperação de trechos com citação da fonte e registra a FP somente com confirmação do operador. O modelo de linguagem decide quais ferramentas usar, enquanto um código determinístico executa a simulação, calcula o estado dos sensores, suprime alertas repetidos e exige a confirmação humana. O agente foi avaliado em oito cenários de referência, com cinco execuções cada, usando o modelo de raciocínio da DeepSeek por meio da API, e comparado a uma verificação determinística (replay, 8 de 8 cenários) e a um *baseline* de regras fixas (4 de 8). O agente foi aprovado em 29 de 40 execuções (72,5%; 63,3% nos cenários cujos critérios examinam o agente), com aprovação nas cinco repetições em 5 dos 8 cenários. O ciclo levou em média 41,7 s e custou entre US$ 0,003 e US$ 0,006 em estimativa. A análise das falhas identificou um limite de passos no preenchimento de várias linhas da FP, uma omissão proativa do modelo e um critério restritivo do avaliador, e mostrou que a decisão sobre avisos a partir de respostas ambíguas não deve ser delegada ao modelo. Os resultados indicam a viabilidade da abordagem em condições controladas, e não o desempenho em operação real.

**Palavras-chave:** agentes de linguagem; ReAct; beneficiamento de ouro; humano no loop; geração aumentada por recuperação; avaliação de agentes.

## Abstract

Gold processing operations follow Work Instructions and record execution in Process Sheets, tasks that depend on the continuous attention of operators. This work presents Árgos, an autonomous agent based on the ReAct pattern that follows a simulated plant of ten gold-processing procedures, uses the Work Instruction as an executable script, retrieves procedure passages with source citation, and writes the Process Sheet only after operator confirmation. The language model decides which tools to use, while deterministic code runs the simulation, computes sensor states, suppresses repeated alerts, and requires human confirmation. The agent was evaluated on eight reference scenarios with five runs each, using a DeepSeek reasoning model through its API, and compared with a deterministic replay (8 of 8 scenarios) and a fixed-rule baseline (4 of 8). The agent passed 29 of 40 runs (72.5%; 63.3% on the scenarios whose criteria examine the agent), and passed all five repetitions in 5 of 8 scenarios. A cycle took 41.7 s on average and had an estimated cost between US$ 0.003 and US$ 0.006. Failure analysis found a step limit when filling several sheet rows, a proactive omission by the model, and a restrictive evaluation criterion, and showed that decisions about warnings should not be inferred from ambiguous operator answers. The results indicate feasibility under controlled conditions, not performance in real operation.

**Keywords:** language agents; ReAct; gold processing; human-in-the-loop; retrieval-augmented generation; agent evaluation.

## Ajustes sugeridos na Introdução

1. **Objetivo específico 6:** o item do modelo (*template*) está sem conteúdo. Remova-o, ou, se quiser seis objetivos, use: "Avaliar o agente em execução real, com repetições, medindo taxa de acerto, latência e custo contra um *baseline*." (já atendido pelo Capítulo 4).
2. **Erros de digitação:** "autônimos" deve ser "autônomos", e "ReAact" deve ser "ReAct".
3. **Modelo e ciclo:** onde o texto disser "DeepSeek-R1" como o modelo do agente, troque por "modelo de raciocínio da DeepSeek (`deepseek-reasoner`)". Onde disser que o agente age "a cada 60 s", troque por "ciclos disparados por um temporizador de 60 s ou por eventos do operador", que é o que o código faz (Seção 3.4.1).
4. **Mapa dos capítulos:** acrescente a menção ao Capítulo 4 (Resultados e Discussão) e ao Capítulo 5 (Conclusão).
