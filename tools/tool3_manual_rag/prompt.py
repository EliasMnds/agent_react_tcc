"""Descrição da Tool 3 exposta ao LLM."""

DESCRIPTION = (
    "Consulta o manual técnico (RT/FP/PDS/IT) de um processo específico "
    "em busca de informações contextuais. "
    "RT: roteiro de processo (objetivo, pré-requisitos, macro-etapas). "
    "FP: folha de processo de campo (checklist, log, VCQ). "
    "PDS: painel de sensores (faixas, alertas, ações). "
    "IT: instrução de trabalho detalhada (sequências A–F, micro-passos, gatilhos). "
    "O roteiro operacional em tempo real vem de monitor_process; use esta tool "
    "para contexto/procedimento adicional, não como substituto do estado da planta. "
    "A observation inclui citation (ex.: IT_CA01.json · A.2) e trechos curtos. "
    "Sempre repita citation na fala final ao operador quando usar o resultado. "
    "Forneça process_id (ex: 'CA01') e uma query descrevendo o que você quer saber."
)
