"""Testes do histórico seletivo entre ciclos (E3-T2)."""

from __future__ import annotations

import json
from unittest.mock import patch

from core.state import (
    AgentState,
    select_persistent_messages,
    trim_persistent,
)


def _assistant_tools(call_id: str, name: str) -> dict:
    return {
        "role": "assistant",
        "content": "",
        "tool_calls": [
            {
                "id": call_id,
                "type": "function",
                "function": {"name": name, "arguments": "{}"},
            }
        ],
    }


def _tool(call_id: str, payload: dict | str) -> dict:
    content = payload if isinstance(payload, str) else json.dumps(payload, ensure_ascii=False)
    return {"role": "tool", "content": content, "tool_call_id": call_id}


def test_reset_cycle_drops_monitor_json_keeps_ask_user() -> None:
    with patch("core.state.build_system_prompt", return_value="system"):
        state = AgentState()

    huge = {"processes": [{"blob": "x" * 5000}]}
    state.add_trigger(
        "Novo ciclo de monitoramento autônomo iniciado. Verifique processos."
    )
    state.messages.append(_assistant_tools("c1", "monitor_process"))
    state.add_tool_result("c1", huge)
    state.add_assistant("Tudo normal neste ciclo.")

    state.messages.append(_assistant_tools("c2", "ask_user"))
    state.add_tool_result(
        "c2",
        {"action": "answered", "user_response": "confirmo Data=12/07/2026"},
    )
    state.add_assistant("Campo confirmado.")

    state.reset_cycle()

    contents = [m.get("content", "") for m in state.messages]
    joined = " ".join(c if isinstance(c, str) else "" for c in contents)
    assert "confirmo Data=12/07/2026" in joined
    assert "x" * 100 not in joined
    assert state.messages[0]["role"] == "system"
    assert not any(
        (m.get("content") or "").startswith("Novo ciclo de monitoramento")
        for m in state.messages
        if m.get("role") == "user"
    )


def test_reset_twice_keeps_ask_response_and_bounds_size() -> None:
    with patch("core.state.build_system_prompt", return_value="system"):
        state = AgentState()

    state.add_trigger("O operador enviou uma mensagem: confirma FP?")
    state.messages.append(_assistant_tools("c2", "ask_user"))
    state.add_tool_result(
        "c2",
        {"action": "answered", "user_response": "confirmo Data=12/07/2026"},
    )
    state.add_assistant("Campo gravado.")

    state.reset_cycle()
    state.add_trigger("Novo ciclo de monitoramento autônomo iniciado. segundo tick.")
    state.messages.append(_assistant_tools("m2", "monitor_process"))
    state.add_tool_result("m2", {"payload": "z" * 400})
    state.add_assistant("Sem novidade.")
    state.reset_cycle()

    joined = " ".join(
        m.get("content") or "" for m in state.messages if isinstance(m.get("content"), str)
    )
    assert "confirmo Data=12/07/2026" in joined
    assert "z" * 50 not in joined
    assert len(state.messages) <= 1 + 8


def test_drop_oldest_persistent_when_over_keep() -> None:
    messages = [{"role": "system", "content": "s"}]
    for i in range(6):
        messages.append({"role": "user", "content": f"O operador enviou uma mensagem: n{i}"})
        messages.append({"role": "assistant", "content": f"resp {i}"})
    trimmed = trim_persistent(messages, keep=4)
    texts = [m.get("content") for m in trimmed if m.get("role") != "system"]
    assert texts == [
        "O operador enviou uma mensagem: n4",
        "resp 4",
        "O operador enviou uma mensagem: n5",
        "resp 5",
    ]


def test_trim_drops_orphan_tool_block() -> None:
    messages = [
        {"role": "system", "content": "s"},
        _assistant_tools("a1", "ask_user"),
        _tool("a1", {"action": "answered", "user_response": "ok"}),
        {"role": "user", "content": "O operador enviou uma mensagem: oi"},
        {"role": "assistant", "content": "olá"},
    ]
    trimmed = trim_persistent(messages, keep=3)
    assert trimmed[0]["role"] == "system"
    assert trimmed[1]["role"] == "user"
    assert trimmed[2]["role"] == "assistant"
    assert not any(m.get("role") == "tool" for m in trimmed)


def test_select_keeps_mixed_round_if_ask_user_present() -> None:
    messages = [
        {"role": "system", "content": "s"},
        {
            "role": "assistant",
            "content": "",
            "tool_calls": [
                {
                    "id": "t1",
                    "type": "function",
                    "function": {"name": "monitor_process", "arguments": "{}"},
                },
                {
                    "id": "t2",
                    "type": "function",
                    "function": {"name": "ask_user", "arguments": "{}"},
                },
            ],
        },
        _tool("t1", {"huge": True}),
        _tool("t2", {"action": "answered", "user_response": "sim"}),
    ]
    kept = select_persistent_messages(messages)
    roles = [m["role"] for m in kept]
    assert roles == ["system", "assistant", "tool", "tool"]
    assert any("sim" in (m.get("content") or "") for m in kept)
