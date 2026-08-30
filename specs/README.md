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
| `TCC_SPEC.md` | Backlog E1–E13 (o que **falta** para o TCC 100%) |
| `README.md` | Como rodar agora |
| `docs/*.md` | Texto acadêmico colável (E12): arquitetura, método, resultados, demo, limites |
| `simulation/README.md` | Detalhe operacional do motor de simulação |
