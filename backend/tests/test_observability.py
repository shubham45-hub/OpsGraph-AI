import json
import logging

from unittest.mock import Mock

from observability.logger import JSONFormatter

from observability.llm_tracker import (
    tracked_invoke
)

from observability.cache import (
    get_cached_result,
    set_cached_result,
    clear_rag_cache
)


def test_json_logging():

    record = logging.LogRecord(
        name="opsgraph.test",
        level=logging.INFO,
        pathname="test.py",
        lineno=1,
        msg="Test message",
        args=(),
        exc_info=None
    )

    result = json.loads(
        JSONFormatter().format(record)
    )

    assert result["level"] == "INFO"

    assert result["message"] == (
        "Test message"
    )


def test_llm_tracking():

    model = Mock()

    model.invoke.return_value = Mock(
        usage_metadata={
            "input_tokens": 100,
            "output_tokens": 50
        },
        response_metadata={}
    )

    result = tracked_invoke(
        model,
        "Analyze incident",
        "test-model"
    )

    assert result.usage_metadata[
        "input_tokens"
    ] == 100

    model.invoke.assert_called_once()


def test_cache():

    clear_rag_cache()

    assert get_cached_result(
        "test-key"
    ) is None

    set_cached_result(
        "test-key",
        ["runbook"]
    )

    assert get_cached_result(
        "test-key"
    ) == ["runbook"]

    clear_rag_cache()