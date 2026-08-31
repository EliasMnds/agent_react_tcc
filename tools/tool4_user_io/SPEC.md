# Tool 4 — `notify_user` e `ask_user`

| Campo | Valor |
|-------|-------|
| Funções expostas ao modelo | `notify_user`, `ask_user` |
| Pasta | `tools/tool4_user_io/` |
| Chama LLM na execução? | **Não** |
| Papel | Única ponte **agente → humano** no modo operador |

Duas funções no mesmo envelope: **avisar** (não bloqueia) e **perguntar** (bloqueia o ciclo até `s` / `n` / texto).

---

## Em uma frase

- `notify_user` — o agente **fala sozinho** no painel (Atenção / Crítico / Informação).
- `ask_user` — o agente **espera** o operador; o reasoner só continua depois da resposta.

No modo operador, Trigger / Action / Observation / Thought **somem**. O que a banca vê no terminal é quase só o que estas duas tools pintam.

---

## Onde entram no fluxo

```
monitor → sensors →  notify_user(warning, CA02, SEN-BRT-02)   ← painel amarelo
                 →  get_fp_status
                 →  ask_user(… proposed_value …)              ← ciclo TRAVA
                         operador: s
                 →  fill_fp_field(operator_confirmed=true)
                 →  notify_user(info, "gravei o campo X")
```

`notify_user` é o passo que **materializa** o alerta da demo. Sem ele, o dashboard até mostra o card CA02 em atenção (lê a planta), mas o terminal operador fica mudo.

`ask_user` é o HITL da Folha de Processo: o valor do sensor **não** vai para a FP sem esta confirmação (contrato do prompt + flag; ver Tool 6).

---

## Por que importam / o que mudam no fluxo

### `notify_user`

Transforma um JSON de sensor em **evento humano**. Sem ela o ReAct “pensa” e o operador não sabe.

A `TurnMemory` impede spam: a chave de alerta é `{process_id}:{sensor_id}:{level}`. Segunda chamada igual no mesmo turno devolve `action: "suppressed"` e **não** repinta o painel. No 2.º tick de 60 s da banca, o mancal 71 °C **não** deve gritar de novo.

Transição de passo (`kind="step"`) tem chave própria (`CA01:A.1→A.2`). Avisos `kind="info"` **não** entram nessa memória de alerta.

### `ask_user`

É o único ponto em que o ciclo ReAct **espera I/O humano** (terminal **ou** `POST /api/answer` no dashboard — o mesmo `UserInputBroker`).

Enquanto o painel **FP** / **Agente** está aberto, teclar no stdin **não** é chat novo: é a resposta HITL.

Se o campo já foi perguntado/gravado no turno → `action: "skipped"` sem perguntar de novo.

A observation `user_response` é o que o **próximo** step usa em `fill_fp_field`.

---

## `notify_user` — entrada e saída

### Argumentos do modelo

| Campo | Obrigatório? | Uso |
|-------|--------------|-----|
| `message` | Sim | Texto do painel |
| `level` | Não (default `info`) | `info` / `warning` / `critical` |
| `process_id` | Quase sempre | Ex.: `CA02` — obrigatório para anti-spam funcionar bem |
| `sensor_id` | Em alerta | Ex.: `SEN-BRT-02` |
| `kind` | Não | `alert` \| `step` \| `info` (se vazio, infere da mensagem) |
| `previous_step_id`, `current_step_id` | Em transição | Ex.: `A.1` → `A.2` |

**Não lê** a planta. Só escreve UI + log + memória.

### Saída

| `action` | Significado |
|----------|-------------|
| `notified` | Painel pintado |
| `suppressed` | Já notificado neste turno — não insistir |

### Exemplo — primeiro tick banca

```json
{
  "name": "notify_user",
  "arguments": {
    "message": "CA02 mancal do britador a 71 °C (faixa 0–65 °C).",
    "level": "warning",
    "kind": "alert",
    "process_id": "CA02",
    "sensor_id": "SEN-BRT-02"
  }
}
```

Operador vê o painel **Atenção** (amarelo). Não precisa teclar.

Segundo tick, mesma chamada → `{"action": "suppressed"}`. O modelo **não** deve chamar de novo nem “insistir” no texto.

---

## `ask_user` — entrada e saída

### Argumentos do modelo

| Campo | Quando |
|-------|--------|
| `question` | Sempre |
| `process_id`, `section`, `field` | Proposta de campo da FP |
| `proposed_value`, `proposed_source` | Valor do sensor / `"sim"` de checkbox; fonte ex. `SEN-BRT-02` |
| `row_id` | Seção D (caminhão); `0` se não for linha |

Pergunta **sem** metadados de FP = painel **Agente** (texto livre).

### Como o operador responde (FP)

| Tecla / texto | Efeito |
|---------------|--------|
| `s` / `sim` / `ok` | Aceita `proposed_value` |
| `n` / `não` | Recusa — `action: skipped`, **não** gravar |
| Outro texto | Substitui o valor (override) |

### Saída

| `action` | `user_response` |
|----------|-----------------|
| `answered` | Valor confirmado ou texto livre |
| `skipped` | Recusa ou campo já tratado no turno |

### Exemplo — confirmação de checkbox após avanço de passo

Depois de `/sim advance CA01 --minutes 13`, o fluxo típico:

```json
{
  "name": "ask_user",
  "arguments": {
    "question": "Confirma o item DDS + passagem de turno no CA01?",
    "process_id": "CA01",
    "section": "B",
    "field": "Checklist item 9 — DDS + passagem de turno concluídos",
    "proposed_value": "sim"
  }
}
```

O ciclo **para**. Operador digita `s`. Observation: `action=answered`, `user_response=sim`. Só então faz sentido `fill_fp_field`.

---

## O que estas tools não fazem

- Não leem sensores nem IT (o modelo já deveria ter feito isso).
- `notify_user` não pergunta; `ask_user` não é o sítio de “só avisar”.
- `/sim` **não** passa por aqui — é controle da planta, fora do LLM.

---

## Limitações úteis na banca

- Se o modelo **não** chamar `notify_user`, a demo “alerta” some do terminal (o card do dashboard ainda acende).
- Variabilidade do reasoner: outro run live pode omitir o notify.
- HITL da FP depende do modelo chamar `ask_user` **e depois** `fill_fp_field` com a flag certa (ver Tool 6).
