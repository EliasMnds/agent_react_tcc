"""Custo em USD de uma sessão com a API DeepSeek, a partir do `usage` por chamada.

Tabela conferida em 2026-11-08 em https://api-docs.deepseek.com/quick_start/pricing
(USD por 1M de tokens). A DeepSeek cobra metade fora do horário de pico
(pico: 01:00-04:00 e 06:00-10:00 UTC, seg-sex, exceto feriados chineses).
O relatório traz os dois cenários (pico e fora de pico); o orçamento usa o pico,
que é o limite conservador.

Os nomes legados `deepseek-chat` e `deepseek-reasoner` não constam mais da página de
preços; a documentação de terceiros os trata como aliases cobrados na tarifa Flash.
Esse mapeamento é uma suposição declarada, e o relatório registra o nome do modelo
que a API devolveu em cada resposta.
"""

from __future__ import annotations

from dataclasses import dataclass

PRICING_SOURCE = "https://api-docs.deepseek.com/quick_start/pricing"
PRICING_CHECKED_AT = "2026-11-08"


@dataclass(frozen=True)
class Rate:
    """USD por 1M de tokens."""

    cache_hit: float
    cache_miss: float
    output: float


# (pico, fora de pico)
_FLASH = (Rate(0.006, 0.30, 1.20), Rate(0.003, 0.15, 0.60))
_PRO = (Rate(0.044, 1.32, 3.96), Rate(0.022, 0.66, 1.98))

RATES: dict[str, tuple[Rate, Rate]] = {
    "deepseek-flash": _FLASH,
    "deepseek-v4-flash": _FLASH,
    "deepseek-chat": _FLASH,  # alias legado (suposição)
    "deepseek-reasoner": _FLASH,  # alias legado (suposição)
    "deepseek-v4-pro": _PRO,
}


def rates_for(model: str) -> tuple[Rate, Rate]:
    key = (model or "").lower()
    if key in RATES:
        return RATES[key]
    for name, value in RATES.items():
        if key.startswith(name):
            return value
    return _FLASH


def cost_usd(
    *,
    model: str,
    cache_hit_tokens: int,
    cache_miss_tokens: int,
    completion_tokens: int,
    peak: bool,
) -> float:
    rate = rates_for(model)[0 if peak else 1]
    return (
        cache_hit_tokens * rate.cache_hit
        + cache_miss_tokens * rate.cache_miss
        + completion_tokens * rate.output
    ) / 1_000_000
