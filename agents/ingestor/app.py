import json
import logging
from datetime import datetime, timezone
from pathlib import Path


INPUT_DIR = "/data/input"
OUTPUT_FILE = "/data/ingested.txt"
METRICS_FILE = "/data/metrics.json"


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
    logger = logging.getLogger("ingestor")
    logger.handlers.clear()
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)
    logger.propagate = False
    return logger


logger = configure_logger()


def initialize_metrics():
    return {
        "run_started_at": datetime.now(timezone.utc).isoformat(),
        "run_finished_at": None,
        "pipeline_status": "success",
        "digest_generated": False,
        "agents": {},
    }


def save_metrics(metrics, metrics_file):
    metrics_path = Path(metrics_file)
    metrics_path.parent.mkdir(parents=True, exist_ok=True)
    metrics_path.write_text(json.dumps(metrics, indent=2), encoding="utf-8")


def ingest(input_dir=INPUT_DIR, output_file=OUTPUT_FILE, metrics_file=METRICS_FILE):
    input_path = Path(input_dir)
    output_path = Path(output_file)
    metrics = initialize_metrics()

    content_parts = []
    files_processed = 0
    files_failed = 0

    if input_path.exists():
        for file_path in sorted(input_path.iterdir(), key=lambda path: path.name):
            if not file_path.is_file():
                continue
            try:
                file_content = file_path.read_text(encoding="utf-8")
                content_parts.append(f"--- {file_path.name} ---\n")
                content_parts.append(file_content)
                content_parts.append("\n")
                files_processed += 1
            except Exception as exc:
                files_failed += 1
                logger.error("Failed to read %s: %s", file_path.name, exc)
    else:
        logger.warning("Input directory %s does not exist", input_path)

    if files_processed == 0:
        logger.warning("No input files found in %s", input_path)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text("".join(content_parts), encoding="utf-8")

    metrics["agents"]["ingestor"] = {
        "files_processed": files_processed,
        "files_failed": files_failed,
        "error_count": files_failed,
    }
    save_metrics(metrics, metrics_file)
    logger.info("Ingested %s files -> %s", files_processed, output_path)


if __name__ == "__main__":
    ingest()
