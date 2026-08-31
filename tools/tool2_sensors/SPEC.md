# Tool 2 — `sensors`

| Campo | Valor |
|-------|-------|
| Função exposta ao modelo | `sensors` |
| Pasta | `tools/tool2_sensors/` |
| Chama LLM na execução? | **Não** |
| Quem decide chamar | O reasoner, **depois** de `monitor_process`, em processos com `needs_attention=true` |

Documento para quem **não** abre o código. A tool 1 diz *quem* olhar; esta diz *o que o instrumento marca*.

---

## Em uma frase

É o **painel SCADA de um processo**: devolve valor, unidade, faixa esperada e status (`normal` / `warning` / `critical`) de cada sensor exposto naquele CA.

---

## Onde entra no fluxo

```
monitor_process
    → CA02.needs_attention = true (sensor_warning)
        → sensors(process_id="CA02")     ← AQUI
            → notify_user(level="warning", …)
            → (opcional) get_fp_status se houver campo auto_validated
```

O system prompt é explícito: **não** chamar `sensors` em todos os ativos. A planta tem até 10 processos; o teto do ciclo é 16 idas ao modelo. Se o reasoner inspecionar CA01…CA10, falta step para avisar o operador.

A tool **não recusa** um CA “saudável”. Quem limita é o prompt, não o código.

---

## Por que importa / o que muda no fluxo

`monitor_process` só acende o semáforo (`attention_reason: sensor_warning`). Sem `sensors`, o agente não tem o número para falar com o operador (“mancal a **71 °C**, faixa 0–65”).

Essa observation é o que permite:

1. Escolher o nível certo em `notify_user` (`warning` vs `critical`).
2. Propor valor na FP (`get_fp_status` / `fill_fp_field` em campos `auto_validated` leem o mesmo store).
3. Limpar memória de alerta: se o sensor **voltou a `normal`**, a tool apaga o alerta correspondente na `TurnMemory` — o próximo desvio no mesmo sensor pode notificar de novo.

Sem ela, o agente inventaria temperatura ou avisaria “tem algo errado no CA02” sem evidência.

---

## Entrada

### A) Argumento do modelo

| Campo | Obrigatório? | Significado |
|-------|--------------|-------------|
| `process_id` | **Sim** | Um único CA (ex.: `"CA02"`). Não existe “todos os sensores da planta” nesta tool. |

### B) Origem dos dados

Mesmo mundo da tool 1: `SimulationEngine.get_sensor_readings(process_id)`.

Os IDs vêm da união **passo IT + sensores ambiente** do processo (catálogo montado a partir de `CENARIOS_0_10/IT_CAxx.json`). Os **valores** vêm do store em memória, alimentado por:

- perfil YAML (`simulation/profiles/CA02/bearing_overheat.yaml` no pack banca);
- defaults (`sensor_defaults.json`);
- overrides `/sim set CA02 SEN-BRT-02 71 warning`.

`mock_data.json` nesta pasta **não** é lido em runtime.

---

## Como funciona

1. Pede as leituras do CA ao motor (já sincronizadas no último `tick_all` da tool 1).
2. Para cada leitura `status=normal`, limpa o alerta `{process_id}:{sensor_id}` na memória do turno.
3. Devolve JSON. Sem LLM.

---

## O que devolve

```text
process_id
readings[]:
  sensor_id, sensor_name, value, unit, expected_range, status
```

`status` é classificatório (`normal` | `warning` | `critical`), não um texto livre.

---

## Exemplo — pack banca, CA02

O modelo, depois do monitor, chama:

```json
{ "name": "sensors", "arguments": { "process_id": "CA02" } }
```

Observation típica (trecho):

```json
{
  "process_id": "CA02",
  "readings": [
    {
      "sensor_id": "SEN-BRT-02",
      "sensor_name": "Temperatura mancal britador",
      "value": 71.0,
      "unit": "C",
      "expected_range": "0-65 C",
      "status": "warning"
    }
  ]
}
```

Aí o fluxo “ganha carne”: o reasoner tem um fato mensurável. O passo seguinte esperado é `notify_user` com `level="warning"`, `kind="alert"`, `process_id="CA02"`, `sensor_id="SEN-BRT-02"`.

Se o professor no dashboard clicar **CA02 71 warning** (ou `/sim set …`), o **próximo** `monitor_process` + `sensors` vê o valor novo — `/sim` não passa pelo LLM; só muda a planta.

---

## O que esta tool não faz

- Não avança o tempo da planta (isso é o `tick_all` da tool 1).
- Não pinta o terminal do operador.
- Não consulta o manual.

---

## Limitações úteis na banca

- Política “só se `needs_attention`” é **prompt**, não trava.
- Uma chamada = um CA. Dez CAs = dez tool-calls.
- Faixas numéricas são surrogate (perfil + IT + defaults). Não há PDF de PDS no repo.
