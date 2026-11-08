"""Implementação da Tool 4 — user_io (notify_user e ask_user via CLI)."""

from __future__ import annotations

import config
from core.agent_log import AgentLog
from core.turn_memory import (
    TurnMemory,
    extract_process_id,
    extract_sensor_id,
    extract_step_ids,
    infer_kind,
)
from core.ui import get_ui
from simulation.engine import SimulationEngine
from tools.base import BaseTool
from tools.tool4_user_io.prompt import ASK_USER_DESCRIPTION, NOTIFY_DESCRIPTION
from tools.tool4_user_io.schema import AskUserInput, NotifyInput, UserIOOutput
from tools.tool6_full_FP.fp_assist import interpret_fp_reply


class NotifyUserTool(BaseTool):
    name = "notify_user"
    description = NOTIFY_DESCRIPTION
    args_schema = NotifyInput

    def run(
        self,
        message: str,
        level: str = "info",
        process_id: str = "",
        sensor_id: str = "",
        kind: str = "",
        previous_step_id: str = "",
        current_step_id: str = "",
    ) -> UserIOOutput:
        pid = process_id or extract_process_id(message)
        sid = sensor_id or extract_sensor_id(message)
        from_step = previous_step_id
        to_step = current_step_id
        if not from_step and not to_step:
            from_step, to_step = extract_step_ids(message)

        resolved_kind = infer_kind(
            kind=kind or "",
            message=message,
            sensor_id=sid,
            previous_step_id=from_step,
            current_step_id=to_step,
        )
        memory = TurnMemory.get()

        if resolved_kind == "alert" and pid:
            if not memory.should_notify_alert(pid, sid, level):
                AgentLog.get().record(
                    "notify",
                    message,
                    dashboard_kind="notify",
                    level=level,
                    process_id=pid,
                    notify_kind=resolved_kind,
                    action="suppressed",
                )
                return UserIOOutput(action="suppressed")
            memory.record_alert(pid, sid, level)
        elif resolved_kind == "step" and pid and to_step:
            if not memory.should_notify_step(pid, from_step, to_step):
                AgentLog.get().record(
                    "notify",
                    message,
                    dashboard_kind="notify",
                    level=level,
                    process_id=pid,
                    notify_kind=resolved_kind,
                    action="suppressed",
                )
                return UserIOOutput(action="suppressed")
            memory.record_step(pid, from_step, to_step)

        if not (config.SILENT_USER_IO and config.VERBOSE):
            get_ui().notify(message, level)
        AgentLog.get().record(
            "notify",
            message,
            dashboard_kind="notify",
            level=level,
            process_id=pid,
            sensor_id=sid,
            notify_kind=resolved_kind,
            action="notified",
        )
        return UserIOOutput(action="notified")


class AskUserTool(BaseTool):
    name = "ask_user"
    description = ASK_USER_DESCRIPTION
    args_schema = AskUserInput

    def run(
        self,
        question: str,
        process_id: str = "",
        section: str = "",
        field: str = "",
        proposed_value: str = "",
        proposed_source: str = "",
        row_id: int = 0,
    ) -> UserIOOutput:
        memory = TurnMemory.get()
        if process_id and section and field and memory.has_fp(process_id, section, field, row_id):
            return UserIOOutput(
                action="skipped",
                user_response="(campo já perguntado/gravado neste turno)",
            )

        ui = get_ui()
        fp_meta = None
        if process_id and section and field:
            fp_meta = {
                "process_id": process_id,
                "section": section,
                "field": field,
                "proposed_value": proposed_value,
                "proposed_source": proposed_source,
                "row_id": row_id,
            }
        AgentLog.get().set_pending_ask({"question": question, "fp": fp_meta})
        AgentLog.get().record(
            "ask_user",
            question,
            dashboard_kind="ask_user",
            fp=fp_meta,
        )
        # Pergunta pendente: o relógio do cenário corre a ×1 até a resposta.
        sim = SimulationEngine.get()
        sim.set_ask_pending(True)
        try:
            try:
                answer = ui.ask(question, fp=fp_meta)
            except TypeError:
                answer = ui.ask(question)
        finally:
            AgentLog.get().clear_pending_ask()
            sim.set_ask_pending(False)

        if fp_meta is not None:
            action, confirmed = interpret_fp_reply(answer, proposed_value)
            if action == "skipped":
                return UserIOOutput(action="skipped", user_response="(recusado pelo operador)")
            memory.record_fp(process_id, section, field, row_id)
            return UserIOOutput(action="answered", user_response=confirmed)

        return UserIOOutput(action="answered", user_response=answer)
