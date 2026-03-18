import json
import logging
import shutil
from datetime import datetime, timezone
from pathlib import Path


INPUT_FILE = "/data/prioritized.txt"
OUTPUT_FILE = "/output/daily_digest.md"
DATA_METRICS_FILE = "/data/metrics.json"
OUTPUT_METRICS_FILE = "/output/metrics.json"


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
    logger = logging.getLogger("formatter")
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


def format_to_markdown(
    input_file=INPUT_FILE,
    output_file=OUTPUT_FILE,
    data_metrics_file=DATA_METRICS_FILE,
    output_metrics_file=OUTPUT_METRICS_FILE,
):
    input_path = Path(input_file)
    output_path = Path(output_file)
    output_metrics_path = Path(output_metrics_file)

    if input_path.exists():
        lines = [line.strip() for line in input_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    else:
        logger.warning("Input file %s does not exist. Writing empty digest.", input_path)
        lines = []

    today = datetime.now().strftime("%Y-%m-%d")
    rendered_lines = ["# Your Daily AI Digest", "", f"**Date:** {today}", "", "## Top Insights", ""]

    if lines:
        for line in lines:
            if "] " in line and line.startswith("["):
                score = line.split("]")[0][1:]
                content = line.split("] ", 1)[1]
                rendered_lines.append(f"- **Priority {score}**: {content}")
            else:
                rendered_lines.append(f"- {line}")
    else:
        rendered_lines.append("No items available.")

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text("\n".join(rendered_lines) + "\n", encoding="utf-8")

    metrics = load_metrics(data_metrics_file)
    metrics.setdefault("agents", {})
    metrics["agents"]["formatter"] = {
        "items_formatted": len(lines),
        "error_count": 0,
    }
    metrics["run_finished_at"] = datetime.now(timezone.utc).isoformat()
    summarizer_metrics = metrics["agents"].get("summarizer", {})
    metrics["pipeline_status"] = "degraded" if summarizer_metrics.get("used_fallback") else "success"
    metrics["digest_generated"] = output_path.exists()

    save_metrics(metrics, data_metrics_file)
    output_metrics_path.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(data_metrics_file, output_metrics_file)
    logger.info("Digest written to %s", output_path)


if __name__ == "__main__":
    format_to_markdown()
