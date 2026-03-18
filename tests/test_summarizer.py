import json
from types import SimpleNamespace

from helpers import load_agent_module


summarizer_app = load_agent_module("summarizer")


class FakeRateLimitError(Exception):
    pass


class FakeAPIError(Exception):
    pass


def make_response(content, prompt_tokens=11, completion_tokens=7, total_tokens=18):
    return SimpleNamespace(
        choices=[SimpleNamespace(message=SimpleNamespace(content=content))],
        usage=SimpleNamespace(
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            total_tokens=total_tokens,
        ),
    )


def test_summarize_truncates_input_and_records_usage():
    captured = {}

    class FakeClient:
        def __init__(self):
            self.chat = SimpleNamespace(completions=SimpleNamespace(create=self.create))

        def create(self, **kwargs):
            captured["payload"] = kwargs["messages"][1]["content"]
            return make_response("- concise bullet")

    summary, metrics = summarizer_app.summarize(
        "a" * 9000,
        client_factory=FakeClient,
        sleep_fn=lambda _seconds: None,
    )

    assert len(captured["payload"]) == 8000
    assert summary == "- concise bullet"
    assert metrics["input_chars"] == 8000
    assert metrics["prompt_tokens"] == 11
    assert metrics["completion_tokens"] == 7
    assert metrics["total_tokens"] == 18


def test_summarize_retries_on_rate_limit(monkeypatch):
    monkeypatch.setattr(summarizer_app, "RateLimitError", FakeRateLimitError)
    attempts = {"count": 0}
    waits = []

    class FakeClient:
        def __init__(self):
            self.chat = SimpleNamespace(completions=SimpleNamespace(create=self.create))

        def create(self, **kwargs):
            attempts["count"] += 1
            if attempts["count"] < 3:
                raise FakeRateLimitError("rate limited")
            return make_response("- recovered")

    summary, metrics = summarizer_app.summarize(
        "important text",
        client_factory=FakeClient,
        sleep_fn=lambda seconds: waits.append(seconds),
    )

    assert summary == "- recovered"
    assert metrics["retry_count"] == 2
    assert waits == [5, 10]


def test_main_writes_empty_input_fallback(tmp_path):
    input_file = tmp_path / "ingested.txt"
    input_file.write_text("", encoding="utf-8")
    output_file = tmp_path / "summary.txt"
    metrics_file = tmp_path / "metrics.json"

    summarizer_app.main(input_file=input_file, output_file=output_file, metrics_file=metrics_file)

    assert output_file.read_text(encoding="utf-8") == "No content to summarize."
    metrics = json.loads(metrics_file.read_text(encoding="utf-8"))
    assert metrics["agents"]["summarizer"]["used_fallback"] is True
    assert metrics["agents"]["summarizer"]["error_count"] == 0


def test_main_writes_failure_fallback_and_metrics(tmp_path, monkeypatch):
    monkeypatch.setattr(summarizer_app, "APIError", FakeAPIError)
    input_file = tmp_path / "ingested.txt"
    input_file.write_text("Urgent update", encoding="utf-8")
    output_file = tmp_path / "summary.txt"
    metrics_file = tmp_path / "metrics.json"

    class FakeClient:
        def __init__(self):
            self.chat = SimpleNamespace(completions=SimpleNamespace(create=self.create))

        def create(self, **kwargs):
            raise FakeAPIError("bad gateway")

    monkeypatch.setattr(summarizer_app, "get_client", FakeClient)

    summarizer_app.main(input_file=input_file, output_file=output_file, metrics_file=metrics_file)

    assert "Summarization failed: bad gateway" in output_file.read_text(encoding="utf-8")
    metrics = json.loads(metrics_file.read_text(encoding="utf-8"))
    assert metrics["agents"]["summarizer"]["used_fallback"] is True
    assert metrics["agents"]["summarizer"]["error_count"] == 1
