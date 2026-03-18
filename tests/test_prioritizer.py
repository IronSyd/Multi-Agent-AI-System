import json

from helpers import load_agent_module


prioritizer_app = load_agent_module("prioritizer")


def test_urgent_keyword_scores_one():
    assert prioritizer_app.score_line("This is urgent") == 1


def test_multiple_keywords_stack():
    assert prioritizer_app.score_line("Urgent and important deadline") == 3


def test_no_keywords_scores_zero():
    assert prioritizer_app.score_line("Regular project update") == 0


def test_scoring_is_case_insensitive():
    assert prioritizer_app.score_line("URGENT DEADLINE ASAP") == 3


def test_prioritize_sorts_scores_and_updates_metrics(tmp_path):
    input_file = tmp_path / "summary.txt"
    input_file.write_text(
        "Regular project update\nUrgent deadline today\nImportant action required\n",
        encoding="utf-8",
    )
    output_file = tmp_path / "prioritized.txt"
    metrics_file = tmp_path / "metrics.json"

    prioritizer_app.prioritize(input_file=input_file, output_file=output_file, metrics_file=metrics_file)

    lines = output_file.read_text(encoding="utf-8").splitlines()
    assert lines[0].startswith("[3] Urgent deadline today")
    assert lines[1].startswith("[2] Important action required")
    assert lines[2].startswith("[0] Regular project update")
    metrics = json.loads(metrics_file.read_text(encoding="utf-8"))
    assert metrics["agents"]["prioritizer"]["items_in"] == 3
    assert metrics["agents"]["prioritizer"]["items_out"] == 3
