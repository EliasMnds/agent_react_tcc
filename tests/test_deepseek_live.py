"""Chamada real à API DeepSeek — skip sem chave."""

from __future__ import annotations

import os

import pytest
from openai import OpenAI

import config

_PLACEHOLDER = "sua-chave-aqui"


def _has_real_key() -> bool:
    key = os.getenv("DEEPSEEK_API_KEY") or config.DEEPSEEK_API_KEY
    return bool(key) and key != _PLACEHOLDER


pytestmark = pytest.mark.skipif(
    not _has_real_key(),
    reason="DEEPSEEK_API_KEY ausente ou placeholder",
)


def test_deepseek_basic_completion() -> None:
    client = OpenAI(api_key=config.DEEPSEEK_API_KEY, base_url=config.DEEPSEEK_BASE_URL)
    response = client.chat.completions.create(
        model=config.DEEPSEEK_MODEL,
        messages=[{"role": "user", "content": "Responda só: ok"}],
        temperature=0.1,
        max_tokens=16,
    )
    assert response.choices
    assert response.choices[0].message
