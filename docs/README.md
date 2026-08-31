# Documentação acadêmica (E12)

Cinco peças em Markdown, em português, para colar na monografia. Diagramas em Mermaid (sem PNG no git). Resultados de eval são **replay vs rules**, não ReAct live.

| Documento | Conteúdo |
|-----------|----------|
| [ARCHITECTURE.md](ARCHITECTURE.md) | Camadas, Mermaid (componentes, ReAct, tick IT, RAG, FP HITL), sequência banca CA02 |
| [METHODOLOGY.md](METHODOLOGY.md) | H1/H2 testáveis; H3 live = futuro; 8 gold; ameaças (replay ≠ LLM) |
| [RESULTS.md](RESULTS.md) | Números de `run_eval.py --actor both`; traces HTML |
| [DEMO_SCRIPT.md](DEMO_SCRIPT.md) | Roteiro 15–20 min + plano B sem API |
| [LIMITATIONS.md](LIMITATIONS.md) | Simulação, DeepSeek, G3=replay, E9, futuros |

Traces committed:

- [examples/trace_CA02_warning.html](examples/trace_CA02_warning.html)
- [examples/trace_CA01_fp.html](examples/trace_CA01_fp.html)

Como reproduzir a tabela de resultados:

```bash
python scripts/run_eval.py --actor both
```

Demo ao vivo: `python main.py --mode operador --plant banca --dashboard`. Spec do corte: [`specs/2026-08-29-e12-documentacao.md`](../specs/2026-08-29-e12-documentacao.md).

Reunião com o professor (tools + operador + furos): spec [`specs/2026-08-30-tools-e-operacao.md`](../specs/2026-08-30-tools-e-operacao.md) e slides [`slides/professor.html`](slides/professor.html) (abrir no browser, setas).
