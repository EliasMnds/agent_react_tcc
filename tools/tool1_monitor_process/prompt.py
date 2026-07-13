"""Descrição da Tool 1 exposta ao LLM."""

DESCRIPTION = (
    "Consulta o estado atual dos processos industriais e a etapa corrente do roteiro IT "
    "(Instrução de Trabalho) de cada processo. "
    "Retorna: processos ativos/idle/finished, passo atual (current_step_id), sequência, "
    "tempo na etapa (elapsed_in_step_minutes), duração típica e limiar de alerta "
    "(duration_alert_threshold_minutes), flag step_overdue, sensores esperados no passo "
    "(expected_sensors) e verificações aplicáveis (checks_summary). "
    "O cenário avança automaticamente entre passos conforme o tempo decorre. "
    "Use esta tool no início de cada ciclo de monitoramento. "
    "Se process_id for informado, retorna apenas aquele processo; caso contrário, retorna todos."
)
