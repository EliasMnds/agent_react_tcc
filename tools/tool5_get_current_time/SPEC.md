# Tool 5 — `get_current_time`

| Campo | Valor |
|-------|-------|
| Função exposta ao modelo | `get_current_time` |
| Pasta | `tools/tool5_get_current_time/` |
| Chama LLM na execução? | **Não** |
| Quem decide chamar | O reasoner, quando o passo da IT é `fixed_time` ou há janela de turno / passagem |

Documento para quem **não** abre o código. Relógio compartilhado com a Tool 1.

---

## Em uma frase

Devolve **data e hora do cenário simulado** — o mesmo relógio de `started_at` e `elapsed_in_step_minutes` em `monitor_process`. **Não** é o relógio do Windows.

---

## Onde entra no fluxo

```
monitor_process  →  trigger_type = "fixed_time" (ex.: DDS às 06h00)
get_current_time →  "são 06:12 no cenário?"              ← AQUI
                 →  decide se a janela já abriu / se é passagem de turno
                 →  (fim de turno) export_fp
```

Não é obrigatória em todo tick. No pack banca o primeiro ciclo vive de **sensor**, não de horário: o CA02 acende por 71 °C. Esta tool entra quando o roteiro IT fala em horário absoluto (início de turno, ronda, encerramento).

---

## Por que importa / o que muda no fluxo

A IT mistura dois tempos:

- **Duração de passo** (12 min típicos de DDS) — a tool 1 já compara com o relógio interno.
- **Horário de parede do cenário** (“às 06h00 reúne a equipe”) — só faz sentido se o modelo perguntar *que horas são neste mundo*.

Se o agente usasse `datetime` do SO, às 20h da banca ele “concluiria” que o turno das 06h ainda não começou — ou o contrário. O cenário nasce em geral em `2026-07-12T06:00:00` (perfis YAML) e corre **12×** mais rápido (`SCENARIO_TIME_SCALE`).

Com esta tool o modelo pode alinhar `fixed_time` + `monitor_process` e, na passagem de turno, disparar `export_fp`.

---

## Entrada

### A) Argumento do modelo

Nenhum. Schema vazio: `{}`.

### B) Origem dos dados

`ScenarioEngine.get().now()` — relógio acelerado do mesmo motor da Tool 1.

Não lê arquivo, sensor nem FP.

---

## Como funciona

Lê o instante simulado e formata quatro campos em português (dia da semana por extenso).

---

## O que devolve

| Campo | Exemplo |
|-------|---------|
| `iso_datetime` | `2026-07-12T06:08:00` (mesmo formato de `started_at`) |
| `date` | `2026-07-12` |
| `time` | `06:08:00` |
| `weekday` | `domingo` |

---

## Exemplo

Passo A.1 do CA02 no IT: gatilho `fixed_time`, exemplo “06h00”.

```json
{ "name": "get_current_time", "arguments": {} }
```

```json
{
  "iso_datetime": "2026-07-12T06:08:00",
  "date": "2026-07-12",
  "time": "06:08:00",
  "weekday": "domingo"
}
```

O modelo cruza com `started_at` / `elapsed_in_step` do monitor: o turno já começou; o DDS está na janela. Não precisa “esperar 06h do laboratório”.

Se o professor avançar o cenário com `/sim advance …`, o **próximo** `get_current_time` reflete o salto — o relógio é o da planta, não o da API.

---

## O que esta tool não faz

- Não avança o tempo (quem avança é o tick da tool 1 ou `/sim advance`).
- Não decide sozinha se o passo mudou — isso é `step_advanced` no monitor.

---

## Limitações úteis na banca

- Fácil de confundir com “hora do notebook” na pergunta oral — deixar explícito: **relógio do cenário**.
- Se o modelo nunca chamar, o fluxo de sensor/FP da demo ainda funciona; falha sobretudo em raciocínio de turno/`fixed_time`.
