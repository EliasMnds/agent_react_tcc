"""Testes de sanidade do registry de tools."""

from __future__ import annotations

from main import _build_registry

EXPECTED_TOOLS = (
    "monitor_process",
    "sensors",
    "consult_manual",
    "notify_user",
    "ask_user",
    "get_current_time",
    "get_fp_status",
    "fill_fp_field",
    "export_fp",
)


def test_registry_has_nine_tools() -> None:
    registry = _build_registry()
    schemas = registry.to_openai_tools()
    names = {s["function"]["name"] for s in schemas}
    assert len(schemas) == 9
    assert names == set(EXPECTED_TOOLS)


def test_each_tool_has_valid_openai_schema() -> None:
    registry = _build_registry()
    for schema in registry.to_openai_tools():
        assert schema["type"] == "function"
        fn = schema["function"]
        assert fn["name"] in EXPECTED_TOOLS
        assert isinstance(fn["description"], str) and fn["description"]
        assert isinstance(fn["parameters"], dict)


if __name__ == "__main__":
    test_registry_has_nine_tools()
    print("OK test_registry_has_nine_tools")

    test_each_tool_has_valid_openai_schema()
    print("OK test_each_tool_has_valid_openai_schema")

    print("\nTodos os testes passaram.")
