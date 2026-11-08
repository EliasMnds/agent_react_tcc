# Tool 1 — `monitor_process`

| Campo | Valor |
|-------|-------|
| Função exposta ao modelo | `monitor_process` |
| Pasta | `tools/tool1_monitor_process/` |
| Chama LLM na execução? | **Não** — só lê a planta simulada e devolve JSON |
| Quem decide chamar | O reasoner (`deepseek-reasoner`), em geral no **primeiro** passo de cada ciclo |

Documento para quem **não** abre o código. Contrato técnico compacto: [`specs/2026-08-30-tools-e-operacao.md`](../../specs/2026-08-30-tools-e-operacao.md). Motor: [`simulation/README.md`](../../simulation/README.md).

---

## Em uma frase

É o **olho da planta**: o agente pergunta “o que está acontecendo agora?” e recebe, para cada processo CA01–CA10, o passo da Instrução de Trabalho (IT), se a linha está parada, se o tempo estourou e **quais processos merecem inspeção neste ciclo**.

---

## Onde entra no fluxo

```
Timer 60 s (ou chat do operador)
    → ciclo ReAct começa
        → 1º passo típico: monitor_process          ← AQUI
        → se needs_attention=true → sensors
        → notify_user / get_fp_status / ask_user …
        → texto final (modo programador) ou silêncio (modo operador)
```

O system prompt manda **começar sempre** por esta tool. Sem ela o modelo não sabe o passo corrente, nem quem está em alerta, nem quais campos da Folha de Processo (FP) o passo pede.

**Efeito colateral:** esta chamada é a que **faz o tempo da planta andar**. `tick_all()` avança o relógio do cenário, move passos da IT cuja duração típica já passou, aplica comandos `/sim` pendentes e recalcula sensores. Se o agente não chamar `monitor_process` no ciclo, o cenário **não dá tick**.

---

## Por que importa / o que muda no fluxo

Sem esta tool o agente seria um chatbot: não haveria “estado da planta”, só texto.

Com ela, o restante do ciclo deixa de ser adivinhação:

| Campo que ela devolve | O que o agente faz em seguida |
|-----------------------|-------------------------------|
| `needs_attention=true` + `attention_reason` | Chama `sensors` **só** daquele CA (ex.: CA02 mancal) |
| `idle` / `finished` | Não gasta passo com sensores |
| `step_advanced=true` | `notify_user` (A.1 → A.2) e/ou FP do passo que saiu |
| `fp_fields_current_step` | Sabe *quais* campos existem; `get_fp_status` decide *quais perguntar agora* |
| `pending_events` (caminhão, alarme) | Abre linha na seção D ou trata alerta |

No pack **banca**, no primeiro tick, só o CA02 vem com `needs_attention=true` (`sensor_warning`). Isso é o que permite a demo de 5 minutos: um desvio estrelado, sem spam de dez processos.

---

## Duas “entradas” (não confundir)

### A) O que o modelo manda (argumento da função)

| Campo | Obrigatório? | Significado |
|-------|--------------|-------------|
| `process_id` | Não | Ex.: `"CA02"`. Se omitido, devolve **todos** os processos da planta. |

Na prática o ciclo autônomo omite o argumento (planta inteira). O operador pode perguntar “como está o britador?” e o modelo filtrar `CA02`.

### B) De onde vêm os dados (o que a tool lê de verdade)

A tool **não** lê um arquivo próprio no `run()`. Tudo passa pelo singleton `SimulationEngine`.

| Fonte | Caminho | O que alimenta |
|-------|---------|----------------|
| **Planta** | `simulation/bootstrap/plant_config.json` (default) ou `plant_config.banca.json` se `--plant banca` | Quais CAs existem, quem está `active`/`idle`, qual perfil YAML de sensor |
| **Roteiro IT (runtime)** | `CENARIOS_0_10/IT_CAxx.json` | Passos A–F, duração típica, sensores do passo, checks, campos da FP, tipo de gatilho |
| **Perfis de desvio** | `simulation/profiles/CAxx/*.yaml` | Valores anômalos (ex.: mancal 71 °C no pack banca) |
| **Defaults de sensor** | `simulation/bootstrap/sensor_defaults.json` | Faixas “normais” quando o perfil não sobrescreve |
| **Estado em memória** | `ProcessRuntimeState` + fila `/sim` | Passo atual, tempo no passo, eventos que o operador injetou |

**Não** é `data/processo_ouro/` — essa pasta é o corpus do RAG (`consult_manual`).  
**Não** é `mock_data.json` nesta pasta — arquivo histórico, fora do runtime.

Relógio: tempo de cenário acelerado (`SCENARIO_TIME_SCALE = 12` → 1 min real ≈ 12 min de IT), que corre a ×1 enquanto há pergunta `ask_user` pendente e quando o passo já cumpriu o tempo típico e espera o próximo ciclo. Os campos `elapsed_in_step_minutes` e `started_at` usam **esse** relógio, não o Windows.

---

## Como funciona (sem código)

1. Garante que cada CA da planta está inicializado (carrega o `IT_CAxx.json` se ainda não estiver).
2. `tick_all()`: aplica `/sim` na fila → avança passos cuja duração típica já passou → sincroniza sensores → avalia gatilhos (alarme, caminhão, horário fixo).
3. Para cada processo, monta um cartão: passo, tempos, sensores **expostos** (união do passo IT + sensores “ambiente” do processo inteiro), campos de FP do passo, eventos pendentes.
4. Calcula `needs_attention` / `attention_reason` cruzando status da linha + sensores + eventos + atraso + avanço de passo. Linha `idle` ou `finished` fica `false`.

Prioridade do motivo: `sensor_critical` > `sensor_warning` > `pending_event` > `step_advanced` > `step_overdue`.

---

## O que devolve (por processo)

| Campo | Em português |
|-------|----------------|
| `process_id`, `name` | Código e nome (ex.: CA02, Britagem Primária) |
| `status` | `active` (roteiro anda), `idle` (linha parada), `finished` (IT do turno acabou) |
| `current_step_id` / `name` | Ex.: `A.1` — DDS e verificação de EPI |
| `elapsed_in_step_minutes` vs `duration_typical_minutes` | Quanto já ficou no passo vs o “típico” do IT |
| `step_overdue` | Passou do limiar de alerta de tempo |
| `step_advanced`, `previous_step_id` | Acabou de mudar de passo desde a última consulta |
| `expected_sensors` | IDs/papéis que o agente deve cruzar com `sensors` |
| `fp_fields_current_step` | Campos da FP ligados ao passo (ainda não é “pergunte agora”) |
| `pending_events` | Gatilhos simulados ainda não consumidos |
| `needs_attention`, `attention_reason` | Semáforo para o resto do ciclo |

---

## Exemplo — primeiro ciclo do pack banca

O professor sobe `python main.py --mode operador --plant banca`.

O modelo chama:

```json
{ "name": "monitor_process", "arguments": {} }
```

A observation (simplificada) traz dez processos. O cartão que muda o fluxo:

```json
{
  "process_id": "CA02",
  "name": "Britagem Primária",
  "status": "active",
  "current_step_id": "A.1",
  "current_step_name": "DDS e verificação de EPI",
  "needs_attention": true,
  "attention_reason": "sensor_warning",
  "step_advanced": false
}
```

O CA07 vem `status: "idle"` e `needs_attention: false` (britador de backup parado de propósito).

O perfil `CA02/bearing_overheat` já colocou o mancal em 71 °C. Mesmo o passo A.1 do IT não listando sensores, o motor **expõe** os sensores ambiente do CA02 (incluindo `SEN-BRT-02`). Por isso `attention_reason` é `sensor_warning` e o próximo passo racional é `sensors` **só** no CA02 — não nos outros nove.

Se o operador depois digitar `/sim advance CA01 --minutes 13`, o **próximo** `monitor_process` pode devolver CA01 com `step_advanced: true`, `previous_step_id: "A.1"`, `current_step_id: "A.2"`. Aí entram `notify_user` (transição) e a FP do passo que saiu.

---

## O que esta tool não faz

- Não mostra painel ao operador (isso é `notify_user`).
- Não lê valor numérico detalhado para o LLM decidir o texto do alerta (isso é `sensors`).
- Não consulta o manual (RAG).
- Não grava FP.

---

## Limitações úteis na banca

- A planta é **simulada**, não SCADA.
- `needs_attention` é política de *atenção*, não trava a tool 2: o modelo *pode* chamar `sensors` em todos os CAs e gastar os 16 steps do ciclo.
- Sem esta chamada, o tempo do cenário congela — o “mundo” só anda quando o agente olha.
