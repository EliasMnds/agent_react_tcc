"""Descrição da Tool 1 exposta ao LLM."""

DESCRIPTION = (
    "Consulta o estado atual dos processos industriais e a etapa corrente do roteiro IT "
    "(Instrução de Trabalho) de cada processo. "
    "Retorna: processos active/queued/idle/finished, passo atual (current_step_id), sequência, "
    "tempo na etapa (elapsed_in_step_minutes), duração típica e limiar de alerta "
    "(duration_alert_threshold_minutes), flag step_overdue, step_advanced e previous_step_id "
    "(quando o processo avançou desde a última consulta), sensores esperados no passo "
    "(expected_sensors), verificações aplicáveis (checks_summary) e "
    "fp_fields_current_step (campos da Folha de Processo a preencher no passo corrente, "
    "com fill_type e fill_trigger). "
    "O cenário progride automaticamente conforme o tempo simulado (duration.typical de cada "
    "passo no IT), um processo por vez. Quando o ativo termina, o campo handoff indica o "
    "próximo, que só começa depois da confirmação do operador no dashboard. "
    "Use esta tool no início de cada ciclo de monitoramento. "
    "Se process_id for informado, retorna apenas aquele processo; caso contrário, retorna todos."
)
