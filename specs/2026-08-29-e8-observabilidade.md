# Épico E8 — Observabilidade e auditoria (MVP)

| Campo | Valor |
|-------|-------|
| Data | 2026-08-29 |
| Status | snapshot |
| Escopo | JSONL diário no AgentLog, HTML de um ciclo, GET /metrics in-memory |
| Predecessor | [`specs/2026-08-29-e7-dashboard.md`](2026-08-29-e7-dashboard.md) |

O dashboard E7 continua com o ring buffer de 200 eventos. O mesmo `AgentLog.record()` grava `output/logs/agent_YYYY-MM-DD.jsonl` quando `LOG_JSONL=true` (default). Kinds: `cycle_start`, `trigger`, `tool_call`, `tool_result`, `notify`, `ask_user`, `final_answer`, `error`, `cycle_end` (`duration_ms`; `tokens` só se a API mandar). Pack banca **não muda**.

`python scripts/analyze_logs.py output/logs/agent_YYYY-MM-DD.jsonl` conta ciclos, tools, notifies e erros. `python scripts/export_trace.py --log docs/examples/agent_ca02_warning.jsonl --cycle 1` gera HTML auto-contido. Exemplo versionado: [`docs/examples/trace_CA02_warning.html`](../docs/examples/trace_CA02_warning.html) (fixture gold CA02, sem DeepSeek).

`GET /metrics` no FastAPI do dashboard expõe `agent_cycles_total`, `tool_errors_total`, `api_retries_total`. O runner E6 incrementa ciclos no replay/rules.

Fora deste corte: PDF, Prometheus server, tokens obrigatórios, segundo logger.

## Como testar

```bash
pytest tests/test_audit_log.py tests/test_export_trace.py tests/test_eval_runner.py tests/test_dashboard_api.py -q
python scripts/analyze_logs.py docs/examples/agent_ca02_warning.jsonl
python scripts/export_trace.py --log docs/examples/agent_ca02_warning.jsonl --cycle 1 -o /tmp/trace.html
```
