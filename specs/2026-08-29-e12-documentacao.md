# Épico E12 — Documentação acadêmica (MVP)

| Campo | Valor |
|-------|-------|
| Data | 2026-08-29 |
| Status | snapshot |
| Escopo | Cinco Markdown em `docs/` + índice; 2 traces HTML; sem LaTeX, sem PNG, sem eval live |
| Predecessor | [`specs/2026-08-29-e10-ci.md`](2026-08-29-e10-ci.md) |

A monografia passa a ter texto colável: arquitetura (Mermaid), metodologia honesta (replay ≠ ReAct live), resultados do `run_eval.py --actor both`, roteiro de banca e limitações. O README da raiz continua operacional; estes ficheiros são o G10 deste corte.

Não há `results_to_latex.py`, rasterização de Mermaid no CI, nem afirmação de que o DeepSeek live passou 8/8. `token_cost` / `latency_p95` permanecem não coletados (E6). Segundo trace HTML gerado da fixture gold `CA01_fp_auto` via `eval_trace_to_audit` / `render_trace_html`. Pack banca **não muda**. E9/E11/E13 fora.

Peças: [`docs/ARCHITECTURE.md`](../docs/ARCHITECTURE.md), [`METHODOLOGY.md`](../docs/METHODOLOGY.md), [`RESULTS.md`](../docs/RESULTS.md), [`DEMO_SCRIPT.md`](../docs/DEMO_SCRIPT.md), [`LIMITATIONS.md`](../docs/LIMITATIONS.md), índice [`docs/README.md`](../docs/README.md).

## Como testar

```bash
python scripts/run_eval.py --actor both
# abrir docs/examples/trace_CA02_warning.html e docs/examples/trace_CA01_fp.html
python main.py --mode operador --plant banca --dashboard
```
