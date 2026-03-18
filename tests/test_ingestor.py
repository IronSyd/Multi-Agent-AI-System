import json

from helpers import load_agent_module


ingestor_app = load_agent_module("ingestor")


def test_ingest_orders_files_and_records_metrics(tmp_path):
    input_dir = tmp_path / "input"
    input_dir.mkdir()
    (input_dir / "b.txt").write_text("Second file", encoding="utf-8")
    (input_dir / "a.txt").write_text("First file", encoding="utf-8")
    output_file = tmp_path / "ingested.txt"
    metrics_file = tmp_path / "metrics.json"

    ingestor_app.ingest(input_dir=input_dir, output_file=output_file, metrics_file=metrics_file)

    content = output_file.read_text(encoding="utf-8")
    assert content.index("--- a.txt ---") < content.index("--- b.txt ---")
    metrics = json.loads(metrics_file.read_text(encoding="utf-8"))
    assert metrics["agents"]["ingestor"]["files_processed"] == 2
    assert metrics["agents"]["ingestor"]["files_failed"] == 0


def test_ingest_skips_unreadable_files(tmp_path, monkeypatch):
    input_dir = tmp_path / "input"
    input_dir.mkdir()
    (input_dir / "good.txt").write_text("Readable", encoding="utf-8")
    (input_dir / "broken.txt").write_text("Broken", encoding="utf-8")
    output_file = tmp_path / "ingested.txt"
    metrics_file = tmp_path / "metrics.json"

    original_read_text = ingestor_app.Path.read_text

    def fake_read_text(self, *args, **kwargs):
        if self.name == "broken.txt":
            raise OSError("boom")
        return original_read_text(self, *args, **kwargs)

    monkeypatch.setattr(ingestor_app.Path, "read_text", fake_read_text)

    ingestor_app.ingest(input_dir=input_dir, output_file=output_file, metrics_file=metrics_file)

    content = output_file.read_text(encoding="utf-8")
    metrics = json.loads(metrics_file.read_text(encoding="utf-8"))
    assert "Readable" in content
    assert "broken.txt" not in content
    assert metrics["agents"]["ingestor"]["files_processed"] == 1
    assert metrics["agents"]["ingestor"]["files_failed"] == 1


def test_ingest_handles_empty_input_directory(tmp_path):
    input_dir = tmp_path / "input"
    input_dir.mkdir()
    output_file = tmp_path / "ingested.txt"
    metrics_file = tmp_path / "metrics.json"

    ingestor_app.ingest(input_dir=input_dir, output_file=output_file, metrics_file=metrics_file)

    assert output_file.read_text(encoding="utf-8") == ""
    metrics = json.loads(metrics_file.read_text(encoding="utf-8"))
    assert metrics["agents"]["ingestor"]["files_processed"] == 0
