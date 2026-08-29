# SimulationEngine — Simulação unificada

Motor central que unifica **cenário IT** (passos, tempos, FP fields) e **leituras de sensores** num único runtime coerente.

## Evolução

| Task | Entrega |
|------|---------|
| **E1-T1** | `SimulationEngine` unifica tools; sensores alinhados ao passo IT |
| **E1-T2** | Sensores ambientes do processo + parser de faixas + perfis YAML de desvio |
| **E1-T3** | `TriggerEngine` + gatilhos IT simulados + `pending_events` em monitor_process |
| **E1-T4** | Controle manual via stdin (`/sim`, `sim`) e CLI `scripts/sim_ctl.py` |
| **E2-T1** | Planta CA01–CA10 + `needs_attention` + `sim status` da planta |
| **E2-T2** | Perfis default por CA + anomalia CA03 + `scripts/run_scenario.py` |
| **E2-T3** | `scripts/validate_its.py` — integridade IT × motor |
| **E2-T4** | Pack banca, prompt 10 processos, feedback `/sim` no operador |
| **E3-T1** | `TurnMemory` + `notify_user` sem spam + `sim reset-turn` |
| **E3-T2** | Histórico seletivo entre ciclos (`ask_user` / FP / operador) |
| **E4-T1** | Proposta `auto_validated` + painel FP (s/n/override) |
| **E4-T2** | `actionable_fields` (conditional / on_completion) |
| **E4-T3** | Seção D `next_row_id` + PDF por linha |

## Fontes de dados

| Fonte | Caminho | Uso |
|-------|---------|-----|
| **IT (runtime)** | `CENARIOS_0_10/IT_CAxx.json` | Passos, sensores por passo, durações, FP fields, gatilhos |
| **Plant bootstrap** | `simulation/bootstrap/plant_config.json` | Processos, status, perfil YAML |
| **PDS-surrogate** | `simulation/bootstrap/sensor_defaults.json` | Valores/faixas normais baseline |
| **Perfis YAML** | `simulation/profiles/` | Overrides de desvio + eventos agendados |
| **PDS (PDF/DOCX)** | *Ausente no repo* | Limitação conhecida |

### Limitação PDS

Os PDFs `DOC_CAxx_RT_FP_PDS` não estão versionados. Faixas numéricas são inferidas por:

1. **Perfil YAML** — overrides declarativos (anomalias demo)
2. **Override runtime** — alertas disparados pelo TriggerEngine (E1-T3)
3. **PDS-surrogate** (`sensor_defaults.json`) — valores normais conhecidos
4. **Parser IT** — thresholds textuais do passo corrente ou catálogo
5. **Fallback** — nominal derivado + status `normal`

## Sensores: passo vs ambiente

A simulação expõe a **união** de:

- **Sensores do passo** — declarados em `step.sensors[]` do IT corrente
- **Sensores ambientes** — todos os `sensor_id` únicos do `IT_CAxx.json` (painel SCADA contínuo)

Exemplo CA01 passo A.1: SEN-PAM-01, SEN-PIL-P1, SEN-BAL-P1, SEN-PRD-P1, etc. — mesmo sem `sensors[]` no passo.

`expected_sensors` (monitor_process) e `readings` (sensors) mantêm **IDs idênticos**.

## Prioridade de resolução de valores

1. **Override de perfil YAML** (`sensor_overrides`)
2. **Override runtime** (`TriggerEngine` / `apply_runtime_override`)
3. **Estado persistente SCADA** (leitura já sincronizada no turno)
4. **PDS-surrogate** (`sensor_defaults.json`) — valor + status normal
5. **Nominal do IT** — `nominal_in_normal_zone()` a partir do passo/catálogo
6. **Fallback** — 0.0, `normal`

## Arquitetura

```
SimulationEngine
├── ScenarioEngine       # avanço de passos IT
├── SensorCatalog        # index IT + PDS-surrogate
├── SensorExposure       # passo + ambient merge
├── ProfileLoader        # perfis YAML
├── SensorStateStore     # leituras runtime
├── TriggerEngine        # gatilhos IT simulados (E1-T3)
├── SimCommandQueue      # comandos manuais stdin/CLI (E1-T4)
└── EventQueue           # fila de eventos pendentes
```

## Gatilhos simulados (E1-T3)

| Tipo | Origem | Comportamento |
|------|--------|---------------|
| `fixed_time` | IT (`trigger.type`) | Dispara ao entrar no passo (ex.: A.1 turno 06:00) |
| `vehicle_event` | Perfil YAML + fallback IT | Evento discreto no passo (ex.: B.1 caminhão na portaria) |
| `sensor_alert` | Perfil YAML + transição de status | Aplica override runtime + emite alerta |
| `step_completion` | Transição de passo | Formaliza avanço A.n → A.n+1 |

Eventos expostos em `monitor_process` via campo `pending_events: []`.

Modo programador loga eventos como `[SIM] CA01 · vehicle_event: {...}`.

## Controle de simulação (E1-T4)

Comandos manuais para demo ao vivo — desvios, eventos e avanço temporal sem reiniciar o agente.

| Comando | Exemplo |
|---------|---------|
| status | `sim status` (planta) ou `sim status CA02` |
| set | `sim set CA02 SEN-BRT-02 71 warning` |
| event | `sim event CA01 vehicle_arrived 3` |
| advance | `sim advance CA01 --minutes 12` |
| reset-turn | `sim reset-turn` (zera memória de alertas/FP do turno; não persiste o motor) |

### Stdin (agente em execução)

| Modo | Prefixo | Exemplo |
|------|---------|---------|
| **programador** | `sim ` | `sim status CA01` |
| **operador** | `/sim` | `/sim set CA02 SEN-BRT-02 71 warning` |

Comandos são enfileirados em `SimCommandQueue` e aplicados no início de cada `tick_all()`. Efeito visível na próxima chamada a `monitor_process` ou `sensors`.

> **Demo ao vivo:** use stdin com o agente rodando. O script `sim_ctl.py` roda em processo isolado (testes e scripts reproduzíveis).

### CLI standalone

```bash
python scripts/sim_ctl.py status
python scripts/sim_ctl.py status CA02
python scripts/sim_ctl.py set CA02 SEN-BRT-02 71 warning
python scripts/sim_ctl.py event CA01 vehicle_arrived 3
python scripts/sim_ctl.py advance CA01 --minutes 12
python scripts/sim_ctl.py reset-turn
python scripts/sim_ctl.py status CA01 --json
python scripts/sim_ctl.py advance CA01 --minutes 13 --tick
```

Status aceitos em `set`: `normal`, `warning`, `critical`.

Testes: `tests/test_sim_control.py`

## Perfis YAML

Ativar via `plant_config.json`:

```json
{
  "processes": [
    {"process_id": "CA01", "status": "active", "profile": "CA01/default"}
  ]
}
```

### Overrides de sensor

Arquivo `simulation/profiles/CA02/bearing_overheat.yaml`:

```yaml
name: bearing_overheat
description: Demo — temperatura mancal acima do limiar
sensor_overrides:
  SEN-BRT-02:
    value: 71.0
    status: warning
    expected_range: "0-65 C"
```

### Eventos agendados (`scheduled_events`)

Arquivo `simulation/profiles/CA01/default.yaml`:

```yaml
name: default
description: Perfil baseline CA01
scheduled_events:
  - at_step: B.1
    type: vehicle_event
    payload:
      vehicle_number: 1
      description: "Caminhão identificado se aproximando da portaria"
```

Arquivo `simulation/profiles/CA01/pm10_alert.yaml`:

```yaml
name: pm10_alert
description: Demo — elevação de PM10
scheduled_events:
  - at_step: E.3
    type: sensor_alert
    sensor_id: SEN-PAM-01
    sensor_override:
      value: 165.0
      status: warning
    payload:
      threshold: "≥ 150 μg/m³ por ≥ 2 leituras consecutivas"
```

Anomalias demo **não** ficam em `sensor_defaults.json` — use perfis.

### Catálogo de perfis (E2)

| Processo | Perfis | Uso |
|----------|--------|-----|
| CA01 | `default`, `pm10_alert` | Recebimento ROM; PM10 no passo E.3 |
| CA02 | `default`, `bearing_overheat` | Mancal 71 °C (pack banca) |
| CA03 | `default`, `oil_overheat` | Óleo do cone 68 °C |
| CA04–CA10 | `default` | Baseline normal; CA07 idle na planta |

Campos YAML: `description`, `scenario_start`, `seed` (reservado; leituras já são determinísticas).

```bash
python scripts/run_scenario.py --process CA02 --profile bearing_overheat --mode eval
python scripts/run_scenario.py --mode demo
python scripts/validate_its.py
```

## API pública

```python
from simulation import SimulationEngine

sim = SimulationEngine.get()
sim.ensure_process("CA01", "active")
sim.tick_all()

monitor = sim.get_monitor_output()
sensors = sim.get_sensor_readings("CA01")
events = sim.get_pending_events("CA01")
```

## Parser de faixas

Suporta formatos comuns dos ITs: `30–60%`, `< 40 °C`, `>= 4 h`, `≥ 65/80 °C`, `≥ 150 μg/m³`, `< 7,5`.

Testes: `tests/test_threshold_parser.py`, `tests/test_trigger_engine.py`, `tests/test_sim_control.py`, `tests/test_all_scenarios_load.py`, `tests/test_sensor_profiles.py`

## Bootstrap

### `plant_config.json`

Planta completa (SPEC): CA01–CA06 e CA08–CA10 `active`, CA07 `idle`. Perfis `default`.

Atalho de demo: `plant_config.banca.json` (CA02 `bearing_overheat`).

```bash
python main.py --mode operador --plant banca
```

`PLANT_CONFIG=banca` também funciona.

### `sensor_defaults.json`

Valores **normais** (PDS-surrogate), pelo menos um sensor nominal por CA. Keyed por `sensor_id`.

## Demo banca (~5 min)

1. `python main.py --mode operador --plant banca`
2. Primeiro ciclo: aviso CA02 (mancal ~71 °C). Segundo ciclo **não** reabre o mesmo painel.
3. `/sim status` — 10 processos; `*` marca atenção.
4. `/sim advance CA01 --minutes 13` — próximo ciclo notifica A.1 → A.2 (e FP `on_completion` do DDS).
5. `/sim event CA01 vehicle_arrived 1` (repetir 2 e 3) — três linhas na seção D; painel **FP**.
6. `/sim set CA02 SEN-BRT-02 85 critical` — alerta de novo. `/sim reset-turn` limpa o turno.
7. Opcional: `/sim set CA03 SEN-CON-02 68 warning`

## Próximos passos (SPEC)

| Task | Descrição |
|------|-----------|
| E3-T3 | Session resume em disco (`--resume`) — fora do corte MVP |
| E4-T4 | Métricas FP vs ground truth — vai no E6 |
