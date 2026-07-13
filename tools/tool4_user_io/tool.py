"""Implementação da Tool 4 — user_io (notify_user e ask_user via CLI)."""

from __future__ import annotations

from tools.base import BaseTool
from tools.tool4_user_io.prompt import ASK_USER_DESCRIPTION, NOTIFY_DESCRIPTION
from tools.tool4_user_io.schema import AskUserInput, NotifyInput, UserIOOutput

_LEVEL_PREFIX = {
    "info":     "[INFO    ]",
    "warning":  "[AVISO   ]",
    "critical": "[CRITICO ]",
}


class NotifyUserTool(BaseTool):
    name = "notify_user"
    description = NOTIFY_DESCRIPTION
    args_schema = NotifyInput

    def run(self, message: str, level: str = "info") -> UserIOOutput:
        prefix = _LEVEL_PREFIX.get(level, "[INFO    ]")
        print(f"\n{prefix} {message}\n")
        return UserIOOutput(action="notified")


class AskUserTool(BaseTool):
    name = "ask_user"
    description = ASK_USER_DESCRIPTION
    args_schema = AskUserInput

    def run(self, question: str) -> UserIOOutput:
        print(f"\n[AGENTE  ] {question}")
        try:
            answer = input("Você > ").strip()
        except EOFError:
            answer = ""
        return UserIOOutput(action="answered", user_response=answer)
