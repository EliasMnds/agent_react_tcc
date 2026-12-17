# Documentação

| Documento | Conteúdo |
|-----------|----------|
| [ARCHITECTURE.md](ARCHITECTURE.md) | Camadas, ciclo ReAct, tick da IT, RAG e folha de processo |
| [../simulation/README.md](../simulation/README.md) | Motor da planta, perfis e comandos `/sim` |
| [../data/README.md](../data/README.md) | Corpus das instruções de trabalho e como reindexar |
| [../tools/tool1_monitor_process/SPEC.md](../tools/tool1_monitor_process/SPEC.md) | Contratos das tools (uma pasta por ferramenta) |

Demonstração com dashboard: `python main.py --demo`.

Traces de um ciclo, sem chamada ao modelo:

- [examples/trace_CA02_warning.html](examples/trace_CA02_warning.html)
- [examples/trace_CA01_fp.html](examples/trace_CA01_fp.html)

Avaliação offline:

```bash
python scripts/run_eval.py --actor replay
```
