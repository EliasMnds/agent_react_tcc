"""Descrições das ações da Tool 4 expostas ao LLM."""

NOTIFY_DESCRIPTION = (
    "Exibe uma notificação ao operador humano no terminal. "
    "Use para avisar sobre desvios de sensor, situações de alerta ou informações relevantes. "
    "Defina o nivel: 'info' para informações gerais, 'warning' para alertas moderados, "
    "'critical' para situações críticas que exigem ação imediata. "
    "Passe process_id, e em alertas também sensor_id e kind='alert'. "
    "Em transições de passo, kind='step' com previous_step_id e current_step_id. "
    "kind='info' para avisos genéricos (não entram na memória de alerta). "
    "Se a observation vier action='suppressed', o operador já viu aquele alerta — não insista. "
    "Não use esta tool para fazer perguntas — use ask_user para isso."
)

ASK_USER_DESCRIPTION = (
    "Faz uma pergunta ao operador humano e aguarda a resposta. "
    "Use quando precisar de uma decisão do operador, de uma confirmação, "
    "ou de informação que só ele pode fornecer. "
    "Para propostas de campo da FP, passe process_id, section, field e, se houver, "
    "proposed_value e proposed_source (sensor). "
    "O operador responde s/sim para aceitar, n/não para recusar, ou outro texto para substituir. "
    "Se a observation vier action='skipped', o campo foi recusado ou já perguntado neste turno. "
    "A resposta do usuário (valor confirmado) estará em user_response."
)
