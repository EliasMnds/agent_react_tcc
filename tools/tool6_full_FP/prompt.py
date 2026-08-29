GET_FP_STATUS_DESCRIPTION = (
    "Consulta o estado da Folha de Processo (FP) de um processo. "
    "Use actionable_fields (não pending_fields) para decidir o que perguntar agora: "
    "auto_validated com proposed_value/proposed_source, on_completion do passo que acabou, "
    "condicionais só com desvio, seção D quando houver vehicle_event (use next_row_id). "
    "Não pergunte cabeçalho (Data/Turno) de todos os processos no tick."
)

FILL_FP_FIELD_DESCRIPTION = (
    "Grava um campo da Folha de Processo (FP). "
    "OBRIGATÓRIO: chame ask_user antes; só chame esta tool com operator_confirmed=true "
    "usando o user_response confirmado. "
    "Em auto_validated, value vazio usa a proposta do sensor. "
    "Campo conditional sem desvio é recusado. "
    "Para log de caminhões (seção D), use next_row_id de get_fp_status (1, 2, ...)."
)

EXPORT_FP_DESCRIPTION = (
    "Exporta a Folha de Processo preenchida para JSON e PDF em output/fp/. "
    "Use ao encerrar o turno ou na passagem de turno."
)