# Specs — snapshots da evolução do agente

Esta pasta versiona **fotografias datadas** do estado do Agent ReAct.
Cada arquivo descreve o que o agente **é** naquela data — não o backlog futuro
(`TCC_SPEC.md` continua sendo o plano de épicos).

## Convenção de nomes

```
YYYY-MM-DD-<slug>.md
```

Exemplos:

- `2026-08-26-evolucao-do-agente.md`
- `2026-08-29-e2-cobertura-ca01-ca10.md`
- `2026-08-29-estado-pos-e2-cenarios.md`
- `2026-08-29-e3-memoria-turno.md`
- `2026-08-29-estado-pos-e3.md`
- `2026-08-29-e4-fp-inteligente.md`
- `2026-08-29-e5-rag.md`
- `2026-08-29-e6-avaliacao.md`
- `2026-08-29-e7-dashboard.md`
- `2026-08-29-e8-observabilidade.md`
- `2026-08-29-e10-ci.md`
- `2026-08-29-e12-documentacao.md`
- `2026-08-30-tools-e-operacao.md`

Regras:

1. **Nunca editar um spec antigo** para “atualizar o presente”. O valor está na série.
2. Quando o agente mudar de forma relevante (épico fechado, arquitetura nova, mudança de contrato de tools), **criar um spec novo** com a data do dia.
3. O spec mais recente é o ponto de partida; os anteriores mostram o caminho.

## Cabeçalho obrigatório

Todo spec começa com:

```markdown
# <título>

| Campo | Valor |
|-------|-------|
| Data | YYYY-MM-DD |
| Status | snapshot |
| Escopo | o que este documento cobre |
| Predecessor | `specs/YYYY-MM-DD-....md` ou — |
```

## Relação com outros documentos

| Documento | Papel |
|-----------|--------|
| `specs/*.md` | O que **já está** no código nesta data |
| `tools/toolN_*/SPEC.md` | Uma tool (ou pasta) por ficheiro, tom de apresentação: entrada, fluxo, exemplo, porquê |
| `TCC_SPEC.md` | Backlog E1–E13 (o que **falta** para o TCC 100%) |
| `README.md` | Como rodar agora |
| `docs/*.md` | Texto acadêmico colável (E12): arquitetura, método, resultados, demo, limites |
| `simulation/README.md` | Detalhe operacional do motor de simulação |

## Specs por tool (apresentação)

Para o professor que **não** abre o código. Índice das nove funções:

| Pasta | Função(ões) | Spec |
|-------|-------------|------|
| `tools/tool1_monitor_process/` | `monitor_process` | [`SPEC.md`](../tools/tool1_monitor_process/SPEC.md) |
| `tools/tool2_sensors/` | `sensors` | [`SPEC.md`](../tools/tool2_sensors/SPEC.md) |
| `tools/tool3_manual_rag/` | `consult_manual` | [`SPEC.md`](../tools/tool3_manual_rag/SPEC.md) |
| `tools/tool4_user_io/` | `notify_user`, `ask_user` | [`SPEC.md`](../tools/tool4_user_io/SPEC.md) |
| `tools/tool5_get_current_time/` | `get_current_time` | [`SPEC.md`](../tools/tool5_get_current_time/SPEC.md) |
| `tools/tool6_full_FP/` | `get_fp_status`, `fill_fp_field`, `export_fp` | [`SPEC.md`](../tools/tool6_full_FP/SPEC.md) |

O snapshot [`2026-08-30-tools-e-operacao.md`](2026-08-30-tools-e-operacao.md) continua sendo o mapa único (loop, furos, demo). Os `SPEC.md` das pastas aprofundam cada tool sem exigir leitura de Python.
