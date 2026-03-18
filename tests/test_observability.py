import json
import logging

from helpers import load_agent_module


ingestor_app = load_agent_module("ingestor")


def test_json_formatter_emits_expected_keys():
    formatter = ingestor_app.JSONFormatter()
    record = logging.LogRecord(
        name="ingestor",
        level=logging.INFO,
        pathname=__file__,
        lineno=10,
        msg="hello",
        args=(),
        exc_info=None,
    )

    payload = json.loads(formatter.format(record))
    assert set(payload) == {"timestamp", "level", "agent", "message"}
    assert payload["level"] == "INFO"
    assert payload["agent"] == "ingestor"
    assert payload["message"] == "hello"
