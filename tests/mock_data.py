"""Realistic mock data generator for the Project Command Center dashboard."""
from __future__ import annotations

import random
from datetime import datetime, timedelta, timezone

from faker import Faker

from models.snapshot import (
    Blocker,
    CalendarEvent,
    EmailThread,
    JiraTicket,
    NotionPage,
    ProjectHealthReport,
    ProjectSnapshot,
    PullRequest,
    RiskAlert,
    SlackMessage,
)

fake = Faker()
fake.seed_instance(42)
random.seed(42)

_PR_STATUSES = ["open", "open", "open", "stale", "stale", "draft", "review_requested", "review_requested", "approved"]
_TICKET_STATUSES = ["In Progress", "In Progress", "To Do", "To Do", "In Review", "Blocked", "In Progress", "To Do"]
_PRIORITIES = ["Critical", "High", "Medium", "Medium", "Low"]
_SEVERITIES = ["critical", "high", "high", "medium", "medium", "low"]
_BLOCKER_TYPES = [
    "stale_pr", "unanswered_question", "missing_approval",
    "overdue_ticket", "dependency_risk", "unanswered_email",
]
_CHANNELS = ["#engineering", "#product", "#general"]
_OWNERS = ["alice", "bob", "carol", "dave", "erin", "frank"]

_PR_TITLES = [
    "Add OAuth2 refresh token support",
    "Refactor data pipeline ingestion layer",
    "Fix race condition in event queue",
    "Upgrade Postgres driver to v3",
    "Implement retry logic for external API calls",
    "Add integration tests for auth module",
    "Remove deprecated analytics endpoints",
    "Migrate config to Pydantic v2",
    "Add rate limiting middleware",
    "Update CI pipeline to use new runner",
    "Fix memory leak in background worker",
    "Add Prometheus metrics to scheduler",
]

_TICKET_TITLES = [
    "Design new data model for user events",
    "Investigate latency spike in prod (P95 > 2s)",
    "Write runbook for on-call rotation",
    "Migrate legacy reports to new schema",
    "Add dark mode to dashboard",
    "Security review for API gateway config",
    "Fix broken e2e tests in CI",
    "Update data retention policy docs",
    "Sync user permissions with Identity Provider",
    "Optimize slow analytics query (30s timeout)",
    "Deploy canary release for v2.4",
    "Resolve flaky test in auth module",
    "Remove stale feature flags",
    "Archive Q4 project data",
    "Set up alerting for disk usage",
]

_QUESTIONS = [
    "Has anyone reviewed the new database schema? We're blocked on this",
    "Who is the owner of the legacy export service?",
    "Is the staging environment back up yet?",
    "Can someone approve the infra PR before EOD?",
    "What's the ETA for the security review sign-off?",
    "Does the deployment need a migration step or not?",
    "Who has access to the prod analytics dashboard?",
]

_NOTION_TITLES = [
    "Q2 2026 Roadmap",
    "Architecture Decision Record — Event Streaming",
    "Incident Post-Mortem: 2026-05-10 Outage",
    "Sprint 22 Planning Notes",
    "API Contract v3 Spec",
    "Team Norms & Working Agreements",
    "On-Call Runbook (updated)",
]

_EMAIL_SUBJECTS = [
    "Re: Security review approval needed",
    "Action required: Vendor contract renewal",
    "Re: Q2 infrastructure cost forecast",
    "Approval needed: Production deployment window",
    "Re: New compliance requirements — 2026",
]


def generate_pull_requests(n: int = 10, now: datetime = None) -> list[PullRequest]:
    now = now or datetime.now(timezone.utc)
    prs = []
    for i in range(n):
        status = _PR_STATUSES[i % len(_PR_STATUSES)]
        days_open = random.randint(4, 21) if status == "stale" else random.randint(0, 7)
        updated_ago = random.randint(days_open, days_open + 3) if status == "stale" else random.randint(0, 2)
        reviewers = random.sample(_OWNERS, random.randint(0, 2))
        prs.append(PullRequest(
            id=str(100 + i),
            title=_PR_TITLES[i % len(_PR_TITLES)],
            author=random.choice(_OWNERS),
            status=status,
            created_at=now - timedelta(days=days_open),
            updated_at=now - timedelta(days=updated_ago),
            days_open=days_open,
            reviewers=reviewers,
            labels=random.sample(["feature", "bug", "hotfix", "refactor", "docs"], random.randint(0, 2)),
            url=f"https://github.com/org/repo/pull/{100 + i}",
            body=fake.paragraph(),
        ))
    return prs


def generate_jira_tickets(n: int = 14, now: datetime = None) -> list[JiraTicket]:
    now = now or datetime.now(timezone.utc)
    tickets = []
    for i in range(n):
        status = _TICKET_STATUSES[i % len(_TICKET_STATUSES)]
        days_in_status = random.randint(0, 8)
        due_offset = random.randint(-3, 14)
        has_due = random.random() > 0.35
        blocked_by = [f"PROJ-{190 + random.randint(0, 5)}"] if status == "Blocked" else []
        tickets.append(JiraTicket(
            id=f"PROJ-{200 + i}",
            title=_TICKET_TITLES[i % len(_TICKET_TITLES)],
            status=status,
            assignee=random.choice(_OWNERS),
            priority=_PRIORITIES[i % len(_PRIORITIES)],
            due_date=now + timedelta(days=due_offset) if has_due else None,
            days_in_status=days_in_status,
            blocked_by=blocked_by,
            url=f"https://company.atlassian.net/browse/PROJ-{200 + i}",
            description=fake.paragraph(),
        ))
    return tickets


def generate_slack_messages(n: int = 14, now: datetime = None) -> list[SlackMessage]:
    now = now or datetime.now(timezone.utc)
    messages = []
    q_idx = 0
    for i in range(n):
        is_question = (i % 4 == 0) and q_idx < len(_QUESTIONS)
        if is_question:
            content = _QUESTIONS[q_idx]
            q_idx += 1
        else:
            content = fake.sentence()
        hours_ago = random.randint(1, 22)
        unanswered = is_question and hours_ago > 4 and random.random() > 0.3
        messages.append(SlackMessage(
            channel=random.choice(_CHANNELS),
            author=random.choice(_OWNERS),
            content=content,
            timestamp=now - timedelta(hours=hours_ago),
            thread_replies=0 if unanswered else random.randint(0, 5),
            unanswered=unanswered,
            permalink=f"https://slack.com/archives/C0123/p{1000000 + i}",
        ))
    return messages


def generate_calendar_events(n: int = 5, now: datetime = None) -> list[CalendarEvent]:
    now = now or datetime.now(timezone.utc)
    events = []
    templates = [
        ("Daily Standup", True, False, 15),
        ("Sprint Planning", False, True, 60),
        ("Backend Sync", False, False, 30),
        ("Sprint Review", False, True, 60),
        ("1:1 — Alice & Bob", False, False, 30),
    ]
    for i, (title, is_standup, is_review, dur) in enumerate(templates[:n]):
        start = now.replace(hour=9 + i, minute=0, second=0) + timedelta(hours=i)
        events.append(CalendarEvent(
            id=f"evt_{i}",
            title=title,
            start_time=start,
            end_time=start + timedelta(minutes=dur),
            attendees=random.sample(_OWNERS, random.randint(2, 5)),
            is_standup=is_standup,
            is_review=is_review,
            description=fake.sentence(),
        ))
    return events


def generate_notion_pages(n: int = 6, now: datetime = None) -> list[NotionPage]:
    now = now or datetime.now(timezone.utc)
    return [
        NotionPage(
            id=f"page_{i}",
            title=_NOTION_TITLES[i % len(_NOTION_TITLES)],
            last_edited=now - timedelta(hours=random.randint(1, 47)),
            url=f"https://notion.so/page-{i}",
            content_summary=fake.paragraph()[:300],
        )
        for i in range(n)
    ]


def generate_email_threads(n: int = 5, now: datetime = None) -> list[EmailThread]:
    now = now or datetime.now(timezone.utc)
    return [
        EmailThread(
            id=f"thread_{i}",
            subject=_EMAIL_SUBJECTS[i % len(_EMAIL_SUBJECTS)],
            sender=fake.email(),
            recipients=[fake.email() for _ in range(random.randint(1, 3))],
            last_message=now - timedelta(hours=random.randint(2, 20)),
            unread_count=random.randint(1, 3),
            awaiting_response=(i % 2 == 0),
            snippet=fake.sentence()[:200],
        )
        for i in range(n)
    ]


def generate_blockers(
    prs: list[PullRequest], tickets: list[JiraTicket], messages: list[SlackMessage]
) -> list[Blocker]:
    blockers = []

    # Stale PRs
    for pr in prs:
        if pr.status == "stale":
            blockers.append(Blocker(
                type="stale_pr",
                description=f"PR #{pr.id} '{pr.title}' has been open {pr.days_open} days with no activity",
                owner=pr.author,
                severity="high" if pr.days_open > 10 else "medium",
                source="github",
                reference_url=pr.url,
                recommended_action=f"Ping {pr.author} to either merge, close, or request reviews",
                days_blocked=pr.days_open,
            ))

    # Blocked Jira tickets
    for t in tickets:
        if t.status == "Blocked" and t.blocked_by:
            blockers.append(Blocker(
                type="dependency_risk",
                description=f"'{t.title}' is blocked by {', '.join(t.blocked_by)}",
                owner=t.assignee or "unassigned",
                severity="high",
                source="jira",
                reference_url=t.url,
                recommended_action=f"Resolve {t.blocked_by[0]} first or escalate to team lead",
                days_blocked=t.days_in_status,
            ))

        # Overdue tickets
        if t.due_date and t.due_date < datetime.now(timezone.utc):
            blockers.append(Blocker(
                type="overdue_ticket",
                description=f"'{t.title}' ({t.id}) is past due date",
                owner=t.assignee or "unassigned",
                severity="critical" if t.priority in ("Critical", "High") else "medium",
                source="jira",
                reference_url=t.url,
                recommended_action="Update due date or complete the ticket today",
                days_blocked=abs((t.due_date - datetime.now(timezone.utc)).days),
            ))

    # Unanswered questions
    for m in messages:
        if m.unanswered:
            blockers.append(Blocker(
                type="unanswered_question",
                description=f"@{m.author} asked in {m.channel}: '{m.content[:80]}...'",
                owner=m.author,
                severity="medium",
                source="slack",
                reference_url=m.permalink,
                recommended_action="Answer the question or tag the right person to respond",
                days_blocked=0,
            ))

    # Add one critical blocker manually
    blockers.insert(0, Blocker(
        type="missing_approval",
        description="Production deployment PR #108 has been waiting 5 days for security approval",
        owner="erin",
        severity="critical",
        source="github",
        reference_url="https://github.com/org/repo/pull/108",
        recommended_action="Escalate to security team lead — deployment window closes Friday",
        days_blocked=5,
    ))

    return blockers[:9]  # cap to keep dashboard readable


def generate_risks(blockers: list[Blocker]) -> list[RiskAlert]:
    return [
        RiskAlert(
            title="Sprint deadline at risk",
            description=(
                "3 high-priority tickets are blocked or overdue, and the sprint ends in 2 days. "
                "At current velocity, 40% of committed work will not be completed."
            ),
            affected_items=["PROJ-202", "PROJ-205", "PROJ-208", "PR #104"],
            severity="critical",
            recommended_options=[
                "Descope 2 lowest-priority tickets from sprint",
                "Pair programme on the blocked items today",
                "Get security approval async to unblock PR #108",
            ],
            deadline_at_risk=datetime.now(timezone.utc) + timedelta(days=2),
        ),
        RiskAlert(
            title="Key contributor unavailable",
            description=(
                "Alice (owner of 4 open PRs) is OOO starting Thursday for 5 days. "
                "Reviews and approvals will stall unless reassigned."
            ),
            affected_items=["PR #101", "PR #104", "PROJ-203", "PROJ-207"],
            severity="high",
            recommended_options=[
                "Reassign alice's PRs to bob or carol for review",
                "Merge the approved PR before Thursday",
                "Tag dave as backup approver on PROJ-203",
            ],
            deadline_at_risk=datetime.now(timezone.utc) + timedelta(days=3),
        ),
        RiskAlert(
            title="Database migration untested",
            description=(
                "PROJ-204 (schema migration) is marked In Review but no one has run it against "
                "the staging dataset yet. Risk of data loss if merged untested."
            ),
            affected_items=["PROJ-204"],
            severity="high",
            recommended_options=[
                "Block merge until staging test is confirmed passing",
                "Assign carol to run the migration test today",
            ],
        ),
    ]


def generate_mock_report(seed: int = 42) -> ProjectHealthReport:
    """Generate a complete mock ProjectHealthReport for dashboard testing."""
    fake.seed_instance(seed)
    random.seed(seed)

    now = datetime.now(timezone.utc)

    prs = generate_pull_requests(10, now)
    tickets = generate_jira_tickets(14, now)
    messages = generate_slack_messages(14, now)
    events = generate_calendar_events(5, now)
    pages = generate_notion_pages(6, now)
    threads = generate_email_threads(5, now)
    blockers = generate_blockers(prs, tickets, messages)
    risks = generate_risks(blockers)

    snapshot = ProjectSnapshot(
        captured_at=now - timedelta(minutes=47),
        project_name="Data Engineering Platform",
        pull_requests=prs,
        jira_tickets=tickets,
        slack_messages=messages,
        calendar_events=events,
        notion_pages=pages,
        email_threads=threads,
    )

    owners: dict[str, list[str]] = {}
    for b in blockers:
        owners.setdefault(b.owner, []).append(b.description)

    completed = [
        "Merged PR #99: Add CDC pipeline for user events",
        "Closed PROJ-198: Update data warehouse schema docs",
        "Resolved PROJ-196: Fix null handling in aggregation job",
        "Deployed hotfix for memory leak in Kafka consumer",
    ]
    in_progress = [
        "PR #101: Refactor data pipeline ingestion layer (alice)",
        "PR #103: Fix race condition in event queue (bob)",
        "PROJ-202: Investigate latency spike in prod (carol)",
        "PROJ-205: Migrate legacy reports to new schema (dave)",
        "PROJ-207: Sync user permissions with IdP (frank)",
    ]
    priorities = [
        "Unblock PR #108 — get security approval before Friday deployment window",
        "Resolve PROJ-202 latency investigation — P95 > 2s in production",
        "Complete staging test for PROJ-204 database migration before merge",
        "Reassign alice's PRs ahead of her OOO starting Thursday",
        "Answer 3 unanswered Slack questions that are blocking teammates",
    ]

    from reports.health_report import HealthReportBuilder
    report = ProjectHealthReport(
        snapshot=snapshot,
        blockers=blockers,
        risks=risks,
        completed_items=completed,
        in_progress_items=in_progress,
        next_priorities=priorities,
        owners_to_notify=owners,
        generated_at=now - timedelta(minutes=45),
    )
    report.report_markdown = HealthReportBuilder().build_markdown(report)
    return report


def generate_trend_data(days: int = 14) -> list[dict]:
    """Generate mock historical blocker counts for the trend chart."""
    random.seed(99)
    now = datetime.now(timezone.utc)
    trend = []
    for d in range(days, -1, -1):
        date = (now - timedelta(days=d)).strftime("%Y-%m-%d")
        base = random.randint(3, 8)
        trend.append({
            "date": date,
            "critical": random.randint(0, 2),
            "high": random.randint(1, 3),
            "medium": random.randint(1, 4),
            "low": random.randint(0, 2),
            "total": base,
        })
    # Simulate improvement then a spike then gradual fix
    for i, row in enumerate(trend):
        spike = 3 if 6 <= i <= 8 else 0
        row["critical"] = max(0, row["critical"] + (1 if i < 5 else -1) + spike)
        row["total"] = row["critical"] + row["high"] + row["medium"] + row["low"]
    return trend
