# Épico E3 — Memória de turno (MVP)

| Campo | Valor |
|-------|-------|
| Data | 2026-08-29 |
| Status | snapshot |
| Escopo | TurnMemory + anti-spam em `notify_user` + histórico seletivo entre ciclos |
| Predecessor | `specs/2026-08-29-estado-pos-e2-cenarios.md` |

A simulação continua sendo a verdade da planta. A memória do agente guarda só o que o humano já viu ou disse: alertas enviados, transições anunciadas, campos de FP perguntados ou gravados. `notify_user` consulta `TurnMemory` e, se a chave `{process_id}:{sensor_id}:{level}` já existe, **não imprime** e devolve `action: suppressed`. Warning → critical (nível novo) notifica de novo. Sensor que volta a `normal` (lido em `sensors`) libera a chave para um novo warning. `sim reset-turn` / `/sim reset-turn` zera o turno. `export_fp` **não** zera alertas da planta: limpa só `fp_proposals` daquele `process_id` (desvio consciente do SPEC, para não re-spam do CA02 ao exportar FP do CA01).

Entre ciclos, `reset_cycle()` mantém o system prompt e até `CYCLE_HISTORY_KEEP` (padrão 8) mensagens persistentes: fala livre do operador, respostas finais do assistente, e rounds de `ask_user` / `fill_fp_field`. Observations de `monitor_process` / `sensors` / `consult_manual` saem — o próximo tick lê o motor de novo. `--resume` e dump de `SimulationEngine` em disco (**E3-T3**) ficam fora deste corte; demo de minutos usa `--plant banca` e o botão de turno novo é `sim reset-turn`.

## Como testar no operador

```bash
python main.py --mode operador --plant banca
```

1. Primeiro tick: painel do mancal CA02 (~71 °C).
2. Segundo tick: **não** reabre o mesmo painel.
3. `/sim set CA02 SEN-BRT-02 85 critical` — notifica de novo (nível novo).
4. `/sim set CA02 SEN-BRT-02 40 normal` e, no ciclo seguinte, `/sim set CA02 SEN-BRT-02 71 warning` — warning reabre.
5. Responder um `ask_user` de FP; no ciclo seguinte o agente não pergunta o mesmo campo.
6. `/sim reset-turn` limpa a memória do turno (programador: `sim reset-turn`).

Testes sem LLM: `tests/test_turn_memory.py`, `tests/test_agent_state.py`.
