# Roteiro de defesa (~15–20 min)

O que o binário **faz**. Comando canónico:

```bash
python main.py --mode operador --plant banca --dashboard
```

Terminal operador silencioso (Rich). Browser em `http://127.0.0.1:8765`. Kiosk (projetor): `http://127.0.0.1:8765/?kiosk=1`. OpenAPI: `http://127.0.0.1:8765/docs`.

Não há voz (E11 fora). Não fingir ingest de PDF. Pack banca inalterado: tick 1 com CA02 a 71 °C.

## 0. Setup (antes da banca, ~5 min fora do relógio)

1. Python 3.10+, `pip install -r requirements.txt`.
2. Copiar `.env.example` → `.env` com `DEEPSEEK_API_KEY` (só necessário para o ReAct *live*).
3. Opcional, sanity offline: `pytest -m unit`.
4. **Não** exigir `python scripts/ingest.py` para esta demo. O flatten das ITs e a planta bastam; `consult_manual` só se o índice Chroma existir.

Se a API DeepSeek estiver instável, ir direto ao [plano B](#plano-b-sem-api).

## 1. Minuto a minuto

| Min | O quê | O que a banca deve ver |
|-----|--------|-------------------------|
| 0–1 | Arranque | `python main.py --mode operador --plant banca --dashboard`. Terminal **quase mudo**. No browser, dez cards; **CA02 em atenção** (mancal 71 °C). |
| 1–3 | Kiosk | Abrir `/?kiosk=1`: só processos `needs_attention`, fonte grande. Voltar à vista normal se precisar de detalhe. |
| 3–6 | Segundo ciclo / anti-spam | Esperar o tick (~60 s) **ou** não insistir no relógio: explicar que o 2.º aviso do mesmo 71 °C é *suppressed* (`TurnMemory`). Não reaparecer o mesmo banner. |
| 6–9 | Simulação ao vivo | Terminal: `/sim advance CA01 --minutes 13` **ou** botão **advance CA01 13** no painel Demo. Próximo ciclo: transição A.1→A.2. Botão **CA02 71 warning** / `/sim set CA02 SEN-BRT-02 71 warning` só se o card tiver sido resetado; no pack banca o 71 °C **já** está no tick 1. |
| 9–13 | FP HITL | Após o advance (e/ou `vehicle_arrived`), o agente deve `ask_user`. Operador: **`s`** confirma, **`n`** recusa (terminal ou caixa HITL do dashboard — mesmo broker). Não gravar FP sem confirmação. |
| 13–16 | Manual | Se o índice RAG existir: no chat, pedir o passo A.2 do CA01 e exigir a **citation** (`IT_CA01.json · A.2`). Se **não** houver ingest: mostrar flatten/IT (`data/processo_ouro/IT_CA01.json`) e o gold `CA01_manual_a2` — não improvisar “consultei o PDF”. |
| 16–18 | Export | Quando fizer sentido no turno: `export_fp` (agente) ou explicar `output/fp/`. JSON + PDF gerados pelo tool, não por um editor. |
| 18–20 | Fecho | Uma planta, um broker, dashboard só lê. Limitações em uma frase: simulação ≠ SCADA; eval publicado = replay, não live. |

Atalhos úteis no operador:

```text
/sim status
/sim advance CA01 --minutes 13
/sim event CA01 vehicle_arrived 1
/sim reset-turn
```

No dashboard (fora do kiosk): botões **CA02 71 warning**, **advance CA01 13**, **vehicle_arrived CA01**.

## Plano B — sem API

Se DeepSeek falhar, timeout, ou a chave não estiver no ar:

1. **Eval replay (offline, ~20 s):**

   ```bash
   python scripts/run_eval.py --actor replay
   ```

   Esperado: `gold_pass_rate` 100% (8/8), alvo ≥ 90%. Opcional: `--actor both` para mostrar rules em 50%.

2. **Dois traces HTML já no git** (abrir no browser, sem servidor):

   - [docs/examples/trace_CA02_warning.html](examples/trace_CA02_warning.html) — notify 71 °C.
   - [docs/examples/trace_CA01_fp.html](examples/trace_CA01_fp.html) — `fill_fp_field` DDS.

3. **OpenAPI sem LLM:** se o processo Python ainda estiver de pé com `--dashboard`, `http://127.0.0.1:8765/docs` documenta planta/FP/log. Os GET continuam a ler o `SimulationEngine` mesmo com o agente parado no raciocínio — se o processo tiver caído, não insistir; os HTML e o `run_eval` bastam.

Não simular ingest PDF. Não mostrar voz. Não afirmar que o plano B “é o ReAct live”.
