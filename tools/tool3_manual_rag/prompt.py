"""Descrição da Tool 3 exposta ao LLM."""

DESCRIPTION = (
    "Consulta o manual técnico (RT/FP/PDS/IT) de um processo específico "
    "em busca de informações contextuais. "
    "RT: roteiro de processo (objetivo, pré-requisitos, macro-etapas). "
    "FP: folha de processo de campo (checklist, log, VCQ). "
    "PDS: painel de sensores (faixas, alertas, ações). "
    "IT: instrução de trabalho detalhada (sequências A–F, micro-passos, gatilhos). "
    "Use quando precisar de mais contexto para entender um desvio ou "
    "confirmar o procedimento correto de resposta a uma situação. "
    "Forneça process_id (ex: 'CA01') e uma query descrevendo o que você quer saber."
)
