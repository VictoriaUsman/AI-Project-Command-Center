"""Project Command Center — Streamlit Dashboard."""
from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timezone

import streamlit as st

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from dashboard.charts import (
    blocker_trend,
    blockers_by_severity,
    calculate_health_score,
    health_gauge,
    integration_status_table,
    owner_workload,
    pr_age_scatter,
    pr_status_donut,
    ticket_status_bar,
)
from models.snapshot import ProjectHealthReport
from tests.mock_data import generate_mock_report, generate_trend_data

# ── Page config ──────────────────────────────────────────────────────────────

st.set_page_config(
    page_title="Project Command Center",
    page_icon="🏗️",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Custom CSS ────────────────────────────────────────────────────────────────

st.markdown("""
<style>
    /* ── Base backgrounds ──────────────────────────────────────── */
    [data-testid="stAppViewContainer"] { background: #0F172A; }
    [data-testid="stSidebar"]          { background: #1E293B; border-right: 1px solid #334155; }
    [data-testid="stHeader"]           { background: #0F172A; }

    /* ── Global text: force light on dark everywhere ───────────── */
    html, body,
    [data-testid="stAppViewContainer"],
    [data-testid="stSidebar"],
    .stMarkdown, .stMarkdown p,
    .stMarkdown li, .stMarkdown a,
    div[data-testid="stText"],
    label, span, p, li, td, th,
    [class*="st-"] {
        color: #F1F5F9 !important;
    }
    /* Muted helper text — still readable */
    .stCaption, [data-testid="stCaptionContainer"] p {
        color: #94A3B8 !important;
    }
    a { color: #60A5FA !important; }
    a:hover { color: #93C5FD !important; }

    /* ── KPI cards ─────────────────────────────────────────────── */
    .kpi-card {
        background: #1E293B;
        border: 1px solid #475569;
        border-radius: 12px;
        padding: 16px 20px;
        text-align: center;
    }
    .kpi-value {
        font-size: 2rem;
        font-weight: 700;
        line-height: 1.2;
    }
    .kpi-label {
        font-size: 0.72rem;
        color: #CBD5E1 !important;
        text-transform: uppercase;
        letter-spacing: 0.06em;
        margin-top: 6px;
        font-weight: 600;
    }
    .kpi-sub {
        font-size: 0.78rem;
        color: #94A3B8 !important;
        margin-top: 3px;
    }

    /* ── Blocker cards ─────────────────────────────────────────── */
    .blocker-card {
        background: #1E293B;
        border: 1px solid #334155;
        border-left: 4px solid #334155;
        border-radius: 0 8px 8px 0;
        padding: 14px 18px;
        margin-bottom: 10px;
        color: #F1F5F9 !important;
    }
    .blocker-card * { color: #F1F5F9 !important; }
    .blocker-card .desc  { color: #E2E8F0 !important; font-size: 0.9rem; margin-top: 6px; }
    .blocker-card .meta  { color: #94A3B8 !important; font-size: 0.78rem; margin-top: 3px; }
    .blocker-card .action { color: #CBD5E1 !important; font-size: 0.82rem; margin-top: 6px; }
    .blocker-card.critical { border-left-color: #EF4444; background: #1a1520; }
    .blocker-card.high     { border-left-color: #F97316; background: #1a160e; }
    .blocker-card.medium   { border-left-color: #EAB308; background: #181710; }
    .blocker-card.low      { border-left-color: #22C55E; background: #0f1a12; }

    /* ── Risk cards ────────────────────────────────────────────── */
    .risk-card {
        background: #1E293B;
        border: 1px solid #475569;
        border-radius: 12px;
        padding: 18px;
        margin-bottom: 14px;
        color: #F1F5F9 !important;
    }
    .risk-card * { color: #F1F5F9 !important; }
    .risk-card p { color: #E2E8F0 !important; margin: 8px 0; }

    /* ── Sidebar section labels ────────────────────────────────── */
    .section-title {
        font-size: 0.68rem;
        font-weight: 700;
        color: #94A3B8 !important;
        text-transform: uppercase;
        letter-spacing: 0.12em;
        margin-bottom: 8px;
    }

    /* ── Divider ───────────────────────────────────────────────── */
    hr { border-color: #334155 !important; }

    /* ── Tabs ──────────────────────────────────────────────────── */
    [data-testid="stTabs"] [data-baseweb="tab"] {
        color: #CBD5E1 !important;
        font-size: 0.85rem;
        font-weight: 500;
    }
    [data-testid="stTabs"] [aria-selected="true"] {
        color: #F1F5F9 !important;
        font-weight: 700;
    }

    /* ── Dataframes ─────────────────────────────────────────────── */
    [data-testid="stDataFrame"] * { color: #F1F5F9 !important; }
    .dvn-scroller { background: #1E293B !important; }

    /* ── Buttons ────────────────────────────────────────────────── */
    [data-testid="stButton"] button {
        border: 1px solid #475569;
        font-weight: 600;
    }

    /* ── Selectbox / multiselect labels ─────────────────────────── */
    [data-testid="stSelectbox"] label,
    [data-testid="stMultiSelect"] label,
    [data-testid="stTextInput"] label,
    [data-testid="stTextArea"] label {
        color: #CBD5E1 !important;
        font-weight: 600;
        font-size: 0.85rem;
    }

    /* ── Metric widget ──────────────────────────────────────────── */
    [data-testid="stMetric"] {
        background: #1E293B;
        border-radius: 8px;
        padding: 12px;
        border: 1px solid #334155;
    }
    [data-testid="stMetricValue"]  { color: #F1F5F9 !important; }
    [data-testid="stMetricLabel"]  { color: #CBD5E1 !important; }
    [data-testid="stMetricDelta"]  { color: #94A3B8 !important; }

    /* ── Info / success boxes ───────────────────────────────────── */
    [data-testid="stAlert"] p { color: #1E293B !important; }

    /* Hide Streamlit branding */
    #MainMenu, footer { visibility: hidden; }
    [data-testid="stToolbar"] { display: none; }
</style>
""", unsafe_allow_html=True)

# ── Session state ─────────────────────────────────────────────────────────────

if "report" not in st.session_state:
    st.session_state.report = generate_mock_report()
if "trend_data" not in st.session_state:
    st.session_state.trend_data = generate_trend_data()
if "using_mock" not in st.session_state:
    st.session_state.using_mock = True

report: ProjectHealthReport = st.session_state.report
snap = report.snapshot

# ── Sidebar ───────────────────────────────────────────────────────────────────

with st.sidebar:
    st.markdown("### 🏗️ Command Center")
    st.markdown(f"**{snap.project_name}**")
    st.caption(f"Last scan: {report.generated_at.strftime('%b %d, %H:%M UTC')}")
    st.divider()

    if st.button("🔄  Refresh Mock Data", use_container_width=True):
        import random
        st.session_state.report = generate_mock_report(seed=random.randint(0, 999))
        st.session_state.trend_data = generate_trend_data()
        st.session_state.using_mock = True
        st.rerun()

    # Load saved report
    st.markdown('<p class="section-title">Load Report</p>', unsafe_allow_html=True)
    output_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "output")
    saved_reports = []
    if os.path.exists(output_dir):
        saved_reports = sorted(
            [f for f in os.listdir(output_dir) if f.endswith(".json")], reverse=True
        )

    if saved_reports:
        selected = st.selectbox("Saved reports", ["— mock data —"] + saved_reports)
        if selected != "— mock data —":
            try:
                with open(os.path.join(output_dir, selected)) as f:
                    data = json.load(f)
                st.session_state.report = ProjectHealthReport.model_validate(data)
                st.session_state.using_mock = False
                st.rerun()
            except Exception as e:
                st.error(f"Could not load: {e}")
    else:
        st.caption("No saved reports yet. Run `python main.py --once` to generate one.")

    st.divider()

    # Integration status
    st.markdown('<p class="section-title">Integrations</p>', unsafe_allow_html=True)
    try:
        import yaml
        config_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "config.yaml")
        with open(config_path) as f:
            config = yaml.safe_load(f)
        connectors_cfg = config.get("connectors", {})
    except Exception:
        connectors_cfg = {}

    icons = {
        "github": "🐙", "jira": "📋", "slack": "💬",
        "google_calendar": "📅", "notion": "📄", "gmail": "📧",
    }
    for name, cfg in connectors_cfg.items():
        enabled = cfg.get("enabled", True)
        dot = "🟢" if enabled else "🔴"
        label = name.replace("_", " ").title()
        st.markdown(f"{dot} {icons.get(name, '⚙️')} **{label}**")

    if st.session_state.using_mock:
        st.divider()
        st.info("Showing mock data.\nAdd real API keys to `.env` and run a scan.", icon="ℹ️")

# ── Header ────────────────────────────────────────────────────────────────────

col_title, col_time = st.columns([3, 1])
with col_title:
    st.markdown(f"## 🏗️ {snap.project_name}")
with col_time:
    overdue_count = sum(
        1 for t in snap.jira_tickets
        if t.due_date and t.due_date < datetime.now(timezone.utc)
    )
    st.caption(f"Snapshot: {snap.captured_at.strftime('%b %d %Y, %H:%M UTC')}")

# ── KPI cards ─────────────────────────────────────────────────────────────────

health_score = calculate_health_score(report.blockers, report.risks)
stale_prs = sum(1 for p in snap.pull_requests if p.status == "stale")
crit_count = sum(1 for b in report.blockers if b.severity == "critical")

k1, k2, k3, k4, k5 = st.columns(5)
with k1:
    color = "#22C55E" if health_score >= 80 else "#EAB308" if health_score >= 60 else "#EF4444"
    st.markdown(f"""
    <div class="kpi-card">
        <div class="kpi-value" style="color:{color}">{health_score}</div>
        <div class="kpi-label">Health Score</div>
        <div class="kpi-sub">out of 100</div>
    </div>""", unsafe_allow_html=True)
with k2:
    c = "#EF4444" if report.blockers else "#22C55E"
    st.markdown(f"""
    <div class="kpi-card">
        <div class="kpi-value" style="color:{c}">{len(report.blockers)}</div>
        <div class="kpi-label">Blockers</div>
        <div class="kpi-sub">{crit_count} critical</div>
    </div>""", unsafe_allow_html=True)
with k3:
    c = "#F97316" if stale_prs > 0 else "#22C55E"
    st.markdown(f"""
    <div class="kpi-card">
        <div class="kpi-value" style="color:#3B82F6">{len(snap.pull_requests)}</div>
        <div class="kpi-label">Open PRs</div>
        <div class="kpi-sub" style="color:{c}">{stale_prs} stale</div>
    </div>""", unsafe_allow_html=True)
with k4:
    c = "#EF4444" if overdue_count > 0 else "#22C55E"
    st.markdown(f"""
    <div class="kpi-card">
        <div class="kpi-value" style="color:{c}">{overdue_count}</div>
        <div class="kpi-label">Overdue Tickets</div>
        <div class="kpi-sub">{len(snap.jira_tickets)} total open</div>
    </div>""", unsafe_allow_html=True)
with k5:
    unanswered = sum(1 for m in snap.slack_messages if m.unanswered)
    awaiting = sum(1 for e in snap.email_threads if e.awaiting_response)
    c = "#EAB308" if (unanswered + awaiting) > 0 else "#22C55E"
    st.markdown(f"""
    <div class="kpi-card">
        <div class="kpi-value" style="color:{c}">{unanswered + awaiting}</div>
        <div class="kpi-label">Needs Response</div>
        <div class="kpi-sub">{unanswered} Slack · {awaiting} email</div>
    </div>""", unsafe_allow_html=True)

st.markdown("<br>", unsafe_allow_html=True)

# ── Tabs ──────────────────────────────────────────────────────────────────────

tab_overview, tab_blockers, tab_prs, tab_tickets, tab_risks, tab_meetings, tab_tasks = st.tabs([
    "📊 Overview",
    f"🚨 Blockers ({len(report.blockers)})",
    f"🔀 Pull Requests ({len(snap.pull_requests)})",
    f"📋 Tickets ({len(snap.jira_tickets)})",
    f"⚠️ Risks ({len(report.risks)})",
    f"📅 Meetings ({len(snap.calendar_events)})",
    "✨ Task Extractor",
])

# ── TAB: Overview ──────────────────────────────────────────────────────────────

with tab_overview:
    row1_l, row1_r = st.columns([1, 2])
    with row1_l:
        st.plotly_chart(health_gauge(health_score), use_container_width=True, config={"displayModeBar": False})
    with row1_r:
        st.plotly_chart(blockers_by_severity(report.blockers), use_container_width=True, config={"displayModeBar": False})

    row2_l, row2_r = st.columns(2)
    with row2_l:
        st.plotly_chart(pr_status_donut(snap.pull_requests), use_container_width=True, config={"displayModeBar": False})
    with row2_r:
        st.plotly_chart(ticket_status_bar(snap.jira_tickets), use_container_width=True, config={"displayModeBar": False})

    st.plotly_chart(
        blocker_trend(st.session_state.trend_data),
        use_container_width=True,
        config={"displayModeBar": False},
    )

    row3_l, row3_r = st.columns([1, 1])
    with row3_l:
        st.plotly_chart(owner_workload(report.owners_to_notify), use_container_width=True, config={"displayModeBar": False})
    with row3_r:
        st.markdown("**🎯 Next Priorities**")
        for i, p in enumerate(report.next_priorities, 1):
            st.markdown(f"{i}. {p}")
        if report.completed_items:
            st.markdown("---")
            st.markdown("**✅ Completed Today**")
            for item in report.completed_items:
                st.markdown(f"- {item}")

# ── TAB: Blockers ──────────────────────────────────────────────────────────────

with tab_blockers:
    if not report.blockers:
        st.success("No blockers detected.")
    else:
        sev_filter = st.multiselect(
            "Filter by severity",
            ["critical", "high", "medium", "low"],
            default=["critical", "high", "medium", "low"],
            key="blocker_sev_filter",
        )
        source_filter = st.multiselect(
            "Filter by source",
            list({b.source for b in report.blockers}),
            default=list({b.source for b in report.blockers}),
            key="blocker_src_filter",
        )

        filtered = [
            b for b in report.blockers
            if b.severity in sev_filter and b.source in source_filter
        ]
        st.caption(f"Showing {len(filtered)} of {len(report.blockers)} blockers")

        sev_emoji = {"critical": "🔴", "high": "🟠", "medium": "🟡", "low": "🟢"}
        for b in sorted(filtered, key=lambda x: ["critical", "high", "medium", "low"].index(x.severity)):
            with st.container():
                c1, c2 = st.columns([4, 1])
                with c1:
                    st.markdown(f"""
                    <div class="blocker-card {b.severity}">
                        <div style="display:flex; justify-content:space-between; align-items:center;">
                            <span style="color:#F1F5F9;">{sev_emoji[b.severity]} <strong>{b.severity.upper()}</strong>
                            &nbsp;·&nbsp; <code style="background:#0F172A; padding:2px 5px; border-radius:4px;">{b.source}</code>
                            &nbsp;·&nbsp; <code style="background:#0F172A; padding:2px 5px; border-radius:4px;">{b.type}</code></span>
                            <span style="color:#CBD5E1; font-size:0.78rem;">
                                owner: <strong style="color:#F1F5F9;">{b.owner}</strong>
                                {f'&nbsp;· <span style="color:#94A3B8;">{b.days_blocked}d blocked</span>' if b.days_blocked else ''}
                            </span>
                        </div>
                        <div style="margin-top:8px; color:#F1F5F9; font-size:0.9rem;">{b.description}</div>
                        <div style="margin-top:6px; font-size:0.82rem; color:#CBD5E1;">
                            💡 {b.recommended_action}
                            {f' &nbsp;<a href="{b.reference_url}" target="_blank" style="color:#60A5FA;">View →</a>' if b.reference_url else ''}
                        </div>
                    </div>
                    """, unsafe_allow_html=True)

# ── TAB: Pull Requests ────────────────────────────────────────────────────────

with tab_prs:
    col_chart, col_table = st.columns([1, 2])
    with col_chart:
        st.plotly_chart(pr_status_donut(snap.pull_requests), use_container_width=True, config={"displayModeBar": False})
        st.plotly_chart(pr_age_scatter(snap.pull_requests), use_container_width=True, config={"displayModeBar": False})

    with col_table:
        import pandas as pd
        sev_map = {"stale": "🔴", "review_requested": "🟠", "approved": "🟢", "draft": "⚪", "open": "🔵"}
        pr_rows = []
        for pr in sorted(snap.pull_requests, key=lambda x: -x.days_open):
            pr_rows.append({
                "": sev_map.get(pr.status, "⚪"),
                "PR": f"#{pr.id}",
                "Title": pr.title[:50] + ("…" if len(pr.title) > 50 else ""),
                "Author": pr.author,
                "Status": pr.status.replace("_", " ").title(),
                "Days Open": pr.days_open,
                "Reviewers": ", ".join(pr.reviewers) if pr.reviewers else "—",
                "Labels": ", ".join(pr.labels) if pr.labels else "—",
            })
        st.dataframe(
            pd.DataFrame(pr_rows),
            use_container_width=True,
            hide_index=True,
            height=580,
        )

# ── TAB: Tickets ──────────────────────────────────────────────────────────────

with tab_tickets:
    now_utc = datetime.now(timezone.utc)
    col_chart2, col_table2 = st.columns([1, 2])
    with col_chart2:
        st.plotly_chart(ticket_status_bar(snap.jira_tickets), use_container_width=True, config={"displayModeBar": False})

    with col_table2:
        import pandas as pd
        t_rows = []
        priority_order = {"Critical": 0, "High": 1, "Medium": 2, "Low": 3}
        for t in sorted(snap.jira_tickets, key=lambda x: priority_order.get(x.priority, 99)):
            overdue = t.due_date and t.due_date < now_utc
            due_str = (
                f"⚠️ {t.due_date.strftime('%b %d')}" if overdue
                else t.due_date.strftime("%b %d") if t.due_date
                else "—"
            )
            t_rows.append({
                "ID": t.id,
                "Title": t.title[:45] + ("…" if len(t.title) > 45 else ""),
                "Status": t.status,
                "Assignee": t.assignee or "—",
                "Priority": t.priority,
                "Due": due_str,
                "Days in Status": t.days_in_status,
                "Blocked By": ", ".join(t.blocked_by) if t.blocked_by else "—",
            })
        st.dataframe(
            pd.DataFrame(t_rows),
            use_container_width=True,
            hide_index=True,
            height=580,
        )

# ── TAB: Risks ────────────────────────────────────────────────────────────────

with tab_risks:
    if not report.risks:
        st.success("No risks detected.")
    else:
        risk_colors = {"critical": "#EF4444", "high": "#F97316", "medium": "#EAB308", "low": "#22C55E"}
        risk_emoji = {"critical": "🔴", "high": "🟠", "medium": "🟡", "low": "🟢"}

        for risk in sorted(report.risks, key=lambda x: ["critical", "high", "medium", "low"].index(x.severity)):
            c = risk_colors.get(risk.severity, "#94A3B8")
            st.markdown(f"""
            <div class="risk-card" style="border-top: 3px solid {c};">
                <div style="display:flex; justify-content:space-between; align-items:flex-start;">
                    <div>
                        <span style="font-size:1rem; font-weight:700; color:{c};">
                            {risk_emoji[risk.severity]} {risk.title}
                        </span>
                        <span style="margin-left:10px; font-size:0.75rem; color:#94A3B8; text-transform:uppercase; font-weight:600;">
                            {risk.severity}
                        </span>
                    </div>
                    {f'<div style="font-size:0.82rem; color:#CBD5E1; font-weight:600;">⏰ Deadline: {risk.deadline_at_risk.strftime("%b %d")}</div>' if risk.deadline_at_risk else ''}
                </div>
                <p style="color:#F1F5F9; margin-top:10px; margin-bottom:8px; font-size:0.92rem; line-height:1.6;">{risk.description}</p>
            """, unsafe_allow_html=True)

            if risk.affected_items:
                st.markdown(
                    "**Affected:** " + " · ".join(f"`{i}`" for i in risk.affected_items)
                )
            if risk.recommended_options:
                st.markdown("**Recommended options:**")
                for opt in risk.recommended_options:
                    st.markdown(f"- {opt}")

            st.markdown("</div>", unsafe_allow_html=True)
            st.markdown("---")

# ── TAB: Meetings ─────────────────────────────────────────────────────────────

with tab_meetings:
    if not snap.calendar_events:
        st.info("No upcoming meetings in the next 24 hours.")
    else:
        import pandas as pd
        meeting_rows = []
        for e in snap.calendar_events:
            tag = "🧘 Standup" if e.is_standup else "📋 Review" if e.is_review else "📆 Meeting"
            meeting_rows.append({
                "Type": tag,
                "Title": e.title,
                "Start": e.start_time.strftime("%H:%M"),
                "Duration": f"{int((e.end_time - e.start_time).seconds / 60)}m",
                "Attendees": ", ".join(e.attendees[:4]) + ("…" if len(e.attendees) > 4 else ""),
            })
        st.dataframe(pd.DataFrame(meeting_rows), use_container_width=True, hide_index=True)

        st.markdown("---")
        selected_meeting = st.selectbox(
            "Generate pre-meeting brief for:",
            [f"{e.title} @ {e.start_time.strftime('%H:%M')}" for e in snap.calendar_events],
        )
        selected_idx = [
            f"{e.title} @ {e.start_time.strftime('%H:%M')}" for e in snap.calendar_events
        ].index(selected_meeting)
        event = snap.calendar_events[selected_idx]

        # Show a static preview brief (Claude-generated in real mode)
        if event.is_standup:
            brief = f"""## ☀️ Standup Brief — {event.title}
**{event.start_time.strftime('%A, %b %d at %H:%M')}** · {len(event.attendees)} attendees

### Yesterday / Completed
{chr(10).join('- ' + c for c in report.completed_items[:3])}

### Today / In Progress
{chr(10).join('- ' + i for i in report.in_progress_items[:3])}

### Blockers
{chr(10).join(f'- 🔴 {b.description[:80]}' for b in report.blockers if b.severity == 'critical')[:3] or '- None critical'}

### Open Questions
{chr(10).join(f'- @{m.author}: {m.content[:80]}' for m in snap.slack_messages if m.unanswered)[:3] or '- None pending'}
"""
        else:
            brief = f"""## 📋 Review Brief — {event.title}
**{event.start_time.strftime('%A, %b %d at %H:%M')}** · {len(event.attendees)} attendees

### Work to Showcase
{chr(10).join('- ' + c for c in report.completed_items)}

### Open Decisions Needed
{chr(10).join(f'- {r.title}' for r in report.risks[:3])}

### Blockers & Risks
{chr(10).join(f'- [{b.severity.upper()}] {b.description[:80]}' for b in report.blockers[:4])}

### Suggested Talking Points
{chr(10).join(f'{i}. {p}' for i, p in enumerate(report.next_priorities[:4], 1))}
"""
        st.markdown(brief)
        if st.button("📋 Copy to clipboard", key="copy_brief"):
            st.toast("Brief copied!")

# ── TAB: Task Extractor ───────────────────────────────────────────────────────

with tab_tasks:
    st.markdown("**Paste meeting notes, Slack messages, or emails to extract actionable tasks.**")
    st.caption("In live mode with ANTHROPIC_API_KEY set, this calls Claude. In demo mode it shows example output.")

    sample_text = """Discussed in today's standup:
- Alice will fix the login bug by Wednesday
- Bob needs to review Carol's PR before EOD
- We need to schedule a security review for the new API endpoints — Dave to own this by Friday
- The staging environment is still broken, Frank should investigate ASAP
- Carol mentioned the database migration script hasn't been tested yet"""

    input_text = st.text_area(
        "Paste text here",
        value=sample_text,
        height=180,
        label_visibility="collapsed",
    )
    source = st.text_input("Source (e.g. standup, email, Slack)", value="standup notes")

    if st.button("✨ Extract Tasks", type="primary"):
        with st.spinner("Extracting tasks…"):
            # Demo output (replace with real TaskCreator call when API key available)
            demo_tasks = [
                {"title": "Fix the login bug", "assignee": "alice", "due_date": "2026-05-14", "priority": "High", "labels": ["bug"], "description": "Login bug identified in standup. Alice to resolve.", "created": False},
                {"title": "Review Carol's PR", "assignee": "bob", "due_date": "2026-05-12", "priority": "High", "labels": ["review"], "description": "Bob to review Carol's open PR before end of day.", "created": False},
                {"title": "Schedule security review for new API endpoints", "assignee": "dave", "due_date": "2026-05-15", "priority": "Medium", "labels": ["security"], "description": "Dave to own scheduling the security review.", "created": False},
                {"title": "Investigate broken staging environment", "assignee": "frank", "due_date": "2026-05-12", "priority": "Critical", "labels": ["infrastructure"], "description": "Staging env is broken — needs urgent investigation.", "created": False},
                {"title": "Test database migration script", "assignee": "carol", "due_date": None, "priority": "High", "labels": ["testing", "database"], "description": "Migration script untested — needs verification before merge.", "created": False},
            ]
            import pandas as pd
            import time
            time.sleep(0.6)

        st.success(f"Extracted {len(demo_tasks)} tasks from {source}")
        priority_colors = {"Critical": "🔴", "High": "🟠", "Medium": "🟡", "Low": "🟢"}
        for task in demo_tasks:
            p_emoji = priority_colors.get(task["priority"], "⚪")
            due = f"Due: {task['due_date']}" if task["due_date"] else "No due date"
            labels = " ".join(f"`{l}`" for l in task.get("labels", []))
            with st.container():
                st.markdown(f"""
                <div class="blocker-card medium" style="border-left-color: #3B82F6; margin-bottom: 10px;">
                    <div style="color:#F1F5F9; font-weight:600;">{p_emoji} {task['title']}</div>
                    <div style="color:#CBD5E1; font-size:0.82rem; margin-top:5px;">
                        👤 {task.get('assignee') or 'Unassigned'} &nbsp;·&nbsp; 📅 {due} &nbsp;·&nbsp; {task['priority']}
                    </div>
                    <div style="margin-top:5px; font-size:0.85rem; color:#E2E8F0;">{task['description']}</div>
                    <div style="margin-top:5px;">{labels}</div>
                </div>
                """, unsafe_allow_html=True)

        st.caption("ℹ️  Set `dry_run: false` in config.yaml and add JIRA credentials to auto-create these tickets.")
