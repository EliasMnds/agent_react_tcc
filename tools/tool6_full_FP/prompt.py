"""Descrições das tools da Tool 6 expostas ao LLM."""

GET_FP_STATUS_DESCRIPTION = (
    "Consulta o estado da Folha de Processo (FP) de um processo: campos já preenchidos "
    "no turno e campos pendentes do passo corrente do roteiro IT. "
    "Use após monitor_process para saber o que falta preencher."
)

FILL_FP_FIELD_DESCRIPTION = (
    "Grava um campo da Folha de Processo (FP). "
    "OBRIGATÓRIO: chame ask_user antes para confirmar seção, campo e valor proposto; "
    "só chame esta tool com operator_confirmed=true após confirmação do operador. "
    "Para log de caminhões (seção D), use row_id incremental (1, 2, ...) por caminhão."
)

EXPORT_FP_DESCRIPTION = (
    "Exporta a Folha de Processo preenchida para JSON e PDF em output/fp/. "
    "Use ao encerrar o turno ou na passagem de turno."
)
