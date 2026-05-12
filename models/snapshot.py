from __future__ import annotations

from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field


class PullRequest(BaseModel):
    id: str
    title: str
    author: str
    status: str  # open, draft, review_requested, approved, merged, stale
    created_at: datetime
    updated_at: datetime
    days_open: int = 0
    reviewers: list[str] = Field(default_factory=list)
    labels: list[str] = Field(default_factory=list)
    url: str = ""
    body: str = ""


class JiraTicket(BaseModel):
    id: str
    title: str
    status: str
    assignee: Optional[str] = None
    priority: str = "Medium"
    due_date: Optional[datetime] = None
    days_in_status: int = 0
    blocked_by: list[str] = Field(default_factory=list)
    url: str = ""
    description: str = ""


class SlackMessage(BaseModel):
    channel: str
    author: str
    content: str
    timestamp: datetime
    thread_replies: int = 0
    unanswered: bool = False
    permalink: str = ""


class CalendarEvent(BaseModel):
    id: str
    title: str
    start_time: datetime
    end_time: datetime
    attendees: list[str] = Field(default_factory=list)
    is_standup: bool = False
    is_review: bool = False
    description: str = ""


class NotionPage(BaseModel):
    id: str
    title: str
    last_edited: datetime
    url: str = ""
    content_summary: str = ""


class EmailThread(BaseModel):
    id: str
    subject: str
    sender: str
    recipients: list[str] = Field(default_factory=list)
    last_message: datetime
    unread_count: int = 0
    awaiting_response: bool = False
    snippet: str = ""


class Blocker(BaseModel):
    type: str  # stale_pr, unanswered_question, missing_approval, overdue_ticket, dependency_risk, unanswered_email
    description: str
    owner: str
    severity: str  # low, medium, high, critical
    source: str    # github, jira, slack, email, notion
    reference_url: Optional[str] = None
    recommended_action: str = ""
    days_blocked: int = 0


class RiskAlert(BaseModel):
    title: str
    description: str
    affected_items: list[str] = Field(default_factory=list)
    severity: str  # low, medium, high, critical
    recommended_options: list[str] = Field(default_factory=list)
    deadline_at_risk: Optional[datetime] = None


class ProjectSnapshot(BaseModel):
    captured_at: datetime = Field(default_factory=datetime.utcnow)
    project_name: str = ""
    pull_requests: list[PullRequest] = Field(default_factory=list)
    jira_tickets: list[JiraTicket] = Field(default_factory=list)
    slack_messages: list[SlackMessage] = Field(default_factory=list)
    calendar_events: list[CalendarEvent] = Field(default_factory=list)
    notion_pages: list[NotionPage] = Field(default_factory=list)
    email_threads: list[EmailThread] = Field(default_factory=list)


class ProjectHealthReport(BaseModel):
    snapshot: ProjectSnapshot
    blockers: list[Blocker] = Field(default_factory=list)
    risks: list[RiskAlert] = Field(default_factory=list)
    completed_items: list[str] = Field(default_factory=list)
    in_progress_items: list[str] = Field(default_factory=list)
    next_priorities: list[str] = Field(default_factory=list)
    owners_to_notify: dict[str, list[str]] = Field(default_factory=dict)
    report_markdown: str = ""
    generated_at: datetime = Field(default_factory=datetime.utcnow)
