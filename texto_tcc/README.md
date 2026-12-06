# Textos do TCC

Rascunhos para revisão dos capítulos 2 a 5 da monografia, proposta de Resumo/Abstract e a bibliografia correspondente.

| Arquivo | Conteúdo |
|---|---|
| [00_resumo_abstract.md](00_resumo_abstract.md) | Resumo e Abstract com os números reais da avaliação, e ajustes sugeridos na Introdução |
| [04_resultados.md](04_resultados.md) | Capítulo 4 (Resultados e Discussão): protocolo, verificação determinística, avaliação com o modelo real, custo e latência, análise de falhas, discussão e ameaças à validade |
| [05_conclusao.md](05_conclusao.md) | Capítulo 5 (Conclusão): síntese por objetivo, contribuições, limitações e trabalhos futuros |
| [figuras/](figuras/) | Figuras 7 e 8 do Capítulo 4 (PNG, geradas por `scripts/plot_live.py`) |
| [02_pesquisa.md](02_pesquisa.md) | Capítulo 2 (Pesquisa): procedimento de pesquisa, fundamentação tecnológica, trabalhos relacionados, análise comparativa e decisões de projeto |
| [03_desenvolvimento_arquitetura.md](03_desenvolvimento_arquitetura.md) | Capítulo 3 (Desenvolvimento e Arquitetura): requisitos, pilha tecnológica, arquitetura em camadas e descrição detalhada de cada componente |
| [referencias.bib](referencias.bib) | 39 referências em BibTeX, todas citadas no texto |

## Convenções

- **Citações:** `\cite{chave}` para citação entre parênteses e `\citeonline{chave}` para citação no corpo da frase (abnTeX2 com `abntex2cite`). Todas as chaves usadas no texto existem no `.bib`, e todas as entradas do `.bib` são citadas.
- **Diagramas:** blocos Mermaid. Para o LaTeX, exporte cada um como PDF ou PNG (por exemplo, em [mermaid.live](https://mermaid.live) ou com `mmdc` do `@mermaid-js/mermaid-cli`) e insira com `\includegraphics`. A legenda sugerida está logo abaixo de cada diagrama.
- **Quadros:** tabelas Markdown com título e fonte no padrão ABNT. No LaTeX, use o ambiente `quadro` do abnTeX2 quando o conteúdo for textual e `table` quando for numérico.
- **Numeração:** figuras (1 a 8) e quadros (1 a 15) estão numerados na ordem em que aparecem (capítulos 2 a 5). As figuras 7 e 8 são imagens PNG em `figuras/`. Se houver figuras ou quadros na Introdução, ajuste a numeração.

## Referências por período

- **2021 a 2026:** 37 de 39 entradas (95%).
- **Anteriores a 2021, mantidas por serem fundacionais:** Lewis et al. (2020), que propôs o RAG, e a norma ANSI/ISA-18.2 (2016), referência vigente em gestão de alarmes.
- **Literatura cinzenta:** documentação da API DeepSeek, especificação do MCP, texto técnico da Anthropic sobre agentes e páginas das bibliotecas (LlamaIndex, Chroma, FastAPI), todas com `urldate`.
- O artigo que já estava na pasta do TCC, Wang et al. (2025), sobre LLMs na borda, está no `.bib` como `wang2025edgellm` e é citado na Seção 2.2.1.

Os dados bibliográficos (autores, título, veículo, volume, páginas e DOI) foram conferidos nas páginas dos editores em 27/09/2026. Três trabalhos recentes estão citados como preprint do arXiv (MindRAG, SOPRAG e RAGuard). Antes da entrega, vale conferir se já saíram em versão publicada.

## Pendências para você complementar

Marcadas no texto como `> [COMPLEMENTAR: ...]`.

**Capítulo 2**

1. Seção 2 (abertura): decidir se "Trabalhos Relacionados" continua como 2.1, conforme o sumário atual, ou passa a ser a 2.3, como no texto.
2. Seção 2.1: se quiser, informar o número de resultados por base e quantos trabalhos foram lidos na íntegra.
3. Seção 2.2.7: vincular à terminologia da Introdução e descrever o uso real da IT e da FP na planta de referência.
4. Seção 2.3.4: citar iniciativas comerciais ou internas de copilotos industriais, se você conhecer alguma.
5. Seção 2.4: revisar as marcações do Quadro 1 após ler os artigos na íntegra.

**Capítulo 3**

6. Seção 3.1: informar a origem das Instruções de Trabalho (autoria, base técnica, validação).
7. Seção 3.6.1: incluir um trecho de um passo de `IT_CA01.json` como figura ou listagem.
8. Seção 3.8.3: incluir uma página do PDF da FP exportada.
9. Seção 3.10: incluir capturas de tela do terminal (modos operador e programador) e do painel web.
10. Seção 3.11: incluir um trace HTML como figura ou anexo. Há agora traces de execuções reais em `docs/examples/live/` (`trace_live_CA02_warning.html` e `trace_live_CA01_fp.html`), que são preferíveis aos de replay.
11. Seção 3.12: registrar como limitação a ausência de uma camada transversal de *guardrails*, se isso se mantiver no corte final.
12. ~~Seção 3.13.2~~: atualizada com o executor `live` e remetida ao Capítulo 4 (sem pendência).

**Capítulos 4 e 5 e partes soltas**

13. Quadro 15 (Capítulo 5): alinhar a primeira coluna com a redação exata dos objetivos específicos da Introdução.
14. Resumo e Abstract: substituir pelos textos de [00_resumo_abstract.md](00_resumo_abstract.md) e conferir as palavras-chave.
15. Introdução: remover ou preencher o objetivo específico 6 e corrigir "autônimos" e "ReAact" (detalhes em `00_resumo_abstract.md`).
16. Capítulo 4: incluir, como apêndice, o `docs/examples/live/live_summary.csv` e os dois traces HTML reais.
17. Se o modelo `deepseek-reasoner` for servido por outro nome no dia da defesa, repetir a avaliação (`python scripts/run_eval.py --actor live --runs 5`) e atualizar os números dos capítulos 4 e 5 e do Resumo.

## Sobras do template LaTeX (fora desta pasta)

O projeto LaTeX/Overleaf não está neste repositório. Antes da entrega, confira nele:

- Lista de abreviaturas e siglas com o nome "lauro cesar" do modelo original.
- Apêndices e anexos com texto *lorem ipsum*.
- Folha de aprovação com assinaturas "Professor Convidado" sem os nomes da banca.
- Resumo, Abstract e Introdução (ver itens 14 e 15).
- Quadros e figuras: renumerar se houver itens fora dos capítulos 2 a 5.

## Materiais de apoio

[docs/RESULTS.md](../docs/RESULTS.md) (números da avaliação, Seção 8 para o modelo real), [docs/METHODOLOGY.md](../docs/METHODOLOGY.md) (protocolo, ameaças à validade e Seção 7 sobre a avaliação live) e [docs/LIMITATIONS.md](../docs/LIMITATIONS.md) (limitações e trabalhos futuros).