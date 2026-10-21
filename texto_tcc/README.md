# Textos do TCC

Rascunhos para revisão dos capítulos 2 e 3 da monografia e a bibliografia correspondente.

| Arquivo | Conteúdo |
|---|---|
| [02_pesquisa.md](02_pesquisa.md) | Capítulo 2 (Pesquisa): procedimento de pesquisa, fundamentação tecnológica, trabalhos relacionados, análise comparativa e decisões de projeto |
| [03_desenvolvimento_arquitetura.md](03_desenvolvimento_arquitetura.md) | Capítulo 3 (Desenvolvimento e Arquitetura): requisitos, pilha tecnológica, arquitetura em camadas e descrição detalhada de cada componente |
| [referencias.bib](referencias.bib) | 38 referências em BibTeX, todas citadas no texto |

## Convenções

- **Citações:** `\cite{chave}` para citação entre parênteses e `\citeonline{chave}` para citação no corpo da frase (abnTeX2 com `abntex2cite`). Todas as chaves usadas no texto existem no `.bib`, e todas as entradas do `.bib` são citadas.
- **Diagramas:** blocos Mermaid. Para o LaTeX, exporte cada um como PDF ou PNG (por exemplo, em [mermaid.live](https://mermaid.live) ou com `mmdc` do `@mermaid-js/mermaid-cli`) e insira com `\includegraphics`. A legenda sugerida está logo abaixo de cada diagrama.
- **Quadros:** tabelas Markdown com título e fonte no padrão ABNT. No LaTeX, use o ambiente `quadro` do abnTeX2 quando o conteúdo for textual e `table` quando for numérico.
- **Numeração:** figuras (1 a 6) e quadros (1 a 7) estão numerados na ordem em que aparecem. Se houver figuras ou quadros na Introdução, ajuste a numeração.

## Referências por período

- **2021 a 2026:** 36 de 38 entradas (95%).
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
10. Seção 3.11: incluir o trace HTML `docs/examples/trace_CA02_warning.html` como figura ou anexo.
11. Seção 3.12: registrar como limitação a ausência de uma camada transversal de *guardrails*, se isso se mantiver no corte final.
12. Seção 3.13.2: se houver sessões com o modelo real antes da entrega, registrar o procedimento e o tamanho da amostra.

## Próximos capítulos sugeridos

O Capítulo 3 remete ao capítulo de Resultados. Os materiais de partida já estão no repositório: [docs/RESULTS.md](../docs/RESULTS.md) (números da avaliação), [docs/METHODOLOGY.md](../docs/METHODOLOGY.md) (protocolo e ameaças à validade) e [docs/LIMITATIONS.md](../docs/LIMITATIONS.md) (limitações e trabalhos futuros).
