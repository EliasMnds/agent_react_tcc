"""Classificação e retry de erros da API — sem DeepSeek live."""

from __future__ import annotations

from unittest.mock import MagicMock

import openai

from core.error_handling import (
    classify_api_error,
    create_error_response,
    format_error_log,
    should_retry_error,
)


def test_classify_unknown_error() -> None:
    kind, retry, wait = classify_api_error(ValueError("x"))
    assert kind == "unknown"
    assert retry is False
    assert wait is None


def test_should_retry_stops_after_max() -> None:
    err = openai.APIConnectionError(message="timeout", request=MagicMock())
    should, _wait = should_retry_error(err, attempt=4, max_retries=3)
    assert should is False


def test_should_retry_connection_first_attempt() -> None:
    err = openai.APIConnectionError(message="timeout", request=MagicMock())
    should, wait = should_retry_error(err, attempt=1, max_retries=3)
    assert should is True
    assert wait > 0


def test_format_error_log_includes_context() -> None:
    text = format_error_log(
        ValueError("Test error message"),
        context="Test context",
        request_info="Test request",
        response_info="Test response",
    )
    assert "ValueError: Test error message" in text
    assert "Context: Test context" in text
    assert "Request: Test request" in text
    assert "Response: Test response" in text


def test_create_error_response_structure() -> None:
    body = create_error_response(ValueError("Test error message"), "Test context")
    assert body["error"] is True
    assert body["message"] == "Test error message"
    assert body["context"] == "Test context"
