"""Descrições das ações da Tool 4 expostas ao LLM."""

NOTIFY_DESCRIPTION = (
    "Exibe uma notificação ao operador humano no terminal. "
    "Use para avisar sobre desvios de sensor, situações de alerta ou informações relevantes. "
    "Defina o nivel: 'info' para informações gerais, 'warning' para alertas moderados, "
    "'critical' para situações críticas que exigem ação imediata. "
    "Não use esta tool para fazer perguntas — use ask_user para isso."
)

ASK_USER_DESCRIPTION = (
    "Faz uma pergunta ao operador humano e aguarda a resposta. "
    "Use quando precisar de uma decisão do operador, de uma confirmação, "
    "ou de informação que só ele pode fornecer. "
    "A resposta do usuário será retornada e deve ser considerada no próximo passo do raciocínio."
)
