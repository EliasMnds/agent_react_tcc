"""Descrição da tool acknowledge_warning exposta ao LLM."""

DESCRIPTION = (
    "Registra a decisão do operador sobre um sensor em warning no processo ativo. "
    "action='resolve' quando o warning foi tratado: a leitura volta ao normal e o passo segue. "
    "action='bypass' quando o operador decide seguir mesmo assim: o warning continua visível "
    "como aceito e o passo é liberado, sem pular o resto do roteiro. "
    "Chame somente depois de ask_user e da resposta do operador. "
    "Não escolha resolve ou bypass por conta própria."
)
