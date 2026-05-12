# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Commands

```bash
# Install dependencies
pip install -r requirements.txt

# Run one scan and print the report (no scheduler, no API keys needed in dry_run mode)
python main.py --once

# Run one scan with verbose logging
python main.py --once --verbose

# Start the scheduler (runs daily at times configured in config.yaml)
python main.py

# Launch the Streamlit dashboard (mock data works without API keys)
streamlit run dashboard/app.py

# Verify mock data + charts render without errors
python -c "
import sys; sys.path.insert(0, '.')
from tests.mock_data import generate_mock_report, generate_trend_data
from dashboard.charts import calculate_health_score
r = generate_mock_report(); print('OK', len(r.blockers), 'blockers', calculate_health_score(r.blockers, r.risks), 'score')
"

# Docker
docker-compose up dashboard          # dashboard only, port 8501
docker-compose up command-center     # scheduler service
docker-compose up                    # both
```

## Architecture

### Data flow

```
Connectors (parallel fetch) → ProjectSnapshot → AI Agents (parallel) → ProjectHealthReport
                                                                              ↓
                                                               Slack post / DMs / escalation
```

`ProjectOrchestrator.run_daily_scan()` in `agents/orchestrator.py` is the top-level entry point. It:
1. Calls all six connectors in parallel via `asyncio.gather()`
2. Assembles raw dicts into a `ProjectSnapshot` (Pydantic, `models/snapshot.py`)
3. Runs `BlockerDetector`, `ProjectSummarizer`, and `RiskEscalator` in parallel
4. Builds a `ProjectHealthReport` and hands it to `HealthReportBuilder`
5. Posts to Slack, sends follow-up DMs, and escalates critical risks

### Claude API pattern

Every agent uses **tool_use** (not free text) to get structured JSON back from Claude. The pattern is always:
- Define a tool with a strict JSON schema
- Pass `tool_choice={"type": "tool", "name": "<tool>"}` to force the response
- Extract `block.input` from the `tool_use` content block
- The **system prompt is cached** with `cache_control: {"type": "ephemeral"}` on every agent

`MeetingBriefAgent` is the only exception — it returns free-form markdown (plain text response).

### Connector contract

All connectors extend `BaseConnector` (`connectors/base.py`). The only method to implement is `async fetch() -> dict`. Always call `safe_fetch()` from outside — it handles `enabled: false` and swallows all exceptions so one failed integration never blocks the rest.

Return shapes:
- GitHub → `{"pull_requests": [...], "issues": [...]}`
- Jira → `{"tickets": [...]}`
- Slack → `{"messages": [...]}`
- GCal → `{"events": [...]}`
- Notion → `{"pages": [...]}`
- Gmail → `{"threads": [...]}`

PyGithub and the Jira library are synchronous — both connectors wrap their calls in `loop.run_in_executor(None, self._fetch_sync)`.

### dry_run mode

`config.yaml → reports.dry_run: true` (default). When true, **no Slack messages are sent and no Jira tickets are created** — actions are logged instead. All send paths check this flag before calling the real API. Set to `false` in `.env` or `config.yaml` to go live.

### Adding a new connector

1. Create `connectors/my_connector.py` extending `BaseConnector`, implement `fetch()` returning a dict
2. Add it to `ProjectOrchestrator.__init__` in `agents/orchestrator.py`
3. Add connector config block to `config.yaml`
4. Map its output key in `_build_snapshot()` to the appropriate Pydantic model

### Dashboard

`dashboard/app.py` is a standalone Streamlit app. It imports from `models/`, `tests/mock_data.py`, and `dashboard/charts.py`. It does **not** call the orchestrator or any connectors directly — it reads `ProjectHealthReport` objects (mock or loaded from `output/*.json`). The Streamlit theme is configured in `.streamlit/config.toml` (dark, `textColor = "#F1F5F9"`).

### Google credentials

Both `GCalConnector` and `GmailConnector` read the same service account JSON file at `GOOGLE_CREDENTIALS_JSON`. If the file path is missing or the file doesn't exist, both connectors log a warning and return `{}` — they do not raise. Set `GOOGLE_SERVICE_ACCOUNT_EMAIL` in `.env` for Gmail's `awaiting_response` detection.
