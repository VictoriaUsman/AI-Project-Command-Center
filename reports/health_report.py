from __future__ import annotations

from datetime import datetime

from models.snapshot import Blocker, ProjectHealthReport, RiskAlert

_SEV_EMOJI = {"critical": "🔴", "high": "🟠", "medium": "🟡", "low": "🟢"}


class HealthReportBuilder:
    def build_markdown(self, report: ProjectHealthReport) -> str:
        snap = report.snapshot
        ts = report.generated_at.strftime("%Y-%m-%d %H:%M UTC")
        crit = sum(1 for b in report.blockers if b.severity == "critical")
        high = sum(1 for b in report.blockers if b.severity == "high")

        lines = [
            f"# 🏗️ Project Health Report — {snap.project_name}",
            f"*Generated: {ts}*",
            "",
            "## Summary",
            f"- ✅ Completed today: {len(report.completed_items)} items",
            f"- 🔄 In progress: {len(report.in_progress_items)} items",
            f"- 🚨 Blockers: {len(report.blockers)} ({crit} critical, {high} high)",
            f"- ⚠️ Risks: {len(report.risks)}",
        ]

        if report.blockers:
            lines += ["", "## 🚨 Blockers"]
            by_sev = {"critical": [], "high": [], "medium": [], "low": []}
            for b in report.blockers:
                by_sev.get(b.severity, by_sev["low"]).append(b)
            for sev in ("critical", "high", "medium", "low"):
                group = by_sev[sev]
                if group:
                    lines.append(f"\n### {_SEV_EMOJI[sev]} {sev.capitalize()}")
                    for b in group:
                        url_part = f" ([link]({b.reference_url}))" if b.reference_url else ""
                        lines.append(
                            f"- **[{b.source}]** {b.description}{url_part}\n"
                            f"  - Owner: `{b.owner}` | Action: {b.recommended_action}"
                        )

        if report.risks:
            lines += ["", "## ⚠️ Risks"]
            for r in report.risks:
                emoji = _SEV_EMOJI.get(r.severity, "⚪")
                lines.append(f"\n### {emoji} {r.title}")
                lines.append(r.description)
                if r.affected_items:
                    lines.append(f"- Affected: {', '.join(r.affected_items)}")
                if r.recommended_options:
                    lines.append("- Options:")
                    for opt in r.recommended_options:
                        lines.append(f"  - {opt}")

        if report.completed_items:
            lines += ["", "## ✅ Completed Today"]
            for item in report.completed_items:
                lines.append(f"- {item}")

        if report.in_progress_items:
            lines += ["", "## 🔄 In Progress"]
            for item in report.in_progress_items:
                lines.append(f"- {item}")

        if report.next_priorities:
            lines += ["", "## 🎯 Next Priorities"]
            for i, p in enumerate(report.next_priorities, 1):
                lines.append(f"{i}. {p}")

        if report.owners_to_notify:
            lines += ["", "## 👥 Who Needs to Act"]
            for owner, items in report.owners_to_notify.items():
                lines.append(f"- **{owner}**: {'; '.join(items[:3])}")

        return "\n".join(lines)

    def build_slack_blocks(self, report: ProjectHealthReport) -> list[dict]:
        snap = report.snapshot
        ts = report.generated_at.strftime("%Y-%m-%d %H:%M UTC")
        crit = sum(1 for b in report.blockers if b.severity == "critical")
        high = sum(1 for b in report.blockers if b.severity == "high")

        blocks: list[dict] = [
            {
                "type": "header",
                "text": {
                    "type": "plain_text",
                    "text": f"🏗️ Project Health Report — {snap.project_name}",
                },
            },
            {"type": "context", "elements": [{"type": "mrkdwn", "text": f"Generated: {ts}"}]},
            {"type": "divider"},
            {
                "type": "section",
                "fields": [
                    {"type": "mrkdwn", "text": f"*✅ Completed Today*\n{len(report.completed_items)} items"},
                    {"type": "mrkdwn", "text": f"*🔄 In Progress*\n{len(report.in_progress_items)} items"},
                    {"type": "mrkdwn", "text": f"*🚨 Blockers*\n{len(report.blockers)} ({crit} critical, {high} high)"},
                    {"type": "mrkdwn", "text": f"*⚠️ Risks*\n{len(report.risks)}"},
                ],
            },
        ]

        if report.blockers:
            blocks.append({"type": "divider"})
            blocks.append({
                "type": "section",
                "text": {"type": "mrkdwn", "text": "*🚨 Blockers*"},
            })
            for b in report.blockers[:8]:
                emoji = _SEV_EMOJI.get(b.severity, "⚪")
                url_part = f" <{b.reference_url}|link>" if b.reference_url else ""
                blocks.append({
                    "type": "section",
                    "text": {
                        "type": "mrkdwn",
                        "text": f"{emoji} *{b.severity.upper()}* [{b.source}] {b.description}{url_part}\n"
                                f">Owner: `{b.owner}` | {b.recommended_action}",
                    },
                })

        if report.next_priorities:
            blocks.append({"type": "divider"})
            priorities_text = "\n".join(
                f"{i}. {p}" for i, p in enumerate(report.next_priorities, 1)
            )
            blocks.append({
                "type": "section",
                "text": {"type": "mrkdwn", "text": f"*🎯 Next Priorities*\n{priorities_text}"},
            })

        return blocks
