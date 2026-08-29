# Estado da ferramenta após o Épico 3 — snapshot 2026-08-29

| Campo | Valor |
|-------|-------|
| Data | 2026-08-29 |
| Status | snapshot |
| Escopo | O que o agente **é** depois de E3 (memória de turno + catálogo de cenários) |
| Predecessor | [`specs/2026-08-29-e3-memoria-turno.md`](2026-08-29-e3-memoria-turno.md) |

Este documento descreve o **estado operacional** depois de E1 (motor), E2 (planta CA01–CA10) e E3 (memória de turno MVP). Não é backlog: o que falta para o TCC 100% continua em `TCC_SPEC.md` (E3-T3 session resume, E5 em diante). O recorte técnico de T1+T2 está em [`2026-08-29-e3-memoria-turno.md`](2026-08-29-e3-memoria-turno.md).

---

## 1. O que o agente é hoje

O Agent ReAct é um **supervisor simulado de UBS de ouro**. A cada ciclo (timer de 60 s ou mensagem do operador) o LLM (DeepSeek) raciocina e chama tools. Ele **não controla equipamento real**: lê um mundo simulado alinhado às Instruções de Trabalho e age sobre o humano (notificar, perguntar, preencher FP com confirmação).

A simulação (`SimulationEngine`) é a **verdade da planta**. A memória do agente guarda só o que o **humano já viu ou disse**.

| Camada | Estado |
|--------|--------|
| Loop ReAct + 9 tools | Funcional |
| Mundo simulado | 10 processos CA01–CA10, ITs em runtime |
| Coerência IT × sensores | `SimulationEngine` |
| Gatilhos (`fixed_time`, caminhão, alerta de sensor, avanço de passo) | `pending_events` |
| Controle ao vivo | `sim` / `/sim`; CLI `sim_ctl.py` |
| Demo de banca | `--plant banca` + roteiro ~5 min **sem spam de alerta** |
| Memória de turno | **TurnMemory** + enforcement em `notify_user` |
| Histórico entre ciclos | Seletivo (`CYCLE_HISTORY_KEEP` = 8): operador, `ask_user`, FP |
| Session resume em disco (`--resume`) | **Não** (E3-T3, fora do corte) |
| Dashboard web / métricas gold / RAG completo | Não (E5–E7) |

Dois modos de interface:

- **operador** (padrão) — tela quase muda; painéis de notificação, pergunta e feedback de `/sim`.
- **programador** — log ReAct completo (tools, JSON, `[SIM]`).

---

## 2. O que o E3 mudou no comportamento

Antes, cada tick zerava o histórico: o CA02 em 71 °C gerava o **mesmo painel a cada 60 s**. Agora:

| Situação | Comportamento |
|----------|----------------|
| Mesmo alerta, mesmo nível (`CA02:SEN-BRT-02:warning`) | 2ª `notify_user` → `action: suppressed`, **sem painel** |
| Warning → critical | Notifica de novo (chave nova) |
| Sensor volta a `normal` (lido em `sensors`) e depois warning | Notifica de novo (`clear_alert`) |
| `kind=info` (aviso genérico / FP gravada) | Sempre passa; não entra no set de alerta |
| Transição de passo já anunciada (`CA01:A.1:A.2`) | Próxima igual é suppressed |
| Campo FP já perguntado/gravado | `ask_user` → `skipped`; chave em `fp_proposals` |
| `export_fp` de um CA | Zera só FP daquele processo; **não** reabre alerta da planta |
| `sim reset-turn` / `/sim reset-turn` | Zera alertas, transições e FP do turno (planta continua) |

O tick inclui um bloco curto **Memória do turno** (não infla o system prompt estático). Observations de `monitor_process` / `sensors` / `consult_manual` **não** sobrevivem ao próximo ciclo — o motor é relido.

Turno “novo” na demo **não** é persistir processo: é `/sim reset-turn`.

---

## 3. Packs de planta (qual cena você liga)

Dois JSON em `simulation/bootstrap/`. Os 10 CAs são os mesmos; muda o **perfil** de cada um.

| Pack | Como ligar | Intenção |
|------|------------|----------|
| **Completa** (padrão) | `python main.py --mode operador` | Turno limpo: todos `default`, CA07 idle. Sem alarme no 1º ciclo. |
| **Banca** | `python main.py --mode operador --plant banca` | Um desvio estrelado (CA02 overheat) + CA07 parado. Roteiro de 5 min. |

Atalho: `PLANT_CONFIG=banca`.

---

## 4. Catálogo de processos (o que cada CA é)

Todos os roteiros existem em `CENARIOS_0_10/IT_CAxx.json` e **executam** no motor.

| ID | Nome operacional | Status (padrão e banca) | Baseline (perfil `default`) |
|----|------------------|-------------------------|-----------------------------|
| CA01 | Recebimento de ROM na Planta | active | Poeira, pilha, balança em faixa. No passo **B.1** agenda **caminhão #1**. |
| CA02 | Britagem primária | active | Mancal e potência em normal. **Pack banca:** perfil `bearing_overheat` (71 °C). |
| CA03 | Britagem secundária / terciária | active | Óleo do cone ~48 °C (normal). |
| CA04 | Moagem (SAG / bolas) | active | Mancais do moinho em temperatura normal. |
| CA05 | Classificação por hidrociclones | active | Fluxo de polpa coerente com partida. |
| CA06 | Concentração gravimétrica | active | Água de fluidização 8–20 L/min. |
| CA07 | Flotação de sulfetos | **idle** | Linha parada; passo **não avança**. |
| CA08 | Lixiviação CIL (cianeto) | active | HCN residual baixo. |
| CA09 | Eluição, lavagem ácida e EW | active | Coluna fria, HCN residual baixo. |
| CA10 | Fusão e refino — doré | active | CO na casa de fusão abaixo do limiar. |

---

## 5. Cenários disponíveis agora

Um **cenário** é um YAML em `simulation/profiles/{CAxx}/{nome}.yaml` (overrides de sensor, eventos agendados, `scenario_start`, `seed`). Ligar = campo `profile` no JSON da planta, ou `run_scenario.py --process` / `--profile`.

### 5.1 Inventário de arquivos

| Processo | Perfis | Tipo |
|----------|--------|------|
| CA01 | `default`, `pm10_alert` | baseline + anomalia no passo E.3 |
| CA02 | `default`, `bearing_overheat` | baseline + anomalia imediata (pack banca) |
| CA03 | `default`, `oil_overheat` | baseline + anomalia imediata (não está no pack banca) |
| CA04–CA10 | `default` | só baseline; desvio ao vivo via `/sim set` |

Não há perfil `end_of_shift`. Encerramento de turno = roteiro IT + `export_fp`.

### 5.2 Anomalias nomeadas (histórias de demo)

| Cenário | Perfil | O que acontece | Quando | Agente (com E3) |
|---------|--------|----------------|--------|-----------------|
| **Overheat de mancal** | `CA02/bearing_overheat` | SEN-BRT-02 = **71 °C**, `warning` (0–65 °C) | Já no A.1 se o pack banca (ou o JSON) apontar o perfil | 1º tick: `notify_user` warning. Ticks seguintes: **suppressed** até critical, `normal`, ou `reset-turn`. |
| **Óleo do cone quente** | `CA03/oil_overheat` | SEN-CON-02 = **68 °C**, `warning` | Imediato se o perfil estiver na planta; ou `/sim set CA03 SEN-CON-02 68 warning` | Mesma regra de anti-spam por chave processo/sensor/nível. |
| **Alerta de PM10** | `CA01/pm10_alert` | No **E.3**, SEN-PAM-01 = **165 μg/m³** + `sensor_alert` | Só depois que o CA01 chegar em E.3 | Notifica uma vez naquele nível; evento em `pending_events`. |
| **Caminhão na portaria** | `CA01/default` (evento, não anomalia) | `vehicle_event` caminhão #1 | Passo **B.1** (avançar o CA01) | `needs_attention=pending_event`; notificar chegada. |

### 5.3 Como montar um cenário na hora (sem YAML novo)

Modo operador, agente rodando:

```text
/sim status
/sim set CA03 SEN-CON-02 68 warning
/sim set CA02 SEN-BRT-02 85 critical
/sim set CA02 SEN-BRT-02 40 normal
/sim event CA01 vehicle_arrived 3
/sim advance CA01 --minutes 13
/sim reset-turn
```

Mesmo motor dos perfis: override, evento, salto de tempo. `reset-turn` limpa a **memória do agente**, não o estado da planta (o mancal continua em 71 °C no pack banca; o próximo ciclo pode notificar de novo).

Sem LLM:

```bash
python scripts/run_scenario.py --process CA02 --profile bearing_overheat --mode eval
python scripts/run_scenario.py --plant banca --ticks 1
python scripts/run_scenario.py --mode demo
python scripts/validate_its.py
```

### 5.4 Roteiro de apresentação (pack banca, pós-E3)

História única, ~5 minutos, modo operador:

1. `python main.py --mode operador --plant banca`
2. Primeiro ciclo: **só o britador** (71 °C). `/sim status` — 10 linhas; CA07 idle.
3. Esperar o segundo tick (ou deixar o timer): o painel de 71 °C **não** reabre.
4. `/sim advance CA01 --minutes 13` → notificar A.1 → A.2 (uma vez).
5. `/sim set CA02 SEN-BRT-02 85 critical` → alerta de novo (nível novo).
6. Opcional: `/sim set CA03 SEN-CON-02 68 warning` → segundo processo.
7. `/sim reset-turn` se quiser “turno novo” sem reiniciar o processo.

---

## 6. Integridade dos roteiros IT

`python scripts/validate_its.py` carrega CA01–CA10 e dá um `tick` no motor. Warnings de IT (passos sem `sensors[]`) são esperados e não impedem demo. Relatório gerado (não versionado): `output/validation/scenarios_report.json`.

---

## 7. O que ainda não é

- **E3-T3** — `--resume` / `output/session/state.json`. Serializar motor + relógio + FP fica para follow-up.
- **Dez anomalias no 1º ciclo** — de propósito só o CA02 está estrelado no pack banca.
- **CA04–CA10** — só baseline nomeado; desvio é `/sim set`.
- Dashboard (E7), métricas gold (E6), RAG completo (E5).

---

## 8. Como ler o próximo spec

O snapshot seguinte deve dizer, no mínimo: o turno **sobrevive a um restart** do processo (E3-T3)? Há cenário gold com métrica (E6)? O operador ganhou tela além do terminal (E7)?
