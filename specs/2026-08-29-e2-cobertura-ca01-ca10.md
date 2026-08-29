# Cobertura CA01–CA10 — snapshot 2026-08-29

| Campo | Valor |
|-------|-------|
| Data | 2026-08-29 |
| Status | snapshot |
| Escopo | Épico E2 — planta completa, perfis de demo, validação de ITs, usabilidade do ciclo ReAct |
| Predecessor | [`specs/2026-08-26-evolucao-do-agente.md`](2026-08-26-evolucao-do-agente.md) |

O agente ReAct não mudou de paradigma. O mundo simulável passou de **3 processos** para **10**, com um ciclo que ainda consegue notificar o operador.

---

## O que mudou desde 2026-08-26

1. **Planta CA01–CA10** em `simulation/bootstrap/plant_config.json` (CA07 `idle`).
2. **Pack banca** `plant_config.banca.json` — mesmo 10 CAs, CA02 com `bearing_overheat`.
3. **`needs_attention` / `attention_reason`** em `monitor_process` — o prompt manda chamar `sensors` só nesses processos.
4. **`sim status`** (sem ID) lista a planta; no modo operador o resultado aparece em painel.
5. **Perfis YAML** `default` para CA03–CA10; anomalia `CA03/oil_overheat`.
6. **Scripts** `run_scenario.py` (eval/demo sem LLM) e `validate_its.py`.
7. **`MAX_REACT_STEPS = 16`** e flag `--plant`.

---

## Como subir (demo)

```bash
python main.py --mode operador --plant banca
```

Esperado no primeiro ciclo: aviso do mancal CA02. `/sim status` mostra 10 linhas; CA07 idle.

---

## Fora deste snapshot

Memória de turno / anti-spam (E3), dashboard (E7), métricas gold (E6). `run_scenario --mode eval` é a base para E6, não o framework.
