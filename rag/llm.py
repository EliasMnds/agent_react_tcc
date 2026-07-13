"""Adapter DeepSeek para geração de texto no pipeline RAG."""

from __future__ import annotations

from functools import lru_cache

from openai import OpenAI

import config


class DeepSeekLLM:
    """Wrapper com interface .complete() compatível com o pipeline RAG."""

    def complete(self, prompt: str) -> str:
        client = OpenAI(
            api_key=config.DEEPSEEK_API_KEY,
            base_url=config.DEEPSEEK_BASE_URL,
        )
        response = client.chat.completions.create(
            model=config.RAG_DEEPSEEK_MODEL,
            messages=[{"role": "user", "content": prompt}],
            temperature=0.1,
            timeout=config.API_TIMEOUT,
        )
        return response.choices[0].message.content or ""


@lru_cache(maxsize=1)
def get_rag_llm() -> DeepSeekLLM:
    return DeepSeekLLM()
