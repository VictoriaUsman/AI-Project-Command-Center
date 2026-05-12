"""Plotly chart builders for the Project Command Center dashboard."""
from __future__ import annotations

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

_SEV_COLORS = {
    "critical": "#EF4444",
    "high": "#F97316",
    "medium": "#EAB308",
    "low": "#22C55E",
}
_STATUS_COLORS = {
    "open": "#3B82F6",
    "stale": "#EF4444",
    "draft": "#94A3B8",
    "review_requested": "#F97316",
    "approved": "#22C55E",
    "merged": "#8B5CF6",
    "In Progress": "#3B82F6",
    "To Do": "#94A3B8",
    "In Review": "#F97316",
    "Blocked": "#EF4444",
    "Done": "#22C55E",
}


def health_gauge(score: int) -> go.Figure:
    if score >= 80:
        color, label = "#22C55E", "Healthy"
    elif score >= 60:
        color, label = "#EAB308", "Fair"
    elif score >= 40:
        color, label = "#F97316", "At Risk"
    else:
        color, label = "#EF4444", "Critical"

    fig = go.Figure(go.Indicator(
        mode="gauge+number",
        value=score,
        number={"suffix": "/100", "font": {"size": 28, "color": color}},
        gauge={
            "axis": {"range": [0, 100], "tickwidth": 1, "tickcolor": "#64748B"},
            "bar": {"color": color, "thickness": 0.25},
            "bgcolor": "#1E293B",
            "borderwidth": 0,
            "steps": [
                {"range": [0, 40], "color": "#7F1D1D"},
                {"range": [40, 60], "color": "#7C2D12"},
                {"range": [60, 80], "color": "#713F12"},
                {"range": [80, 100], "color": "#14532D"},
            ],
            "threshold": {
                "line": {"color": color, "width": 4},
                "thickness": 0.75,
                "value": score,
            },
        },
        title={"text": f"<b>{label}</b>", "font": {"size": 16, "color": color}},
    ))
    fig.update_layout(
        height=220,
        margin={"l": 20, "r": 20, "t": 40, "b": 10},
        paper_bgcolor="rgba(0,0,0,0)",
        font_color="#E2E8F0",
    )
    return fig


def blockers_by_severity(blockers: list) -> go.Figure:
    if not blockers:
        return _empty_chart("No blockers detected")

    counts = {"critical": 0, "high": 0, "medium": 0, "low": 0}
    for b in blockers:
        counts[b.severity] = counts.get(b.severity, 0) + 1

    df = pd.DataFrame([
        {"Severity": sev.capitalize(), "Count": cnt, "color": _SEV_COLORS[sev]}
        for sev, cnt in counts.items() if cnt > 0
    ])
    df = df.sort_values("Count", ascending=True)

    fig = go.Figure(go.Bar(
        x=df["Count"],
        y=df["Severity"],
        orientation="h",
        marker_color=df["color"].tolist(),
        text=df["Count"],
        textposition="outside",
        hovertemplate="%{y}: %{x} blockers<extra></extra>",
    ))
    fig.update_layout(**_dark_layout(height=220, title="Blockers by Severity"))
    fig.update_xaxes(showgrid=False, visible=False)
    fig.update_yaxes(showgrid=False)
    return fig


def pr_status_donut(prs: list) -> go.Figure:
    if not prs:
        return _empty_chart("No pull requests")

    counts: dict[str, int] = {}
    for pr in prs:
        counts[pr.status] = counts.get(pr.status, 0) + 1

    labels = list(counts.keys())
    values = list(counts.values())
    colors = [_STATUS_COLORS.get(s, "#94A3B8") for s in labels]

    fig = go.Figure(go.Pie(
        labels=[s.replace("_", " ").title() for s in labels],
        values=values,
        hole=0.55,
        marker={"colors": colors, "line": {"color": "#0F172A", "width": 2}},
        textinfo="label+value",
        hovertemplate="%{label}: %{value} PRs<extra></extra>",
    ))
    fig.update_layout(**_dark_layout(height=250, title="PR Status"))
    return fig


def ticket_status_bar(tickets: list) -> go.Figure:
    if not tickets:
        return _empty_chart("No tickets")

    counts: dict[str, int] = {}
    for t in tickets:
        counts[t.status] = counts.get(t.status, 0) + 1

    df = pd.DataFrame([
        {"Status": status, "Count": cnt}
        for status, cnt in sorted(counts.items(), key=lambda x: -x[1])
    ])
    colors = [_STATUS_COLORS.get(s, "#94A3B8") for s in df["Status"]]

    fig = go.Figure(go.Bar(
        x=df["Status"],
        y=df["Count"],
        marker_color=colors,
        text=df["Count"],
        textposition="outside",
        hovertemplate="%{x}: %{y} tickets<extra></extra>",
    ))
    fig.update_layout(**_dark_layout(height=250, title="Ticket Status"))
    fig.update_yaxes(showgrid=True, gridcolor="#1E293B")
    return fig


def blocker_trend(trend_data: list[dict]) -> go.Figure:
    if not trend_data:
        return _empty_chart("No trend data")

    df = pd.DataFrame(trend_data)
    fig = go.Figure()

    for sev, color in _SEV_COLORS.items():
        if sev in df.columns:
            fig.add_trace(go.Scatter(
                x=df["date"],
                y=df[sev],
                name=sev.capitalize(),
                mode="lines+markers",
                line={"color": color, "width": 2},
                marker={"size": 5},
                fill="tonexty" if sev == "low" else None,
                hovertemplate=f"<b>{sev.capitalize()}</b>: %{{y}}<br>%{{x}}<extra></extra>",
            ))

    fig.add_trace(go.Scatter(
        x=df["date"],
        y=df["total"],
        name="Total",
        mode="lines",
        line={"color": "#CBD5E1", "width": 2, "dash": "dot"},
        hovertemplate="<b>Total</b>: %{y}<br>%{x}<extra></extra>",
    ))

    fig.update_layout(**_dark_layout(height=300, title="Blocker Trend (14 days)"))
    fig.update_xaxes(showgrid=False)
    fig.update_yaxes(showgrid=True, gridcolor="#1E293B")
    return fig


def owner_workload(owners_to_notify: dict[str, list[str]]) -> go.Figure:
    if not owners_to_notify:
        return _empty_chart("No action items")

    df = pd.DataFrame([
        {"Owner": f"@{owner}", "Items": len(items)}
        for owner, items in sorted(owners_to_notify.items(), key=lambda x: -len(x[1]))
    ])

    colors = []
    for cnt in df["Items"]:
        if cnt >= 3:
            colors.append(_SEV_COLORS["critical"])
        elif cnt == 2:
            colors.append(_SEV_COLORS["high"])
        else:
            colors.append(_SEV_COLORS["medium"])

    fig = go.Figure(go.Bar(
        x=df["Owner"],
        y=df["Items"],
        marker_color=colors,
        text=df["Items"],
        textposition="outside",
        hovertemplate="%{x}: %{y} action items<extra></extra>",
    ))
    fig.update_layout(**_dark_layout(height=260, title="Action Items by Owner"))
    fig.update_yaxes(showgrid=True, gridcolor="#1E293B")
    return fig


def pr_age_scatter(prs: list) -> go.Figure:
    if not prs:
        return _empty_chart("No pull requests")

    df = pd.DataFrame([
        {
            "PR": f"#{pr.id}",
            "Title": pr.title[:40] + ("…" if len(pr.title) > 40 else ""),
            "Days Open": pr.days_open,
            "Status": pr.status.replace("_", " ").title(),
            "Author": pr.author,
            "Reviewers": len(pr.reviewers),
        }
        for pr in prs
    ])

    fig = px.scatter(
        df,
        x="Days Open",
        y="Reviewers",
        color="Status",
        size="Days Open",
        size_max=25,
        hover_data=["PR", "Title", "Author"],
        color_discrete_map={s.replace("_", " ").title(): c for s, c in _STATUS_COLORS.items()},
    )
    fig.update_layout(**_dark_layout(height=320, title="PR Age vs Reviewer Count"))
    fig.update_xaxes(showgrid=True, gridcolor="#1E293B")
    fig.update_yaxes(showgrid=True, gridcolor="#1E293B")
    return fig


def integration_status_table(connectors_config: dict) -> pd.DataFrame:
    rows = []
    for name, cfg in connectors_config.items():
        enabled = cfg.get("enabled", True)
        rows.append({
            "Integration": name.replace("_", " ").title(),
            "Status": "✅ Active" if enabled else "⏸️ Disabled",
            "Config": _connector_config_summary(name, cfg),
        })
    return pd.DataFrame(rows)


def _connector_config_summary(name: str, cfg: dict) -> str:
    if name == "github":
        return f"repo: {cfg.get('repo', '—')}"
    if name == "jira":
        return f"project: {cfg.get('project_key', '—')} @ {cfg.get('server', '—')[:30]}"
    if name == "slack":
        channels = cfg.get("channels", [])
        return f"{len(channels)} channel(s)"
    if name == "google_calendar":
        return f"calendar: {cfg.get('calendar_id', 'primary')}"
    if name == "notion":
        db = cfg.get("database_id", "—")
        return f"db: {db[:12]}…" if len(db) > 12 else f"db: {db}"
    if name == "gmail":
        return f"labels: {', '.join(cfg.get('labels', []))}"
    return "—"


def _dark_layout(height: int, title: str) -> dict:
    return {
        "height": height,
        "margin": {"l": 20, "r": 20, "t": 40, "b": 20},
        "paper_bgcolor": "rgba(0,0,0,0)",
        "plot_bgcolor": "rgba(0,0,0,0)",
        "font": {"color": "#E2E8F0", "family": "Inter, sans-serif"},
        "title": {"text": f"<b>{title}</b>", "font": {"size": 14}, "x": 0},
        "legend": {"bgcolor": "rgba(0,0,0,0)", "font": {"size": 11}},
        "showlegend": True,
    }


def _empty_chart(message: str) -> go.Figure:
    fig = go.Figure()
    fig.add_annotation(
        text=message,
        xref="paper", yref="paper",
        x=0.5, y=0.5, showarrow=False,
        font={"size": 14, "color": "#64748B"},
    )
    fig.update_layout(
        height=200,
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        margin={"l": 0, "r": 0, "t": 0, "b": 0},
    )
    return fig


def calculate_health_score(blockers: list, risks: list) -> int:
    score = 100
    for b in blockers:
        score -= {"critical": 20, "high": 10, "medium": 5, "low": 2}.get(b.severity, 0)
    for r in risks:
        score -= {"critical": 15, "high": 10, "medium": 5, "low": 2}.get(r.severity, 0)
    return max(0, min(100, score))
