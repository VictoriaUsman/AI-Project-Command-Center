# Project Command Center
<img width="1672" height="842" alt="image" src="https://github.com/user-attachments/assets/aa67c076-23d6-44e7-8bde-d7a4bef3dd82" />


An AI agent that monitors your project across tools and automatically keeps everything moving. It reads from GitHub, Jira, Slack, Google Calendar, Notion, and Gmail — then uses Claude to detect blockers, summarize progress, send follow-up reminders, prepare meeting briefs, and escalate risks.

## What it does

- **Daily health scan** — Every weekday at 8 AM, scans all connected tools and produces a project health report with blockers, risks, completed work, and next priorities
- **Blocker detection** — Finds stale PRs, unanswered Slack questions, overdue tickets, missing approvals, and dependency risks
- **Follow-up reminders** — Sends polite Slack DMs to teammates who own blocked items
- **Meeting briefs** — Generates standup and review agendas at 7:30 AM from live project data
- **Risk escalation** — Alerts the project lead when deadlines are at risk
- **Task extraction** — Parses meeting notes or chat messages into structured Jira tickets
- **Dashboard** — Streamlit UI with health gauge, blocker charts, PR/ticket tables, trend graphs, and a task extractor

## Prerequisites

- Python 3.12+
- Docker + Docker Compose (for containerized deployment)
- API credentials for whichever integrations you want to enable (all are optional individually)

## Setup

```bash
# 1. Clone and install
pip install -r requirements.txt

# 2. Copy and fill in credentials
cp .env.example .env
# Edit .env with your API keys

# 3. Configure your project
# Edit config.yaml — set project name, Jira project key, GitHub repo, Slack channels, etc.
```

## Configuration

All settings live in `config.yaml`. The most important fields:

| Field | Description |
|---|---|
| `project.name` | Shown in reports and the dashboard |
| `project.lead_slack_id` | Slack user ID that receives risk escalation DMs |
| `project.slack_alert_channel` | Channel where daily reports are posted |
| `connectors.*.enabled` | Set `false` to skip any integration |
| `reports.dry_run` | **Default `true`** — log actions instead of sending. Set `false` to go live |
| `schedule.daily_scan` | Cron expression for the daily scan (default: `0 8 * * 1-5`) |

### Environment variables (`.env`)

```
ANTHROPIC_API_KEY=sk-ant-...

GITHUB_TOKEN=ghp_...
JIRA_EMAIL=you@company.com
JIRA_API_TOKEN=...
SLACK_BOT_TOKEN=xoxb-...
NOTION_TOKEN=secret_...

# Path to Google service account JSON (used for both Calendar and Gmail)
GOOGLE_CREDENTIALS_JSON=/app/credentials/google_credentials.json
GOOGLE_SERVICE_ACCOUNT_EMAIL=my-sa@project.iam.gserviceaccount.com
```

### Google credentials

Calendar and Gmail both use a [Google service account](https://cloud.google.com/iam/docs/service-accounts). Download the JSON key and place it at the path set in `GOOGLE_CREDENTIALS_JSON`. If the file is missing, those two connectors are skipped silently.

## Running

### One-time scan (no scheduler)

```bash
python main.py --once
```

Runs a full scan, prints the markdown report to the console, and saves it to `output/report_<timestamp>.md`. Good for testing your configuration.

### Persistent scheduler

```bash
python main.py
```

Starts the APScheduler process. Runs the daily scan and meeting briefs on the cron schedule from `config.yaml`. Ctrl+C to stop.

### Docker

```bash
# Dashboard only (no credentials needed — uses mock data)
docker-compose up dashboard
# → http://localhost:8501

# Full stack (scheduler + dashboard)
docker-compose up

# One-time scan via Docker
docker-compose run --rm command-center python main.py --once
```

Place your Google service account JSON in `./credentials/` before running — it's volume-mounted into the container at `/app/credentials/`.

## Dashboard

```bash
streamlit run dashboard/app.py
# → http://localhost:8501
```

The dashboard works without any API keys — it loads realistic mock data by default. Once you run a real scan, saved reports appear in the sidebar's **Load Report** dropdown.

**Tabs:** Overview · Blockers · Pull Requests · Tickets · Risks · Meetings · Task Extractor

## Project structure

```
agents/          # Claude-powered AI agents (orchestrator, blocker detector, summarizer, etc.)
connectors/      # One file per integration; all extend BaseConnector
models/          # Pydantic data models (snapshot.py)
reports/         # Markdown + Slack Block Kit report builder
scheduler/       # APScheduler cron jobs
dashboard/       # Streamlit app + Plotly charts
tests/           # Mock data generator (no external dependencies)
config.yaml      # All settings
.env             # Secrets (never commit)
```

## Adding an integration

1. Create `connectors/my_connector.py` extending `BaseConnector`, implement `async fetch() -> dict`
2. Register it in `ProjectOrchestrator.__init__` (`agents/orchestrator.py`)
3. Map its output in `_build_snapshot()` to a Pydantic model
4. Add a config block in `config.yaml`

## Dry run vs live

`reports.dry_run: true` (the default) means:
- Slack messages and DMs are **logged, not sent**
- Jira ticket creation is **skipped**
- No data leaves your machine except the Claude API call for AI analysis

Change to `false` in `config.yaml` when ready to go live.
