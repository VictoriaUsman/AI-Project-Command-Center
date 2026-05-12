from __future__ import annotations

import asyncio
import logging
import os
from datetime import datetime, timezone
from functools import partial

from .base import BaseConnector

logger = logging.getLogger(__name__)


class GitHubConnector(BaseConnector):
    def __init__(self, config: dict):
        super().__init__(config)
        self.repo_name = config.get("repo", "")
        self.stale_pr_days = config.get("stale_pr_days", 3)

    async def fetch(self) -> dict:
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(None, self._fetch_sync)

    def _fetch_sync(self) -> dict:
        from github import Github, GithubException

        token = os.getenv("GITHUB_TOKEN", "")
        if not token:
            logger.warning("GITHUB_TOKEN not set — GitHub connector returning empty.")
            return {"pull_requests": [], "issues": []}

        gh = Github(token)
        try:
            repo = gh.get_repo(self.repo_name)
        except GithubException as exc:
            logger.error("Could not access repo %s: %s", self.repo_name, exc)
            return {"pull_requests": [], "issues": []}

        pull_requests = self._fetch_prs(repo)
        issues = self._fetch_issues(repo)
        return {"pull_requests": pull_requests, "issues": issues}

    def _fetch_prs(self, repo) -> list[dict]:
        now = datetime.now(timezone.utc)
        results = []
        for pr in repo.get_pulls(state="open"):
            days_open = (now - pr.created_at.replace(tzinfo=timezone.utc)).days

            reviews = list(pr.get_reviews())
            approved = all(r.state == "APPROVED" for r in reviews) and len(reviews) > 0
            review_requested = pr.requested_reviewers.totalCount > 0 if hasattr(pr.requested_reviewers, "totalCount") else False

            if pr.draft:
                status = "draft"
            elif approved:
                status = "approved"
            elif review_requested:
                status = "review_requested"
            elif days_open > self.stale_pr_days:
                status = "stale"
            else:
                status = "open"

            reviewers = []
            try:
                for rr in pr.get_review_requests()[0]:
                    reviewers.append(rr.login)
            except Exception:
                pass

            results.append({
                "id": str(pr.number),
                "title": pr.title,
                "author": pr.user.login,
                "status": status,
                "created_at": pr.created_at.isoformat(),
                "updated_at": pr.updated_at.isoformat(),
                "days_open": days_open,
                "reviewers": reviewers,
                "labels": [lbl.name for lbl in pr.labels],
                "url": pr.html_url,
                "body": (pr.body or "")[:500],
            })
        return results

    def _fetch_issues(self, repo) -> list[dict]:
        results = []
        blocking_keywords = ("blocked", "blocker", "waiting on", "dependency")
        for issue in repo.get_issues(state="open"):
            if issue.pull_request:
                continue
            title_lower = issue.title.lower()
            labels = [lbl.name for lbl in issue.labels]
            is_blocked = "blocked" in labels or any(kw in title_lower for kw in blocking_keywords)
            if is_blocked:
                results.append({
                    "id": str(issue.number),
                    "title": issue.title,
                    "status": "open",
                    "url": issue.html_url,
                    "labels": labels,
                })
        return results
