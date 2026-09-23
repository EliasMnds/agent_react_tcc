"""Registro central de tools: converte, descobre e despacha chamadas do LLM."""

from __future__ import annotations

import json

from tools.base import BaseTool


class ToolRegistry:
    def __init__(self) -> None:
        self._tools: dict[str, BaseTool] = {}

    def register(self, tool: BaseTool) -> None:
        self._tools[tool.name] = tool

    def to_openai_tools(self, names: frozenset[str] | set[str] | None = None) -> list[dict]:
        """Retorna a lista de schemas no formato esperado pela API OpenAI."""
        tools = self._tools.values()
        if names is not None:
            tools = [t for t in tools if t.name in names]
        return [t.to_openai_schema() for t in tools]

    def dispatch(self, name: str, arguments: str | dict) -> str:
        """
        Executa a tool pelo nome e retorna o resultado serializado como JSON string.

        Os argumentos passados pelo LLM são validados contra o args_schema da tool
        (via Pydantic), garantindo que campos desconhecidos sejam ignorados e que
        tipos sejam coercidos corretamente.
        """
        if name not in self._tools:
            return json.dumps({"error": f"Tool '{name}' não encontrada."})

        tool = self._tools[name]

        if isinstance(arguments, str):
            try:
                raw_kwargs = json.loads(arguments)
            except json.JSONDecodeError:
                raw_kwargs = {}
        else:
            raw_kwargs = arguments if arguments else {}

        # Valida e filtra campos via Pydantic (ignora campos extras do LLM)
        try:
            validated = tool.args_schema.model_validate(raw_kwargs)
            kwargs = validated.model_dump(exclude_none=False)
        except Exception:
            kwargs = raw_kwargs

        try:
            result = tool.run(**kwargs)
            return result.model_dump_json()
        except Exception as exc:
            return json.dumps({"error": str(exc)})
