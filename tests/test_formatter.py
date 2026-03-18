import json
from datetime import datetime

from helpers import load_agent_module


formatter_app = load_agent_module("formatter")


class FixedDateTime:
    @classmethod
    def now(cls, tz=None):
        if tz is not None:
            return datetime(2025, 1, 20, 7, 0, 0, tzinfo=tz)
        return datetime(2025, 1, 20, 7, 0, 0)

    @classmethod
    def fromtimestamp(cls, *args, **kwargs):
        return datetime.fromtimestamp(*args, **kwargs)


def test_formatter_renders_priority_bullets(tmp_path, monkeypatch):
    monkeypatch.setattr(formatter_app, "datetime", FixedDateTime)
    input_file = tmp_path / "prioritized.txt"
    input_file.write_text("[2] Urgent task\nPlain line\n", encoding="utf-8")
    output_file = tmp_path / "daily_digest.md"
    data_metrics_file = tmp_path / "metrics.json"
    data_metrics_file.write_text(
        json.dumps({"agents": {"summarizer": {"used_fallback": False}}}),
        encoding="utf-8",
    )
    output_metrics_file = tmp_path / "output_metrics.json"

    formatter_app.format_to_markdown(
        input_file=input_file,
        output_file=output_file,
        data_metrics_file=data_metrics_file,
        output_metrics_file=output_metrics_file,
    )

    content = output_file.read_text(encoding="utf-8")
    assert "# Your Daily AI Digest" in content
    assert "**Date:** 2025-01-20" in content
    assert "- **Priority 2**: Urgent task" in content
    assert "- Plain line" in content


def test_formatter_writes_empty_state_and_metrics(tmp_path, monkeypatch):
    monkeypatch.setattr(formatter_app, "datetime", FixedDateTime)
    input_file = tmp_path / "prioritized.txt"
    input_file.write_text("", encoding="utf-8")
    output_file = tmp_path / "daily_digest.md"
    data_metrics_file = tmp_path / "metrics.json"
    data_metrics_file.write_text(
        json.dumps({"agents": {"summarizer": {"used_fallback": True}}}),
        encoding="utf-8",
    )
    output_metrics_file = tmp_path / "output_metrics.json"

    formatter_app.format_to_markdown(
        input_file=input_file,
        output_file=output_file,
        data_metrics_file=data_metrics_file,
        output_metrics_file=output_metrics_file,
    )

    content = output_file.read_text(encoding="utf-8")
    metrics = json.loads(output_metrics_file.read_text(encoding="utf-8"))
    assert "No items available." in content
    assert metrics["pipeline_status"] == "degraded"
    assert metrics["digest_generated"] is True
