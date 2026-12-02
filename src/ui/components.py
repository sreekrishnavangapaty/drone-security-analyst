"""Reusable Plotly charts and HTML UI widgets for the SOC dashboard."""

from __future__ import annotations

from typing import Any, Dict, List

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from config.settings import ZONE_COORDINATES


def render_page_banner(title: str, subtitle: str) -> None:
    st.markdown(
        f"""
        <div class="soc-header-banner">
            <div class="soc-header-title">{title}</div>
            <div class="soc-header-sub">{subtitle}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_kpi_card(label: str, value: str | int, delta: str = "") -> None:
    delta_html = f'<div class="kpi-delta">{delta}</div>' if delta else ""
    st.markdown(
        f"""
        <div class="kpi-card">
            <div class="kpi-label">{label}</div>
            <div class="kpi-value">{value}</div>
            {delta_html}
        </div>
        """,
        unsafe_allow_html=True,
    )


def severity_badge_html(severity: str) -> str:
    sev = (severity or "LOW").upper()
    cls = {
        "CRITICAL": "badge-critical",
        "HIGH": "badge-high",
        "MEDIUM": "badge-medium",
        "LOW": "badge-low",
    }.get(sev, "badge-low")
    return f'<span class="badge {cls}">{sev}</span>'


def source_mode_badge_html(source_mode: str) -> str:
    mode = (source_mode or "simulated").lower()
    if mode == "vlm_transformers":
        return '<span class="badge badge-vlm">VLM (BLIP)</span>'
    if mode == "cv_heuristic":
        return '<span class="badge badge-cv">CV Heuristic</span>'
    return '<span class="badge badge-sim">Simulated Feed</span>'


def build_zone_activity_chart(zone_activity: List[Dict[str, Any]]) -> go.Figure:
    if not zone_activity:
        fig = go.Figure()
        fig.update_layout(template="plotly_dark", height=300, title="Zone Activity")
        return fig
    df = pd.DataFrame(zone_activity)
    fig = px.bar(
        df,
        x="zone",
        y="event_count",
        color="event_count",
        color_continuous_scale="Tealgrn",
        title="Events by Property Monitoring Zone",
        labels={"zone": "Zone", "event_count": "Events"},
    )
    fig.update_layout(
        template="plotly_dark",
        paper_bgcolor="#131c2b",
        plot_bgcolor="#131c2b",
        height=320,
        margin=dict(l=20, r=20, t=45, b=20),
        coloraxis_showscale=False,
    )
    return fig


def build_event_timeline_chart(events: List[Dict[str, Any]]) -> go.Figure:
    if not events:
        fig = go.Figure()
        fig.update_layout(template="plotly_dark", height=320, title="Event Timeline")
        return fig
    df = pd.DataFrame(events)
    df["risk_label"] = df["is_suspicious"].apply(
        lambda x: "Suspicious / Alertable" if x else "Routine Observation"
    )
    fig = px.scatter(
        df,
        x="timestamp",
        y="location",
        color="risk_label",
        symbol="object_type",
        hover_data=["frame_id", "object_description", "activity", "group_id"],
        color_discrete_map={
            "Suspicious / Alertable": "#ef4444",
            "Routine Observation": "#38bdf8",
        },
        title="Chronological Property Event Timeline",
    )
    fig.update_traces(marker=dict(size=12))
    fig.update_layout(
        template="plotly_dark",
        paper_bgcolor="#131c2b",
        plot_bgcolor="#131c2b",
        height=340,
        margin=dict(l=20, r=20, t=45, b=20),
        xaxis_title="Timestamp",
        yaxis_title="Monitoring Zone",
        legend_title="Classification",
    )
    return fig


def build_telemetry_chart(telemetry: List[Dict[str, Any]]) -> go.Figure:
    if not telemetry:
        fig = go.Figure()
        fig.update_layout(template="plotly_dark", height=320, title="Telemetry")
        return fig
    df = pd.DataFrame(telemetry)
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=df["timestamp"],
            y=df["battery_pct"],
            mode="lines+markers",
            name="Battery (%)",
            line=dict(color="#22c55e", width=2.5),
        )
    )
    fig.add_trace(
        go.Scatter(
            x=df["timestamp"],
            y=df["altitude"],
            mode="lines+markers",
            name="Altitude (m)",
            yaxis="y2",
            line=dict(color="#38bdf8", width=2, dash="dot"),
        )
    )
    fig.update_layout(
        template="plotly_dark",
        paper_bgcolor="#131c2b",
        plot_bgcolor="#131c2b",
        height=340,
        title="Drone Battery & Altitude Profile",
        xaxis_title="Timestamp",
        yaxis=dict(title="Battery (%)", range=[0, 105]),
        yaxis2=dict(title="Altitude (m)", overlaying="y", side="right", range=[0, 40]),
        margin=dict(l=20, r=40, t=45, b=20),
    )
    return fig


def build_perimeter_map(telemetry: List[Dict[str, Any]]) -> go.Figure:
    fig = go.Figure()
    # Plot fixed property zones
    zone_names = list(ZONE_COORDINATES.keys())
    lats = [ZONE_COORDINATES[z][0] for z in zone_names]
    lons = [ZONE_COORDINATES[z][1] for z in zone_names]
    fig.add_trace(
        go.Scatter(
            x=lons,
            y=lats,
            mode="markers+text",
            text=zone_names,
            textposition="top center",
            name="Property Zones",
            marker=dict(size=14, color="#f59e0b", symbol="diamond"),
        )
    )
    if telemetry:
        df = pd.DataFrame(telemetry)
        fig.add_trace(
            go.Scatter(
                x=df["longitude"],
                y=df["latitude"],
                mode="lines+markers",
                name="Drone Flight Path",
                text=df["zone"] + " | Bat: " + df["battery_pct"].astype(str) + "%",
                line=dict(color="#38bdf8", width=2),
                marker=dict(size=8, color="#38bdf8"),
            )
        )
    fig.update_layout(
        template="plotly_dark",
        paper_bgcolor="#131c2b",
        plot_bgcolor="#131c2b",
        height=340,
        title="Property Perimeter Coordinates & Drone Patrol Path",
        xaxis_title="Longitude",
        yaxis_title="Latitude",
        margin=dict(l=20, r=20, t=45, b=20),
    )
    return fig
