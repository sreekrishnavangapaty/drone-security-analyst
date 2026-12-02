"""Drone Security Analyst Agent — Streamlit Security Operations Center Dashboard."""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any, Dict

import pandas as pd
import streamlit as st

from config.settings import MONITORING_ZONES, AlertConfig, get_settings
from src.agent.analyst_agent import SecurityAnalystAgent
from src.agent.summarizer import VideoSummarizer
from src.pipeline import DroneSecurityPipeline
from src.ui.components import (
    build_event_timeline_chart,
    build_perimeter_map,
    build_telemetry_chart,
    build_zone_activity_chart,
    render_kpi_card,
    render_page_banner,
    severity_badge_html,
    source_mode_badge_html,
)
from src.ui.styles import SOC_CSS

st.set_page_config(
    page_title="FlytBase Drone Security Analyst",
    page_icon="🛡️",
    layout="wide",
    initial_sidebar_state="expanded",
)
st.markdown(SOC_CSS, unsafe_allow_html=True)


def get_pipeline() -> DroneSecurityPipeline:
    if "pipeline" not in st.session_state:
        pipeline = DroneSecurityPipeline(get_settings())
        # Auto-seed once on fresh empty database so first launch is immediately useful
        if pipeline.db.get_summary_metrics()["total_frames"] == 0:
            pipeline.run_simulated_demo(reset_existing=False, render_images=True)
        st.session_state["pipeline"] = pipeline
    return st.session_state["pipeline"]


def get_agent(pipeline: DroneSecurityPipeline) -> SecurityAnalystAgent:
    if "analyst_agent" not in st.session_state:
        st.session_state["analyst_agent"] = SecurityAnalystAgent(pipeline.db)
    if "chat_messages" not in st.session_state:
        st.session_state["chat_messages"] = []
    return st.session_state["analyst_agent"]


def render_overview(pipeline: DroneSecurityPipeline) -> None:
    render_page_banner(
        "Overview Dashboard",
        "Autonomous docked-drone perimeter monitoring, historical frame indexing, and real-time threat detection.",
    )
    metrics = pipeline.db.get_summary_metrics()
    summarizer = VideoSummarizer(pipeline.db)
    summary = summarizer.generate_summary()

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        render_kpi_card("Indexed Frames", metrics["total_frames"], "SQLite frame-by-frame index")
    with c2:
        render_kpi_card("Tracked Entities", metrics["unique_tracks"], f"{metrics['total_events']} total events")
    with c3:
        render_kpi_card(
            "Open Security Alerts",
            metrics["open_alerts"],
            f"{metrics['high_priority_alerts']} HIGH / CRITICAL",
        )
    with c4:
        latest = metrics["latest_telemetry"]
        bat = f"{latest['battery_pct']:.1f}%" if latest else "N/A"
        status = latest["flight_status"] if latest else "OFFLINE"
        render_kpi_card("Drone Battery", bat, f"Status: {status}")

    st.markdown(
        f'<div class="summary-callout"><strong>Executive Summary:</strong> {summary.one_sentence_summary}</div>',
        unsafe_allow_html=True,
    )

    col_left, col_right = st.columns([1.2, 1.0])
    events = pipeline.db.search_events(limit=500)
    with col_left:
        st.plotly_chart(build_event_timeline_chart(events), width="stretch")
    with col_right:
        st.plotly_chart(
            build_zone_activity_chart(metrics["zone_activity"]), width="stretch"
        )

    st.subheader("Recent High-Priority & Active Alerts")
    alerts = pipeline.db.query_alerts(limit=6)
    if not alerts:
        st.info("No alerts have been triggered yet.")
    else:
        for al in alerts:
            badge = severity_badge_html(al["severity"])
            st.markdown(
                f"{badge} &nbsp; **`{al['timestamp']}`** | **{al['location']}** | "
                f"`{al['triggering_rule']}` — {al['description']} *(Status: {al['status']})*",
                unsafe_allow_html=True,
            )


def render_telemetry(pipeline: DroneSecurityPipeline) -> None:
    render_page_banner(
        "Drone Telemetry",
        "Real-time and historical telemetry logs across all five fixed-property monitoring zones.",
    )
    col_a, col_b = st.columns([1, 2])
    with col_a:
        zone_filter = st.selectbox("Filter Zone", ["All", "Docking Station", *MONITORING_ZONES])
    with col_b:
        st.write("")
        if st.button("Simulate New Multi-Zone Patrol Cycle", type="primary"):
            cycle = pipeline.telemetry_sim.generate_patrol_cycle(initial_battery=95.0)
            new_alerts = 0
            for rec in cycle:
                pipeline.db.insert_telemetry(rec)
                new_alerts += len(pipeline.alert_engine.evaluate_telemetry(rec))
            st.success(
                f"Simulated {len(cycle)} patrol telemetry points across all zones ({new_alerts} battery alert(s))."
            )
            st.rerun()

    telemetry = pipeline.db.get_telemetry(zone=zone_filter)
    if not telemetry:
        st.info("No telemetry records match the selected zone.")
        return

    latest = telemetry[-1]
    k1, k2, k3, k4 = st.columns(4)
    with k1:
        render_kpi_card("Drone ID", latest["drone_id"], f"Zone: {latest['zone']}")
    with k2:
        render_kpi_card("Altitude", f"{latest['altitude']:.1f} m", f"Speed: {latest['speed']:.1f} m/s")
    with k3:
        render_kpi_card("Battery", f"{latest['battery_pct']:.1f}%", latest["flight_status"])
    with k4:
        render_kpi_card("Coordinates", f"{latest['latitude']:.4f}", f"Lon: {latest['longitude']:.4f}")

    c1, c2 = st.columns(2)
    with c1:
        st.plotly_chart(build_telemetry_chart(telemetry), width="stretch")
    with c2:
        st.plotly_chart(build_perimeter_map(telemetry), width="stretch")

    st.subheader("Telemetry Log Table")
    st.dataframe(pd.DataFrame(telemetry), width="stretch", hide_index=True)


def render_video_analysis(pipeline: DroneSecurityPipeline) -> None:
    render_page_banner(
        "Video Analysis & Ingestion",
        "Clearly separates simulated demonstration feeds from live Vision-Language Model (BLIP) & OpenCV analysis.",
    )
    tab_sim, tab_img, tab_vid = st.tabs(
        ["Simulated Patrol Dataset", "Upload Image (VLM / CV)", "Upload Video (OpenCV Extraction)"]
    )

    with tab_sim:
        st.info(
            "Simulated mode uses deterministic 24-hour perimeter scenario descriptions paired with "
            "synthetic aerial frames. Every record is tagged `source_mode = simulated`."
        )
        c1, c2 = st.columns([1, 3])
        with c1:
            if st.button("Reload / Run Simulated Demo", type="primary"):
                res = pipeline.run_simulated_demo(reset_existing=True, render_images=True)
                st.success(
                    f"Processed {res['frames_count']} simulated frames -> "
                    f"{res['events_count']} events, {res['alerts_count']} alerts."
                )
                st.rerun()
        sim_frames = pipeline.db.query_frames(source_mode="simulated")
        if sim_frames:
            cols = st.columns(3)
            for idx, f in enumerate(sim_frames):
                with cols[idx % 3]:
                    st.markdown(
                        f"**{f['frame_id']}** · `{f['timestamp'][11:]}` · {source_mode_badge_html(f['source_mode'])}",
                        unsafe_allow_html=True,
                    )
                    if f.get("image_path") and Path(f["image_path"]).exists():
                        st.image(f["image_path"], width="stretch")
                    st.caption(f"[{f['zone']}] {f['description']}")

    with tab_img:
        st.write(
            f"**Active Visual Engine:** `{pipeline.vlm.model_name}` "
            f"(mode: `{pipeline.vlm.mode}`, HF loaded: `{pipeline.vlm.is_vlm_loaded}`)"
        )
        up_img = st.file_uploader("Upload security snapshot", type=["png", "jpg", "jpeg", "webp"])
        c1, c2, c3 = st.columns(3)
        with c1:
            img_zone = st.selectbox("Monitoring Zone", MONITORING_ZONES, key="img_zone")
        with c2:
            img_time = st.text_input(
                "Capture Timestamp",
                value=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                key="img_ts",
            )
        with c3:
            img_bat = st.slider("Drone Battery (%)", 5, 100, 84, key="img_bat")

        if st.button("Analyze & Index Uploaded Image", disabled=up_img is None):
            assert up_img is not None
            res = pipeline.ingest_uploaded_image(
                image_bytes=up_img.getvalue(),
                filename=up_img.name,
                zone=img_zone,
                timestamp=img_time,
                battery_pct=float(img_bat),
            )
            frame = res["frame"]
            st.success(f"Indexed frame `{frame.frame_id}` using `{frame.source_mode}`.")
            st.markdown(source_mode_badge_html(frame.source_mode), unsafe_allow_html=True)
            st.write(f"**Description:** {frame.description}")
            st.caption(f"Confidence: {frame.confidence:.2f} | Note: {frame.uncertainty_note}")
            if res["alerts"]:
                st.warning(f"Triggered {len(res['alerts'])} alert(s)!")

    with tab_vid:
        up_vid = st.file_uploader("Upload drone patrol video", type=["mp4", "avi", "mov"])
        c1, c2, c3 = st.columns(3)
        with c1:
            vid_zone = st.selectbox("Video Monitoring Zone", MONITORING_ZONES, key="vid_zone")
        with c2:
            interval = st.number_input("Extract Every N Seconds", min_value=0.5, max_value=30.0, value=1.0, step=0.5)
        with c3:
            max_f = st.number_input("Max Extracted Frames", min_value=1, max_value=20, value=4, step=1)

        col_btn1, col_btn2 = st.columns(2)
        run_uploaded = col_btn1.button("Extract & Analyze Uploaded Video", disabled=up_vid is None)
        sample_clip = pipeline.settings.sample_frames_dir / "sample_patrol_clip.mp4"
        run_sample_vid = col_btn2.button("Process Built-in Sample Patrol MP4")

        target_video_path: Path | None = None
        if run_uploaded and up_vid is not None:
            saved_vid = pipeline.settings.uploads_dir / up_vid.name.replace(" ", "_")
            saved_vid.write_bytes(up_vid.getvalue())
            target_video_path = saved_vid
        elif run_sample_vid:
            if not sample_clip.exists():
                pipeline.frame_processor.create_sample_patrol_video(sample_clip)
            target_video_path = sample_clip

        if target_video_path:
            res = pipeline.ingest_uploaded_video(
                video_path=target_video_path,
                zone=vid_zone,
                sample_interval_seconds=float(interval),
                max_frames=int(max_f),
            )
            st.success(
                f"Extracted and indexed {res['frames_count']} video frames -> "
                f"{res['events_count']} events, {res['alerts_count']} alert(s)."
            )
            vcols = st.columns(2)
            for idx, fr in enumerate(res["frames"]):
                with vcols[idx % 2]:
                    st.markdown(
                        f"**{fr.frame_id}** · `{fr.timestamp}` · {source_mode_badge_html(fr.source_mode)}",
                        unsafe_allow_html=True,
                    )
                    if fr.image_path and Path(fr.image_path).exists():
                        st.image(fr.image_path, width="stretch")
                    st.caption(fr.description)


def render_frame_explorer(pipeline: DroneSecurityPipeline) -> None:
    render_page_banner(
        "Frame Explorer (SQLite Frame-by-Frame Index)",
        "Cross-domain temporal, spatial, and object-level lookup across every processed video frame.",
    )
    with st.expander("Why Frame-by-Frame Indexing Matters & Live Scalability Benchmark", expanded=False):
        st.write(
            "Every frame is persisted in SQLite with indexed `timestamp`, `zone`, `event_category`, "
            "`telemetry_id`, and `detected_objects_json`. This allows instant forensic queries like "
            "'show all truck events', 'frames between 08:00 and 09:00', or 'Main Gate activity' "
            "without re-scanning raw video files."
        )
        b_col1, b_col2 = st.columns([1, 2])
        bench_size = b_col1.selectbox("Benchmark Frame Volume", [250, 500, 1000], index=2)
        if b_col2.button("Run Isolated Indexing Scalability Benchmark"):
            bench = pipeline.run_indexing_benchmark(num_frames=int(bench_size))
            st.success(
                f"Indexed **{bench['num_frames']}** frames + telemetry + tracks in "
                f"**{bench['ingest_total_ms']} ms** ({bench['frames_per_second']} frames/s). "
                f"Object query (`Ford F150`): **{bench['object_query_ms']} ms** ({bench['object_hits']} hits) | "
                f"1-hour window query: **{bench['time_query_ms']} ms** ({bench['time_hits']} hits)."
            )

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        obj_q = st.text_input("Object / Keyword Search", placeholder="e.g., Ford F150, truck, person")
    with c2:
        zone_q = st.selectbox("Zone", ["All", *MONITORING_ZONES], key="fx_zone")
    with c3:
        cat_q = st.selectbox(
            "Event Category",
            ["All", "vehicle_entry", "vehicle_exit", "vehicle_movement", "person_activity", "loitering", "intrusion", "system", "observation"],
        )
    with c4:
        mode_q = st.selectbox("Source Mode", ["All", "simulated", "vlm_transformers", "cv_heuristic"])

    t1, t2 = st.columns(2)
    with t1:
        start_ts = st.text_input("Start Timestamp (optional)", placeholder="YYYY-MM-DD 00:00:00")
    with t2:
        end_ts = st.text_input("End Timestamp (optional)", placeholder="YYYY-MM-DD 23:59:59")

    frames = pipeline.db.query_frames(
        object_query=obj_q or None,
        zone=zone_q,
        category=cat_q,
        source_mode=mode_q,
        start_ts=start_ts.strip() or None,
        end_ts=end_ts.strip() or None,
    )
    st.caption(f"Showing **{len(frames)}** indexed frame(s).")

    if not frames:
        st.info("No indexed frames match your search filters.")
        return

    for f in frames:
        with st.container(border=True):
            left, right = st.columns([1, 2.2])
            with left:
                if f.get("image_path") and Path(f["image_path"]).exists():
                    st.image(f["image_path"], width="stretch")
                else:
                    st.caption("No preview image stored")
            with right:
                st.markdown(
                    f"#### {f['frame_id']} — {f['zone']} &nbsp; {source_mode_badge_html(f['source_mode'])}",
                    unsafe_allow_html=True,
                )
                st.write(f"**Description:** {f['description']}")
                st.write(
                    f"**Timestamp:** `{f['timestamp']}` | **Category:** `{f['event_category']}` | "
                    f"**Confidence:** `{f['confidence']:.2f}`"
                )
                objs = ", ".join(f["detected_objects"]) if f["detected_objects"] else "None"
                st.write(
                    f"**Detected Objects:** {objs} | **Telemetry:** `{f.get('telemetry_id') or 'N/A'}` "
                    f"(Alt: {f.get('altitude') or '-'}m, Bat: {f.get('battery_pct') or '-'}%)"
                )
                if f.get("uncertainty_note"):
                    st.caption(f"Note: {f['uncertainty_note']}")


def render_event_history(pipeline: DroneSecurityPipeline) -> None:
    render_page_banner(
        "Event History & Cross-Frame Context",
        "Grouped object tracks prevent consecutive frame sightings from inflating entry counts.",
    )
    st.subheader("Object Observation History (Context Management)")
    tracks = [t for t in pipeline.db.get_object_tracks() if t["track_id"] != "TRK-SYSTEM"]
    if tracks:
        st.dataframe(
            pd.DataFrame(tracks)[
                [
                    "track_id",
                    "canonical_label",
                    "object_type",
                    "entry_count",
                    "exit_count",
                    "total_observations",
                    "current_state",
                    "last_zone",
                    "match_type",
                    "first_seen",
                    "last_seen",
                ]
            ],
            width="stretch",
            hide_index=True,
        )
    else:
        st.info("No object tracks stored yet.")

    st.subheader("Structured Event Records")
    c1, c2, c3 = st.columns(3)
    with c1:
        ev_obj = st.text_input("Filter Object Description", key="ev_obj")
    with c2:
        ev_loc = st.selectbox("Filter Location", ["All", *MONITORING_ZONES], key="ev_loc")
    with c3:
        susp_only = st.checkbox("Suspicious Events Only", value=False)

    events = pipeline.db.search_events(
        object_query=ev_obj or None,
        location=ev_loc,
        suspicious_only=susp_only,
    )
    if events:
        st.dataframe(
            pd.DataFrame(events)[
                [
                    "event_id",
                    "timestamp",
                    "frame_id",
                    "track_id",
                    "group_id",
                    "object_description",
                    "location",
                    "activity",
                    "event_category",
                    "is_suspicious",
                    "match_type",
                ]
            ],
            width="stretch",
            hide_index=True,
        )
    else:
        st.info("No structured events match the current filter.")


def render_security_alerts(pipeline: DroneSecurityPipeline) -> None:
    render_page_banner(
        "Security Alert Engine",
        "Deterministic rule-based threat and battery alerts with deduplication and operator resolution workflow.",
    )
    c1, c2, c3 = st.columns(3)
    with c1:
        sev_f = st.selectbox("Severity", ["All", "CRITICAL", "HIGH", "MEDIUM", "LOW"])
    with c2:
        stat_f = st.selectbox("Status", ["All", "OPEN", "ACKNOWLEDGED", "RESOLVED"])
    with c3:
        loc_f = st.selectbox("Zone", ["All", "Docking Station", *MONITORING_ZONES], key="al_loc")

    alerts = pipeline.db.query_alerts(severity=sev_f, status=stat_f, location=loc_f)
    if not alerts:
        st.info("No security alerts match the selected filters.")
        return

    for al in alerts:
        with st.container(border=True):
            top_l, top_r = st.columns([3, 1])
            with top_l:
                st.markdown(
                    f"{severity_badge_html(al['severity'])} &nbsp; **{al['triggering_rule']}** "
                    f"— `{al['alert_id']}` &nbsp; *(Status: `{al['status']}`)*",
                    unsafe_allow_html=True,
                )
                st.write(f"**{al['description']}**")
                st.write(
                    f"Time: `{al['timestamp']}` | Location: **{al['location']}** | "
                    f"Related Frame: `{al['frame_id'] or 'Telemetry'}`"
                )
                st.caption(f"Recommended Action: {al['recommended_action']}")
            with top_r:
                b1, b2 = st.columns(2)
                if b1.button("Ack", key=f"ack_{al['alert_id']}", disabled=al["status"] != "OPEN"):
                    pipeline.db.update_alert_status(al["alert_id"], "ACKNOWLEDGED")
                    st.rerun()
                if b2.button("Resolve", key=f"res_{al['alert_id']}", disabled=al["status"] == "RESOLVED"):
                    pipeline.db.update_alert_status(al["alert_id"], "RESOLVED")
                    st.rerun()


def render_ai_analyst(pipeline: DroneSecurityPipeline) -> None:
    render_page_banner(
        "AI Security Analyst Agent",
        "Database-grounded natural-language Q&A with conversational follow-up context and zero hallucination.",
    )
    agent = get_agent(pipeline)

    st.caption("Quick Sample Questions (click to run):")
    sample_qs = [
        "What objects were detected today?",
        "How many vehicles entered today?",
        "What about the blue truck?",
        "What happened near the main gate?",
        "Were there any people detected after midnight?",
        "Were there any high-priority alerts?",
        "Summarize today's monitoring activity.",
        "Which areas had the most activity?",
    ]
    qcols = st.columns(4)
    clicked_q = None
    for idx, sq in enumerate(sample_qs):
        if qcols[idx % 4].button(sq, key=f"sq_{idx}"):
            clicked_q = sq

    col_ctx, col_rst = st.columns([4, 1])
    with col_ctx:
        ctx_summary = (
            f"Active Follow-up Context -> Intent: `{agent.context.get('last_intent') or 'None'}` | "
            f"Object: `{agent.context.get('last_object_query') or 'None'}` | "
            f"Zone: `{agent.context.get('last_location') or 'None'}`"
        )
        st.caption(ctx_summary)
    with col_rst:
        if st.button("Reset Chat"):
            agent.reset_context()
            st.session_state["chat_messages"] = []
            st.rerun()

    for msg in st.session_state["chat_messages"]:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])
            if msg["role"] == "assistant" and msg.get("evidence"):
                with st.expander(f"Grounded DB Evidence ({len(msg['evidence'])} record(s))"):
                    st.json(msg["evidence"])

    user_input = st.chat_input("Ask about detections, entries, alerts, or follow-up questions...")
    prompt = clicked_q or user_input
    if prompt:
        st.session_state["chat_messages"].append({"role": "user", "content": prompt})
        resp = agent.ask(prompt)
        st.session_state["chat_messages"].append(
            {
                "role": "assistant",
                "content": resp.answer,
                "evidence": resp.evidence_records,
            }
        )
        st.rerun()


def render_video_summary(pipeline: DroneSecurityPipeline) -> None:
    render_page_banner(
        "Video Summarization & Event Timeline",
        "Automated one-sentence executive report and chronological incident reconstruction from stored records.",
    )
    summarizer = VideoSummarizer(pipeline.db)
    summary = summarizer.generate_summary()

    st.markdown(
        f'<div class="summary-callout"><strong>One-Sentence Summary:</strong><br/>{summary.one_sentence_summary}</div>',
        unsafe_allow_html=True,
    )

    k1, k2, k3, k4 = st.columns(4)
    with k1:
        render_kpi_card("Monitoring Period", f"{summary.total_frames} frames", summary.monitoring_period)
    with k2:
        render_kpi_card("Tracked Objects", len(summary.important_objects), "Unique cross-frame entities")
    with k3:
        render_kpi_card("Structured Events", summary.total_events, "Indexed observations")
    with k4:
        render_kpi_card("Security Alerts", summary.total_alerts, "Rule-triggered incidents")

    c1, c2 = st.columns(2)
    with c1:
        st.subheader("Key Activity Counts")
        if summary.key_activities:
            for item in summary.key_activities:
                st.write(f"- {item}")
        else:
            st.info("No activity counts available.")
    with c2:
        st.subheader("Export Summary Report")
        md_export = (
            f"# Drone Security Monitoring Summary\n\n"
            f"**Period:** {summary.monitoring_period}\n\n"
            f"**Executive Summary:** {summary.one_sentence_summary}\n\n"
            f"**Total Frames:** {summary.total_frames} | **Events:** {summary.total_events} | **Alerts:** {summary.total_alerts}\n"
        )
        st.download_button(
            "Download Markdown Summary",
            data=md_export,
            file_name="drone_monitoring_summary.md",
            mime="text/markdown",
        )
        json_export = json.dumps(
            {
                "one_sentence_summary": summary.one_sentence_summary,
                "monitoring_period": summary.monitoring_period,
                "total_frames": summary.total_frames,
                "total_events": summary.total_events,
                "total_alerts": summary.total_alerts,
                "timeline": summary.detailed_timeline,
            },
            indent=2,
        )
        st.download_button(
            "Download JSON Report",
            data=json_export,
            file_name="drone_monitoring_summary.json",
            mime="application/json",
        )

    st.subheader("Detailed Chronological Timeline")
    if summary.detailed_timeline:
        st.dataframe(pd.DataFrame(summary.detailed_timeline), width="stretch", hide_index=True)
    else:
        st.info("No timeline entries recorded yet.")


def render_settings(pipeline: DroneSecurityPipeline) -> None:
    render_page_banner(
        "System Settings & Configuration",
        "Configure deterministic Security Alert Engine thresholds, inspect VLM status, and manage database state.",
    )
    cfg = pipeline.alert_config
    with st.form("alert_settings_form"):
        c1, c2 = st.columns(2)
        with c1:
            loitering_sec = st.number_input(
                "Loitering Threshold (seconds)",
                min_value=0,
                max_value=3600,
                value=int(cfg.loitering_threshold_seconds),
                step=30,
            )
            night_start = st.number_input(
                "Night Window Start Hour (0–23)",
                min_value=0,
                max_value=23,
                value=int(cfg.night_start_hour),
            )
            night_end = st.number_input(
                "Night Window End Hour (0–23)",
                min_value=0,
                max_value=23,
                value=int(cfg.night_end_hour),
            )
        with c2:
            rep_entries = st.number_input(
                "Repeated Vehicle Entry Threshold",
                min_value=2,
                max_value=20,
                value=int(cfg.repeated_entry_threshold),
            )
            low_bat = st.slider(
                "Low Battery Warning Threshold (%)",
                min_value=5.0,
                max_value=50.0,
                value=float(cfg.low_battery_threshold),
                step=1.0,
            )
        submitted = st.form_submit_button("Save Alert Configuration", type="primary")
        if submitted:
            new_cfg = AlertConfig(
                loitering_threshold_seconds=int(loitering_sec),
                night_start_hour=int(night_start),
                night_end_hour=int(night_end),
                repeated_entry_threshold=int(rep_entries),
                low_battery_threshold=float(low_bat),
            )
            pipeline.update_alert_config(new_cfg)
            st.success("Alert thresholds saved and persisted to SQLite.")

    st.subheader("VLM & Storage Diagnostics")
    st.write(f"- **SQLite Database:** `{pipeline.settings.db_path}`")
    st.write(f"- **VLM Configured Model:** `{pipeline.vlm.model_name}` (mode: `{pipeline.vlm.mode}`)")
    st.write(f"- **VLM Loaded in Memory:** `{pipeline.vlm.is_vlm_loaded}`")
    if pipeline.vlm.load_error:
        st.caption(f"VLM Status Note: {pipeline.vlm.load_error}")

    st.subheader("Database Lifecycle Controls")
    b1, b2 = st.columns(2)
    if b1.button("Reseed Simulated Demonstration Dataset"):
        pipeline.run_simulated_demo(reset_existing=True, render_images=True)
        st.success("Database reseeded with fresh simulated scenario.")
        st.rerun()
    if b2.button("Clear All Database Records"):
        pipeline.db.reset_all_data()
        st.warning("All operational records cleared.")
        st.rerun()


def main() -> None:
    pipeline = get_pipeline()
    page_options = [
        "Overview Dashboard",
        "Drone Telemetry",
        "Video Analysis",
        "Frame Explorer",
        "Event History",
        "Security Alerts",
        "AI Security Analyst",
        "Video Summary",
        "System Settings",
    ]
    requested_page = st.query_params.get("page")
    default_idx = (
        page_options.index(requested_page)
        if requested_page in page_options
        else 0
    )
    with st.sidebar:
        st.markdown("## 🛡️ FlytBase Security")
        st.caption("Docked Drone Analyst Agent")
        page = st.radio("Navigation", page_options, index=default_idx)
        st.divider()
        m = pipeline.db.get_summary_metrics()
        st.metric("Frames Indexed", m["total_frames"])
        st.metric("Open Alerts", m["open_alerts"])
        st.caption(f"DB: `{pipeline.settings.db_path.name}`")

    pages = {
        "Overview Dashboard": render_overview,
        "Drone Telemetry": render_telemetry,
        "Video Analysis": render_video_analysis,
        "Frame Explorer": render_frame_explorer,
        "Event History": render_event_history,
        "Security Alerts": render_security_alerts,
        "AI Security Analyst": render_ai_analyst,
        "Video Summary": render_video_summary,
        "System Settings": render_settings,
    }
    pages[page](pipeline)


if __name__ == "__main__":
    main()
