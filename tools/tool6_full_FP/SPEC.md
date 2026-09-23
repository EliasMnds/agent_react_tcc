# Tool 6 — Folha de Processo (`get_fp_status`, `fill_fp_field`, `export_fp`)

| Campo | Valor |
|-------|-------|
| Funções expostas ao modelo | `get_fp_status`, `fill_fp_field`, `export_fp` |
| Pasta | `tools/tool6_full_FP/` |
| Chama LLM na execução? | **Não** |
| Papel | Ler o que falta na FP, gravar **depois** do humano, exportar JSON + PDF |

Três funções, um único “caderno de campo” em memória (`FpStore`). Documento para quem **não** abre o código.

---

## Em uma frase

A Folha de Processo é o **registro oficial do turno**. O agente não preenche sozinho: propõe o que o IT + sensores justificam, o operador confirma (`ask_user`), só então grava, e no fim do turno exporta o dossiê.

---

## Onde entram no fluxo

```
monitor_process (passo / step_advanced / vehicle_event)
    → get_fp_status(CA01)                 ← o que perguntar AGORA
    → ask_user(proposed_value=…)          ← HITL (Tool 4)
    → fill_fp_field(operator_confirmed=true, value=user_response)
    → notify_user(info, "gravei seção B / campo …")
    → … passagem de turno …
    → export_fp(CA01)                     ← output/fp/CA01.json + .pdf
```

`get_fp_status` é **consulta**. `fill_fp_field` é **escrita**. `export_fp` é **fechamento**.

O prompt manda usar só `actionable_fields` — não a lista inteira `pending_fields`. Senão o primeiro tick da banca vira dez cabeçalhos “Data / Turno” em vez do alerta do mancal.

---

## Por que importam / o que mudam no fluxo

Sem este bloco o agente só **observa** a planta. Com ele, o ciclo produz **artefato de processo** (o que um supervisor assinaria).

| Sem a Tool 6 | Com a Tool 6 |
|--------------|--------------|
| “O mancal está a 71 °C” (efêmero) | Campo `auto_validated` proposto com `71 C` + fonte `SEN-BRT-02` |
| Avanço A.1→A.2 some no próximo tick | Checkbox `on_completion` vira pergunta HITL e linha no JSON/PDF |
| Três caminhões = conversa solta | Seção D: `next_row_id` 1, 2, 3 — uma linha por `vehicle_arrived` |

A diferença operacional para a banca: depois de `/sim advance CA01 --minutes 13`, o operador **tecla `s`** e existe prova em `output/fp/`. Isso é o “agente + humano”, não só o alarme.

---

## De onde vêm os dados (as três leem o mesmo mundo)

| Fonte | Papel |
|-------|--------|
| Snapshot IT (`CENARIOS_0_10/IT_CAxx.json` via `ScenarioEngine`) | Quais campos o passo (e o passo que acabou) declaram: seção, `fill_type`, `fill_trigger` |
| `FpStore` (memória do processo Python) | O que **já** foi gravado neste turno |
| Leituras de sensor + eventos pendentes | Proposta `auto_validated`; desvio para campo `conditional`; caminhão para seção D |
| Regras `fp_rules.is_actionable` | Recorte “pergunte agora” vs “existe mas não é a hora” |

Não há LLM classificando campo. As regras são baratas e determinísticas (sem `eval` do texto do IT).

O que entra em `actionable_fields`:

- `auto_validated` quando o processo está em atenção / evento;
- `on_completion` do **passo que saiu**;
- `conditional` **só** se há desvio, alarme ou overdue;
- seção **D** se há `vehicle_event`.

Cabeçalho manual (`Data`, `Turno`) fica em `pending_fields`, de propósito.

---

## `get_fp_status`

### Entrada do modelo

| Campo | Obrigatório |
|-------|-------------|
| `process_id` | Sim (um CA) |

### O que devolve (os que importam na oral)

| Campo | Para o professor |
|-------|------------------|
| `actionable_fields[]` | **Usar este.** Cada item pode trazer `proposed_value` / `proposed_source` / `due_reason` |
| `pending_fields[]` | Inventário completo — **não** perguntar tudo |
| `next_row_id` | Próxima linha da seção D (1, 2, …) |
| `filled_fields` | Já confirmados |
| `section_d_rows` | Caminhões já lançados |

`propose_value`: checkbox → `"sim"`; `auto_validated` → número formatado do sensor (ex. `"71 C"`) + `proposed_source` = `SEN-BRT-02`.

### Exemplo

```json
{ "name": "get_fp_status", "arguments": { "process_id": "CA01" } }
```

Trecho após avanço de passo:

```json
{
  "process_id": "CA01",
  "current_step_id": "A.2",
  "actionable_fields": [
    {
      "section": "B",
      "field": "Checklist item 9 — DDS + passagem de turno concluídos",
      "fill_type": "checkbox",
      "fill_trigger": "on_completion",
      "proposed_value": "sim",
      "due_reason": "on_completion"
    }
  ],
  "next_row_id": 1
}
```

O modelo **não** deve iterar `pending_fields` perguntando data de todos os CAs.

---

## `fill_fp_field`

### Entrada do modelo

| Campo | Significado |
|-------|-------------|
| `process_id`, `section`, `field` | Identificam o campo no IT |
| `value` | Confirmado pelo humano. Vazio em `auto_validated` usa a proposta do sensor |
| `operator_confirmed` | **Tem de ser `true`** depois de `ask_user` |
| `row_id` | Seção D; senão `0` |

### Como funciona

1. Recusa campo `conditional` sem desvio (`ValueError` na observation).
2. Recusa `operator_confirmed=false` (`Confirme com ask_user antes de preencher.`).
3. Une o campo no `FpStore` (e no JSON) pela chave seção/campo/`row_id`; campos anteriores do mesmo processo permanecem. Marca o campo na `TurnMemory` (não perguntar de novo).

### Exemplo — depois do `s` do operador

```json
{
  "name": "fill_fp_field",
  "arguments": {
    "process_id": "CA01",
    "section": "B",
    "field": "Checklist item 9 — DDS + passagem de turno concluídos",
    "value": "sim",
    "operator_confirmed": true
  }
}
```

O fluxo “fecha o ciclo humano”: o JSON em `output/fp/` (após export) fica com `"confirmed": true`, como em `CA06.json` já gerado na máquina de desenvolvimento.

**Furo (mostrar na reunião):** a store só olha o **boolean**. Se o modelo mentir `operator_confirmed=true` sem ter havido `ask_user`, **grava**. Não há guardrail E9 cruzando com o broker. O contrato HITL é prompt + flag.

---

## `export_fp`

### Entrada do modelo

| Campo | Obrigatório |
|-------|-------------|
| `process_id` | Sim |

### O que faz

Escreve `output/fp/<id>.json` e `.pdf`, limpa as propostas FP da memória do turno (não zera alertas da planta). Uso: passagem ou encerramento de turno.

### Exemplo

```json
{ "name": "export_fp", "arguments": { "process_id": "CA01" } }
```

```json
{
  "process_id": "CA01",
  "json_path": "…/output/fp/CA01.json",
  "pdf_path": "…/output/fp/CA01.pdf",
  "field_count": 3
}
```

Artefato que o professor pode abrir no Explorer — prova de que o ciclo ReAct **persistiu** algo além do chat.

---

## Sequência completa (banca, CA01 + caminhão)

1. `/sim advance CA01 --minutes 13` (não é o agente).
2. Próximo tick: `monitor_process` → `step_advanced`.
3. `get_fp_status` → `actionable` com checkbox `on_completion`.
4. `ask_user` → operador `s`.
5. `fill_fp_field` → store.
6. `notify_user(info)` → “gravei o campo”.
7. `/sim event CA01 vehicle_arrived 1` → `get_fp_status` com `next_row_id` e seção D.
8. De novo HITL + fill na linha 1.
9. No fim: `export_fp`.

---

## O que estas tools não fazem

- Não pintam o painel (Tool 4).
- `get_fp_status` **não** dá tick na planta (o tempo anda no `monitor_process`).
- Não consultam o RAG.

---

## Limitações úteis na banca

| Furo | Porquê importa |
|------|----------------|
| HITL = prompt + boolean | Segurança / E9 ausente |
| Se o modelo ignorar `actionable_fields` | Spam de cabeçalho (E4 existe para evitar) |
| Arranque do Agent | Simulação e `TurnMemory` zeradas; JSON da FP permanece e o store recarrega. Folha em branco: `sim reset-turn` |
| Variabilidade live | Outro run pode pular FP mesmo com o mesmo prompt |
