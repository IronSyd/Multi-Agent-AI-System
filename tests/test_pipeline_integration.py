import json
from types import SimpleNamespace

from helpers import load_agent_module


ingestor_app = load_agent_module("ingestor")
summarizer_app = load_agent_module("summarizer")
prioritizer_app = load_agent_module("prioritizer")
formatter_app = load_agent_module("formatter")


def make_response(content):
    return SimpleNamespace(
        choices=[SimpleNamespace(message=SimpleNamespace(content=content))],
        usage=SimpleNamespace(prompt_tokens=12, completion_tokens=9, total_tokens=21),
    )


def test_pipeline_end_to_end_with_mocked_summarizer(tmp_path, monkeypatch):
    data_dir = tmp_path / "data"
    output_dir = tmp_path / "output"
    input_dir = data_dir / "input"
    input_dir.mkdir(parents=True)
    output_dir.mkdir()

    (input_dir / "newsletter_ai.txt").write_text(
        "OpenAI released a new reasoning model.\nURGENT: New EU AI Act regulations.\n",
        encoding="utf-8",
    )
    (input_dir / "meeting_notes.txt").write_text(
        "IMPORTANT: Deadline for Q1 report is Friday.\nAction required: Review API docs.\n",
        encoding="utf-8",
    )

    ingested_file = data_dir / "ingested.txt"
    summary_file = data_dir / "summary.txt"
    prioritized_file = data_dir / "prioritized.txt"
    metrics_file = data_dir / "metrics.json"
    digest_file = output_dir / "daily_digest.md"
    output_metrics_file = output_dir / "metrics.json"

    class FakeClient:
        def __init__(self):
            self.chat = SimpleNamespace(completions=SimpleNamespace(create=self.create))

        def create(self, **kwargs):
            return make_response(
                "\n".join(
                    [
                        "IMPORTANT: Deadline for Q1 report due Friday",
                        "URGENT: New EU AI Act regulations in March",
                        "Action required: Review the updated API docs",
                        "OpenAI released a new reasoning model",
                    ]
                )
            )

    monkeypatch.setattr(summarizer_app, "get_client", FakeClient)

    ingestor_app.ingest(input_dir=input_dir, output_file=ingested_file, metrics_file=metrics_file)
    summarizer_app.main(input_file=ingested_file, output_file=summary_file, metrics_file=metrics_file)
    prioritizer_app.prioritize(input_file=summary_file, output_file=prioritized_file, metrics_file=metrics_file)
    formatter_app.format_to_markdown(
        input_file=prioritized_file,
        output_file=digest_file,
        data_metrics_file=metrics_file,
        output_metrics_file=output_metrics_file,
    )

    digest = digest_file.read_text(encoding="utf-8")
    metrics = json.loads(output_metrics_file.read_text(encoding="utf-8"))

    assert digest_file.exists()
    assert output_metrics_file.exists()
    assert "Priority" in digest
    assert metrics["digest_generated"] is True
    assert metrics["pipeline_status"] == "success"
    assert set(metrics["agents"]) == {"ingestor", "summarizer", "prioritizer", "formatter"}
