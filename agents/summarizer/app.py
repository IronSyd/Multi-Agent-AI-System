import json
import logging
import time
from datetime import datetime, timezone
from pathlib import Path

from openai import APIError, OpenAI, RateLimitError


INPUT_FILE = "/data/ingested.txt"
OUTPUT_FILE = "/data/summary.txt"
METRICS_FILE = "/data/metrics.json"
MODEL = "gpt-4o-mini"
MAX_RETRIES = 3
RETRY_DELAY = 5
SYSTEM_PROMPT = (
    "You are a helpful assistant that summarizes long text into key bullet points. "
    "Each bullet should be one concise sentence capturing a core insight."
)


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
    logger = logging.getLogger("summarizer")
    logger.handlers.clear()
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)
    logger.propagate = False
    return logger


logger = configure_logger()


class SummarizationError(RuntimeError):
    def __init__(self, message, metrics):
        super().__init__(message)
        self.metrics = metrics


def default_metrics(input_chars):
    return {
        "input_chars": input_chars,
        "latency_ms": None,
        "prompt_tokens": None,
        "completion_tokens": None,
        "total_tokens": None,
        "retry_count": 0,
        "error_count": 0,
        "used_fallback": False,
    }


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


def get_client():
    return OpenAI()


def extract_usage(response):
    usage = getattr(response, "usage", None)
    return {
        "prompt_tokens": getattr(usage, "prompt_tokens", None),
        "completion_tokens": getattr(usage, "completion_tokens", None),
        "total_tokens": getattr(usage, "total_tokens", None),
    }


def summarize(text, retries=MAX_RETRIES, client_factory=None, sleep_fn=time.sleep):
    user_text = text[:8000]
    metrics = default_metrics(len(user_text))
    client_factory = client_factory or get_client

    for attempt in range(retries):
        started = time.perf_counter()
        try:
            client = client_factory()
            response = client.chat.completions.create(
                model=MODEL,
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": user_text},
                ],
                max_tokens=1000,
                temperature=0.3,
            )
            metrics["latency_ms"] = int((time.perf_counter() - started) * 1000)
            metrics.update(extract_usage(response))
            content = response.choices[0].message.content or ""
            return content.strip(), metrics
        except RateLimitError:
            metrics["retry_count"] += 1
            wait = RETRY_DELAY * (attempt + 1)
            logger.warning("Rate limited. Retrying in %ss...", wait)
            sleep_fn(wait)
        except APIError as exc:
            metrics["error_count"] = 1
            raise SummarizationError(str(exc), metrics) from exc
        except Exception as exc:
            metrics["error_count"] = 1
            raise SummarizationError(str(exc), metrics) from exc

    metrics["error_count"] = 1
    raise SummarizationError("Max retries exceeded for LLM API call", metrics)


def main(input_file=INPUT_FILE, output_file=OUTPUT_FILE, metrics_file=METRICS_FILE):
    input_path = Path(input_file)
    output_path = Path(output_file)
    metrics = load_metrics(metrics_file)

    try:
        raw_text = input_path.read_text(encoding="utf-8")
    except Exception as exc:
        logger.error("Failed to read %s: %s", input_path, exc)
        summary = f"Summarization failed: {exc}"
        summarizer_metrics = default_metrics(0)
        summarizer_metrics["error_count"] = 1
        summarizer_metrics["used_fallback"] = True
    else:
        if not raw_text.strip():
            logger.warning("Empty input. Writing fallback summary.")
            summary = "No content to summarize."
            summarizer_metrics = default_metrics(0)
            summarizer_metrics["used_fallback"] = True
        else:
            try:
                summary, summarizer_metrics = summarize(raw_text)
            except SummarizationError as exc:
                logger.error("Summarization failed: %s", exc)
                summary = f"Summarization failed: {exc}"
                summarizer_metrics = exc.metrics
                summarizer_metrics["used_fallback"] = True

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(summary, encoding="utf-8")

    metrics.setdefault("agents", {})
    metrics["agents"]["summarizer"] = summarizer_metrics
    save_metrics(metrics, metrics_file)
    logger.info("Summary written to %s", output_path)


if __name__ == "__main__":
    main()
