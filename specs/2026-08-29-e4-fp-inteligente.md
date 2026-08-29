# Épico E4 — Folha de Processo inteligente (MVP)

| Campo | Valor |
|-------|-------|
| Data | 2026-08-29 |
| Status | snapshot |
| Escopo | FP assistida: proposta de sensor, regras de aplicabilidade, seção D, painel de confirmação |
| Predecessor | [`specs/2026-08-29-estado-pos-e3.md`](2026-08-29-estado-pos-e3.md) |

O motor **propõe**; o operador **confirma**. `get_fp_status` devolve `actionable_fields` (não um questionário de desvios que não ocorreram). Campos `auto_validated` trazem `proposed_value` e `proposed_source` extraídos do texto IT (`SEN-*`) e lidos no `SimulationEngine`. Condicionais só entram com desvio (sensor warning/critical, `sensor_alert` ou overdue). `on_completion` aparece depois que o passo saiu (`completed_step_id`). Cabeçalho Data/Turno **não** é acionável no tick — a banca continua vendo o alerta do CA02 primeiro.

`ask_user` com proposta abre o painel **FP** (não “Agente”): `s`/`sim` aceita, `n` recusa, outro texto substitui. `fill_fp_field` exige `operator_confirmed=true`; value vazio em auto_validated usa a proposta (`source: sensor:SEN-…`). Condicional sem desvio é recusado na tool. Seção D: `next_row_id` e `section_d_rows`; PDF imprime `Linha N`. **E4-T4** (precision/recall vs ground truth) fica no E6; o JSON em `output/fp/` já é o insumo.

## Como testar no operador

```bash
python main.py --mode operador --plant banca
```

1. Primeiro tick: painel do mancal CA02 — **sem** perguntas de Data/Turno dos 9 CAs.
2. Segundo tick: o 71 °C **não** reabre (E3).
3. Caminhões (planta ou banca, após avançar o CA01 até B.1):

```text
/sim advance CA01 --minutes 13
/sim event CA01 vehicle_arrived 1
/sim event CA01 vehicle_arrived 2
/sim event CA01 vehicle_arrived 3
```

Painel **FP** por campo da linha; `s` grava. `export_fp` do CA01: 3 linhas na seção D (JSON + PDF).

4. Auto_validated: no passo com `SEN-COR-01` / `SEN-PRD-P1`, a proposta aparece com origem; `s` grava `source=sensor:…`.

Testes sem LLM: `tests/test_fp_assist.py`, `tests/test_fp_rules.py`, `test_fp_store.py`.
