# Estado da ferramenta após o Épico 2 — snapshot 2026-08-29

| Campo | Valor |
|-------|-------|
| Data | 2026-08-29 |
| Status | snapshot |
| Escopo | O que a ferramenta **é** agora (produto + simulação + catálogo de cenários) |
| Predecessor | [`specs/2026-08-29-e2-cobertura-ca01-ca10.md`](2026-08-29-e2-cobertura-ca01-ca10.md) |

Este documento descreve o **estado operacional** depois de E1 (motor unificado) e E2 (planta CA01–CA10). Não é backlog: o que falta para o TCC 100% continua em `TCC_SPEC.md` (E3 em diante).

---

## 1. O que a ferramenta é hoje

O Agent ReAct é um **supervisor simulado de UBS de ouro**. A cada ciclo (timer de 60 s ou mensagem do operador) o LLM (DeepSeek) raciocina e chama tools. Ele **não controla equipamento real**: lê um mundo simulado alinhado às Instruções de Trabalho e age sobre o humano (notificar, perguntar, preencher FP com confirmação).

| Camada | Estado |
|--------|--------|
| Loop ReAct + 9 tools | Funcional (E1 já existia) |
| Mundo simulado | **10 processos** CA01–CA10, ITs em runtime |
| Coerência IT × sensores | Garantida pelo `SimulationEngine` |
| Gatilhos (`fixed_time`, caminhão, alerta de sensor, avanço de passo) | Simulados e visíveis em `pending_events` |
| Controle ao vivo | `sim` / `/sim` no mesmo terminal; CLI `sim_ctl.py` |
| Demo de banca | Pack `--plant banca` + roteiro de 5 min |
| Memória entre ciclos | **Ainda reseta** (E3) |
| Dashboard web / métricas gold / RAG completo | Não (E5–E7) |

Dois modos de interface:

- **operador** (padrão) — tela quase muda; só painéis de notificação, pergunta e **feedback de `/sim`**.
- **programador** — log ReAct completo (tools, JSON, `[SIM]`).

---

## 2. Como o mundo se comporta (visão de produto)

A planta é uma **fotografia de turno**. Cada CA tem um roteiro IT (passos A.1, A.2, …) que avança com tempo simulado (`SCENARIO_TIME_SCALE = 12`: 1 min real ≈ 12 min de IT). Processos `idle` **não andam** — na demo, a flotação (CA07) está parada de propósito: “nem toda a UBS está em operação”.

O agente vê os 10 CAs num único `monitor_process()`. Para não gastar o ciclo só lendo sensores, cada processo traz:

- `needs_attention` — se vale a pena chamar `sensors` agora
- `attention_reason` — `sensor_warning`, `sensor_critical`, `pending_event` (só caminhão/alerta de sensor), `step_advanced`, `step_overdue`

No pack banca, no **primeiro ciclo**, só o **CA02** marca atenção (mancal 71 °C). Os `fixed_time` de início de turno existem, mas **não** disparam atenção sozinhos.

Comandos no stdin **não passam pelo LLM**; mudam a simulação. No operador use `/sim …`.

---

## 3. Packs de planta (qual “cena” você liga)

Dois JSON em `simulation/bootstrap/`. Os 10 CAs são os mesmos; muda o **perfil** de cada um.

| Pack | Como ligar | Intenção |
|------|------------|----------|
| **Completa** (padrão) | `python main.py --mode operador` | Turno “limpo”: todos `default`, CA07 idle. Serve para mostrar a planta inteira sem alarme no 1º ciclo. |
| **Banca** | `python main.py --mode operador --plant banca` | Um desvio **estrelado** (CA02 overheat) + CA07 parado. Roteiro de 5 min para apresentação. |

Atalho equivalente: `PLANT_CONFIG=banca`.

---

## 4. Catálogo de processos (o que cada CA é)

Todos os roteiros existem em `CENARIOS_0_10/IT_CAxx.json` e **executam** no motor.

| ID | Nome operacional | Status no pack padrão / banca | O que o operador “vê” no baseline |
|----|------------------|-------------------------------|-----------------------------------|
| CA01 | Recebimento de ROM na Planta | active | Sensores de poeira, pilha, balança em faixa normal. No passo **B.1** o perfil default agenda **chegada de caminhão**. |
| CA02 | Britagem primária | active | Mancal e potência em normal (**banca**: mancal 71 °C / warning). |
| CA03 | Britagem secundária / terciária | active | Óleo do cone em faixa normal (~48 °C). |
| CA04 | Moagem (SAG / bolas) | active | Mancais do moinho em temperatura normal. |
| CA05 | Classificação por hidrociclones | active | Fluxo de polpa coerente com partida (bomba parada no A.1). |
| CA06 | Concentração gravimétrica (Knelson / Falcon) | active | Água de fluidização na faixa 8–20 L/min. |
| CA07 | Flotação de sulfetos | **idle** | Linha parada. H₂S default existe, mas o passo **não avança**. |
| CA08 | Lixiviação CIL (cianeto) | active | HCN residual baixo (entrada segura). |
| CA09 | Eluição, lavagem ácida e EW | active | Coluna fria, HCN residual baixo. |
| CA10 | Fusão e refino — doré | active | CO na casa de fusão abaixo do limiar de entrada. |

---

## 5. Cenários (perfis YAML) disponíveis agora

Um **cenário** aqui é um arquivo em `simulation/profiles/{CAxx}/{nome}.yaml`: valores de sensor, eventos agendados e metadados (`description`, `scenario_start`, `seed`). Ligar um perfil = apontar o campo `profile` no JSON da planta (ou usar `--process` / `--profile` no `run_scenario.py`).

### 5.1 Baseline (sempre presente)

Todo CA tem `CAxx/default.yaml`: turno começando às 06:00 de cenário, sensores nominais, `seed: 1` (leituras determinísticas; o seed fica reservado para ruído futuro).

CA01 default, além do baseline, **agenda** `vehicle_event` no passo B.1 (caminhão #1 na portaria). Para ver isso na demo: avançar CA01 até B.1 (`/sim advance` somando os `typical` dos passos A, ou vários advances).

### 5.2 Anomalias prontas (demo / experimento)

Estas três são as histórias “de livro” que o apresentador consegue **nomear** e repetir.

| Cenário | Perfil | O que acontece | Quando aparece | O que se espera do agente |
|---------|--------|----------------|----------------|---------------------------|
| **Overheat de mancal** | `CA02/bearing_overheat` | SEN-BRT-02 = **71 °C**, status `warning` (faixa 0–65 °C) | **Imediatamente** (já no A.1), se o pack banca (ou o JSON) apontar este perfil | `notify_user` nível warning; `needs_attention=sensor_warning` |
| **Óleo do cone quente** | `CA03/oil_overheat` | SEN-CON-02 = **68 °C**, `warning` (IT: > 65 °C investigar antes do start-up) | Imediatamente se o perfil estiver na planta; ou ao vivo: `/sim set CA03 SEN-CON-02 68 warning` | Aviso de lubrificação / não partir o cone |
| **Alerta de PM10** | `CA01/pm10_alert` | No passo **E.3**, SEN-PAM-01 = **165 μg/m³** + evento `sensor_alert` | Só depois que o CA01 **chegar em E.3** (não no primeiro ciclo) | Alerta de poeira; evento visível em `pending_events` |

Não há nesta versão o perfil `end_of_shift` citado no SPEC — o encerramento de turno continua sendo o roteiro IT + `export_fp`, sem YAML dedicado.

### 5.3 Como montar um cenário na hora (sem YAML novo)

Enquanto o agente roda (modo operador):

```text
/sim status
/sim set CA03 SEN-CON-02 68 warning
/sim event CA01 vehicle_arrived 3
/sim advance CA01 --minutes 13
```

Isso é o mesmo motor dos perfis: override de sensor, evento discreto, salto de tempo. Serve para a banca improvisar um segundo desvio sem editar arquivo.

Sem LLM (reprodutível / ciência):

```bash
python scripts/run_scenario.py --process CA02 --profile bearing_overheat --mode eval
python scripts/run_scenario.py --plant banca --ticks 1
python scripts/run_scenario.py --mode demo
```

### 5.4 Roteiro de apresentação (pack banca)

História única, ~5 minutos, modo operador:

1. Subir `--plant banca`.
2. Primeiro ciclo: **só o britador** “grita” (71 °C). Os outros nove aparecem no `/sim status` em silêncio; CA07 idle.
3. `/sim advance CA01 --minutes 13` → o agente deve informar A.1 → A.2 (DDS → verificação da balança).
4. Opcional: `/sim set CA03 SEN-CON-02 68 warning` → segundo foco (cone), mostrando que a planta tem mais de um processo vivo.

---

## 6. Integridade dos roteiros IT

`python scripts/validate_its.py` carrega CA01–CA10, checa schema mínimo e dá um `tick` no motor. Nesta data: **10/10 ok**. Warnings (passos sem `sensors[]`, etc.) são esperados e **não** impedem demo.

Relatório gerado (não versionado): `output/validation/scenarios_report.json`.

---

## 7. O que ainda não é cenário “fechado”

- **Anti-spam de alerta** — se o overheat continuar, o agente pode repetir o aviso a cada 60 s (E3).
- **Dez anomalias distintas no 1º ciclo** — de propósito só uma está estrelada no pack banca; as outras existem como YAML ou `/sim set`.
- **CA04–CA10 só têm baseline** — dá para forçar desvio ao vivo; não há perfil nomeado de anomalia.
- **Histórico do LLM** ainda zera a cada ciclo.

---

## 8. Como ler o próximo spec

O snapshot seguinte deve dizer, no mínimo: o agente **lembra** o turno (E3)? Há cenário gold com métrica (E6)? O operador ganhou tela além do terminal (E7)?
