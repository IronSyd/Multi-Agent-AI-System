# Multi-Agent Digest

`multi-agent-digest` is a four-stage Python pipeline that turns raw text inputs into a daily Markdown brief. Each stage runs in its own container, writes its output to a shared volume, and exits before the next stage starts.

## Architecture

The pipeline is synchronous and sequential:

1. `ingestor` reads raw files from `data/input/` and combines them into `data/ingested.txt`.
2. `summarizer` calls OpenAI once to turn the ingested text into `data/summary.txt`.
3. `prioritizer` scores each summary line with rule-based keyword matching and writes `data/prioritized.txt`.
4. `formatter` renders the final Markdown digest to `output/daily_digest.md` and copies metrics to `output/metrics.json`.

Every agent emits JSON logs, so Docker Compose gives you a single timeline with container-name prefixes and structured log bodies.

## Project Structure

```text
multi-agent-digest/
├── agents/
│   ├── ingestor/
│   ├── summarizer/
│   ├── prioritizer/
│   └── formatter/
├── data/
│   ├── input/
│   ├── ingested.txt
│   ├── summary.txt
│   ├── prioritized.txt
│   └── metrics.json
├── output/
│   ├── daily_digest.md
│   └── metrics.json
├── tests/
├── .env
├── .gitignore
├── docker-compose.yml
└── README.md
```

## Setup

### 1. Add your API key

Update `.env` in the project root:

```env
OPENAI_API_KEY=sk-your-key-here
```

Docker Compose reads `.env` automatically and substitutes `${OPENAI_API_KEY}` into the summarizer container at runtime.
If you leave the key blank, the pipeline still completes, but the summarizer writes a fallback message and `output/metrics.json` marks the run as `degraded`.

### 2. Add raw input files

Put plain-text files in `data/input/`. The repo already includes sample seed files:

- `data/input/newsletter_ai.txt`
- `data/input/meeting_notes.txt`

You can also add your own `.txt` or `.md` files. The ingestor reads regular files alphabetically with `sorted(os.listdir(...))`, which keeps the order stable across machines.

## Running the Pipeline

```bash
docker compose up --build
```

PowerShell:

```powershell
docker compose up --build
```

Example log stream:

```text
agent_ingestor    | {"timestamp": "2026-03-18T10:00:01+00:00", "level": "INFO", "agent": "ingestor", "message": "Ingested 2 files -> /data/ingested.txt"}
agent_summarizer  | {"timestamp": "2026-03-18T10:00:03+00:00", "level": "INFO", "agent": "summarizer", "message": "Summary written to /data/summary.txt"}
agent_prioritizer | {"timestamp": "2026-03-18T10:00:03+00:00", "level": "INFO", "agent": "prioritizer", "message": "Prioritized 5 items -> /data/prioritized.txt"}
agent_formatter   | {"timestamp": "2026-03-18T10:00:03+00:00", "level": "INFO", "agent": "formatter", "message": "Digest written to /output/daily_digest.md"}
```

When the run finishes, open:

- `output/daily_digest.md`
- `output/metrics.json`

`/data` is the internal pipeline handoff volume. `/output` is the host-visible final artifact location.

## Sample Seed Data

`data/input/newsletter_ai.txt`

```text
AI Weekly Roundup - January 2025
OpenAI released a new reasoning model this week.
URGENT: New EU AI Act regulations take effect in March.
Google announced updates to their Gemini model family.
A startup raised $50M for AI-powered code review tools.
```

`data/input/meeting_notes.txt`

```text
Team Standup Notes - Monday
IMPORTANT: Deadline for Q1 report is this Friday.
Action required: Review the updated API documentation.
Sprint velocity is on track. No blockers reported.
```

Illustrative digest output after a successful run:

```markdown
# Your Daily AI Digest

**Date:** 2025-01-20

## Top Insights

- **Priority 3**: IMPORTANT: Deadline for Q1 report due Friday
- **Priority 2**: URGENT: New EU AI Act regulations in March
- **Priority 1**: Action required: Review the updated API docs
- **Priority 0**: OpenAI released a new reasoning model
- **Priority 0**: Sprint velocity is on track
```

The date above is illustrative, and live summarizer wording can vary. Exact output matching should use mocked summarizer responses in tests.

## Observability

Every agent uses the same `JSONFormatter`, which emits one JSON log line with:

- `timestamp`
- `level`
- `agent`
- `message`

The pipeline also writes `output/metrics.json` with:

- `run_started_at`
- `run_finished_at`
- `pipeline_status`
- `digest_generated`
- per-agent counters and timing under `agents`

The most useful metrics in this version are:

- ingested file counts
- summarizer latency
- summarizer token usage
- retry and error counts
- whether the final digest was generated

## Running Tests

```bash
pip install pytest openai
python -m pytest tests/ -v
```

PowerShell:

```powershell
python -m pip install pytest openai
python -m pytest tests/ -v
```

The tests import the agent modules directly, so you can validate the core logic without building Docker images.

## Manual Integration Test

Bash:

```bash
mkdir -p data/input
cat > data/input/test.txt <<'EOF'
Urgent: quarterly report due today
Regular standup notes, no blockers
EOF

docker compose up --build
test -f output/daily_digest.md && echo "File exists: PASS" || echo "File missing: FAIL"
grep -q "Priority" output/daily_digest.md && echo "Content check: PASS" || echo "Content check: FAIL"
```

PowerShell:

```powershell
New-Item -ItemType Directory -Force -Path data/input | Out-Null
@'
Urgent: quarterly report due today
Regular standup notes, no blockers
'@ | Set-Content -Path data/input/test.txt

docker compose up --build
if (Test-Path output/daily_digest.md) { "File exists: PASS" } else { "File missing: FAIL" }
if (Select-String -Path output/daily_digest.md -Pattern "Priority" -Quiet) { "Content check: PASS" } else { "Content check: FAIL" }
```

## Automating Daily Execution

### Windows Task Scheduler

Create a scheduled task with a daily trigger and an action that runs Docker Compose through WSL:

```text
wsl -e bash -lc "cd '/mnt/c/path/to/multi-agent-digest' && docker compose up --build"
```

Replace the path with your real project location. Quoting the path matters if the directory contains spaces. This setup assumes Docker Desktop is installed and WSL integration is available.

## Troubleshooting

### Container exits with an OOM error

Large files or LLM processing may exceed the summarizer memory limit. Increase the limit in `docker-compose.yml` under `deploy.resources.limits.memory`. A common next step is `1G`.

### Rate limit errors from OpenAI

The summarizer retries temporary `RateLimitError` responses automatically with increasing waits of `5`, `10`, and `15` seconds. If rate limits continue, check your OpenAI usage caps or try again later.

### `depends_on` does not wait for completion

This project depends on:

```yaml
condition: service_completed_successfully
```

That behavior requires Docker Compose v2. Without it, `depends_on` only waits for a container to start, not to finish.

### Compose warns that `version` is obsolete

Recent Docker Compose releases may warn that the top-level `version` field is obsolete and ignored. That warning is harmless for this project and does not affect the sequential pipeline behavior.

### Permission denied on `/output`

Start by fixing host permissions on the mounted folder. On Unix-like hosts:

```bash
chmod -R 777 ./output
```

This project keeps user-management changes out of v1, so host-volume permissions are the first fix to try.

### `OPENAI_API_KEY` not found

Make sure `.env` lives in the same folder as `docker-compose.yml`. You can verify substitution with:

```bash
docker compose config
```

### Optional Ollama note

Ollama is not part of v1, but if you later add a local-model variant on Linux and `host.docker.internal` does not resolve, add:

```yaml
extra_hosts:
  - "host.docker.internal:host-gateway"
```

## Future Enhancements

- Replace the shared volume with Redis or RabbitMQ so agents can react to events in real time instead of running on a schedule.
- Add a feedback or evaluator agent that scores digest quality and tunes summarizer prompts over time.
