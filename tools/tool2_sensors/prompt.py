"""Descrição da Tool 2 exposta ao LLM."""

DESCRIPTION = (
    "Lê os valores atuais de todos os sensores de um processo específico. "
    "Para cada sensor retorna o valor medido, a unidade, a faixa esperada e o status "
    "('normal', 'warning' ou 'critical'). "
    "Use esta tool após monitor_process para inspecionar em detalhe os sensores de um processo ativo. "
    "Sensores com status 'warning' ou 'critical' devem ser analisados e possivelmente reportados ao usuário."
)
