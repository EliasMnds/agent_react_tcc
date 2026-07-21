"""Implementação da Tool 4 — user_io (notify_user e ask_user via CLI)."""

from __future__ import annotations

import config
from core.ui import get_ui
from tools.base import BaseTool
from tools.tool4_user_io.prompt import ASK_USER_DESCRIPTION, NOTIFY_DESCRIPTION
from tools.tool4_user_io.schema import AskUserInput, NotifyInput, UserIOOutput


class NotifyUserTool(BaseTool):
    name = "notify_user"
    description = NOTIFY_DESCRIPTION
    args_schema = NotifyInput

    def run(self, message: str, level: str = "info") -> UserIOOutput:
        if not (config.SILENT_USER_IO and config.VERBOSE):
            get_ui().notify(message, level)
        return UserIOOutput(action="notified")


class AskUserTool(BaseTool):
    name = "ask_user"
    description = ASK_USER_DESCRIPTION
    args_schema = AskUserInput

    def run(self, question: str) -> UserIOOutput:
        answer = get_ui().ask(question)
        return UserIOOutput(action="answered", user_response=answer)
