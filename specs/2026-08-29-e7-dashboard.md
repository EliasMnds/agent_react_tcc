# Épico E7 — Dashboard de demonstração (MVP)

| Campo | Valor |
|-------|-------|
| Data | 2026-08-29 |
| Status | snapshot |
| Escopo | FastAPI + HTML polling, HITL no mesmo broker, kiosk CSS |
| Predecessor | [`specs/2026-08-29-e6-avaliacao.md`](2026-08-29-e6-avaliacao.md) |

O operador e a banca passam a ter uma página ao lado do terminal. A API **só lê** o `SimulationEngine` / `FpStore` / `AgentLog` — não tem opinião sobre a planta. Cards CA01–CA10 vêm de `get_monitor_output()`. Sem React, sem Streamlit, sem WebSocket: `fetch` a cada 1 s.

`python main.py --mode operador --plant banca --dashboard` sobe uvicorn numa thread daemon (porta **8765**). O terminal operador continua silencioso no Rich. Browser e stdin alimentam o mesmo `UserInputBroker` (`submit_answer` / `submit_chat`). Confirmar FP no Chrome é o mesmo `s`/`n` do painel.

`/?kiosk=1` (ou `/presentation`) aumenta a fonte dos cards em alerta (≥ 28 px), esconde chat/sim/log e mostra só processos `needs_attention`. Pack banca **não muda**: o dashboard espelha o tick 1 com CA02 a 71 °C.

Rotas: `GET /health`, `/api/plant`, `/api/processes/{id}/sensors`, `/api/fp/{id}`, `/api/log`, `/api/ask`; `POST /api/answer`, `/api/chat`, `/api/sim` (mesmo contrato de `execute_command`). OpenAPI em `/docs`.

Fora deste corte: SPA Node, autenticar, app mobile, substituir o terminal.

## Como testar

```bash
python main.py --mode operador --plant banca --dashboard
# http://127.0.0.1:8765
# http://127.0.0.1:8765/?kiosk=1
pytest tests/test_dashboard_api.py -q
```
