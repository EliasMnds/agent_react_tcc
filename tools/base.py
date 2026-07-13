"""Contrato base para todas as tools do agente."""

from __future__ import annotations

from abc import ABC, abstractmethod

from pydantic import BaseModel


class BaseTool(ABC):
    """Toda tool deve ter nome, descrição, schema de entrada e método run."""

    name: str
    description: str
    args_schema: type[BaseModel]

    @abstractmethod
    def run(self, **kwargs) -> BaseModel:
        """Executa a tool com os argumentos fornecidos pelo LLM."""
        ...

    def to_openai_schema(self) -> dict:
        """Serializa a tool no formato esperado pela API OpenAI (functions)."""
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": self.args_schema.model_json_schema(),
            },
        }
