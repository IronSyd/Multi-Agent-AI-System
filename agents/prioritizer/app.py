import json
import logging
from datetime import datetime, timezone
from pathlib import Path


INPUT_FILE = "/data/summary.txt"
OUTPUT_FILE = "/data/prioritized.txt"
METRICS_FILE = "/data/metrics.json"
PRIORITY_KEYWORDS = [
    "urgent",
    "today",
    "asap",
    "important",
    "deadline",
    "critical",
    "action required",
]


class JSONFormatter(logging.Formatter):
    def format(self, record):
        return json.dumps(
            {
                "timestamp": datetime.fromtimestamp(record.created, tz=timezone.utc).isoformat(),
                "level": record.levelname,
                "agent": record.name,
                "message": record.getMessage(),
            }
        )


def configure_logger():
    handler = logging.StreamHandler()
    handler.setFormatter(JSONFormatter())
    logger = logging.getLogger("prioritizer")
    logger.handlers.clear()
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)
    logger.propagate = False
    return logger


logger = configure_logger()


def load_metrics(metrics_file):
    metrics_path = Path(metrics_file)
    if not metrics_path.exists():
        return {
            "run_started_at": datetime.now(timezone.utc).isoformat(),
            "run_finished_at": None,
            "pipeline_status": "success",
            "digest_generated": False,
            "agents": {},
        }
    return json.loads(metrics_path.read_text(encoding="utf-8"))


def save_metrics(metrics, metrics_file):
    metrics_path = Path(metrics_file)
    metrics_path.parent.mkdir(parents=True, exist_ok=True)
    metrics_path.write_text(json.dumps(metrics, indent=2), encoding="utf-8")


def score_line(line):
    lower_line = line.lower()
    return sum(1 for keyword in PRIORITY_KEYWORDS if keyword in lower_line)


def prioritize(input_file=INPUT_FILE, output_file=OUTPUT_FILE, metrics_file=METRICS_FILE):
    input_path = Path(input_file)
    output_path = Path(output_file)

    if input_path.exists():
        lines = [line.strip() for line in input_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    else:
        logger.warning("Input file %s does not exist. Writing empty prioritized output.", input_path)
        lines = []

    scored = [(line, score_line(line)) for line in lines]
    scored.sort(key=lambda item: item[1], reverse=True)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8") as handle:
        for line, score in scored:
            handle.write(f"[{score}] {line}\n")

    metrics = load_metrics(metrics_file)
    metrics.setdefault("agents", {})
    metrics["agents"]["prioritizer"] = {
        "items_in": len(lines),
        "items_out": len(scored),
        "error_count": 0,
    }
    save_metrics(metrics, metrics_file)
    logger.info("Prioritized %s items -> %s", len(scored), output_path)


if __name__ == "__main__":
    prioritize()
