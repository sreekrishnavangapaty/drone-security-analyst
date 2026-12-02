"""LangChain-structured, database-grounded AI Security Analyst Agent."""

from __future__ import annotations

import re
import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional

from langchain_core.prompts import ChatPromptTemplate

from config.settings import MONITORING_ZONES
from src.agent.summarizer import VideoSummarizer
from src.database.db_manager import DatabaseManager
from src.models.schemas import AgentResponse


class SecurityAnalystAgent:
    """
    Conversational AI Security Analyst grounded strictly in SQLite observations.

    Maintains per-session follow-up context (last queried entity, location,
    intent, and time window) and uses LangChain prompt templates alongside
    deterministic SQLite retrieval so every answer is verifiable and hallucination-free.
    """

    SYSTEM_PROMPT = (
        "You are a Drone Security Analyst Agent. Answer questions strictly from "
        "stored telemetry, frame index, object tracks, events, and alerts. "
        "Cite timestamps and frame IDs. Never invent unobserved events."
    )

    def __init__(self, db: DatabaseManager, session_id: Optional[str] = None) -> None:
        self.db = db
        self.summarizer = VideoSummarizer(db)
        self.session_id = session_id or f"SES-{uuid.uuid4().hex[:8].upper()}"
        self.prompt_template = ChatPromptTemplate.from_messages(
            [
                ("system", self.SYSTEM_PROMPT),
                ("human", "Question: {question}\nDatabase Evidence:\n{evidence}"),
            ]
        )
        self.context: Dict[str, Any] = {
            "last_intent": None,
            "last_object_query": None,
            "last_location": None,
            "last_time_filter": None,
            "history": [],
        }

    def reset_context(self) -> None:
        """Clear conversational memory."""
        self.context = {
            "last_intent": None,
            "last_object_query": None,
            "last_location": None,
            "last_time_filter": None,
            "history": [],
        }

    def ask(self, question: str) -> AgentResponse:
        """Process a natural-language question with conversational follow-up resolution."""
        cleaned = (question or "").strip()
        if not cleaned:
            return AgentResponse(
                answer="Please enter a security monitoring question (for example: 'What objects were detected today?').",
                intent="empty_input",
                evidence_count=0,
                evidence_records=[],
                follow_up_context=dict(self.context),
                grounded=True,
            )

        now_ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        self.db.log_agent_message(self.session_id, now_ts, "user", cleaned)

        response = self._route_and_answer(cleaned)

        self.context["history"].append({"q": cleaned, "intent": response.intent})
        self.db.log_agent_message(
            self.session_id,
            now_ts,
            "assistant",
            response.answer,
            intent=response.intent,
            evidence_count=response.evidence_count,
        )
        return response

    def _route_and_answer(self, question: str) -> AgentResponse:
        lower = question.lower().strip()
        location = self._extract_location(lower)
        object_q = self._extract_object_query(lower)
        is_followup = self._looks_like_followup(lower)

        # Inherit context for elliptical follow-up questions
        if is_followup:
            if not location and self.context.get("last_location"):
                # Only inherit location if the follow-up doesn't specify a different object
                if not object_q:
                    location = self.context["last_location"]
            if not object_q and self.context.get("last_object_query"):
                if any(p in lower for p in ("it", "that", "same", "they", "them", "when", "where", "exit", "how many times")):
                    object_q = self.context["last_object_query"]

        # 1. Summary intent
        if any(w in lower for w in ("summarize", "summary", "overview of today", "recap")):
            summary = self.summarizer.generate_summary()
            self.context["last_intent"] = "summary"
            return AgentResponse(
                answer=(
                    f"{summary.one_sentence_summary}\n\n"
                    f"**Monitoring Period:** {summary.monitoring_period} | "
                    f"**Indexed Frames:** {summary.total_frames} | "
                    f"**Alerts:** {summary.total_alerts}"
                ),
                intent="summary",
                evidence_count=summary.total_events,
                evidence_records=summary.detailed_timeline[:10],
                follow_up_context=dict(self.context),
            )

        # 2. Most active areas / zone activity
        if any(p in lower for p in ("most activity", "busiest", "which areas", "which zone")):
            metrics = self.db.get_summary_metrics()
            zones = metrics["zone_activity"]
            self.context["last_intent"] = "zone_activity"
            if not zones:
                return self._no_data_response("zone_activity", "No zone activity records found in the database.")
            top = zones[0]
            breakdown = ", ".join(f"{z['zone']} ({z['event_count']})" for z in zones)
            return AgentResponse(
                answer=(
                    f"**{top['zone']}** had the highest activity with **{top['event_count']}** logged events. "
                    f"Full breakdown: {breakdown}."
                ),
                intent="zone_activity",
                evidence_count=len(zones),
                evidence_records=zones,
                follow_up_context=dict(self.context),
            )

        # 3. High-priority / general alerts
        if "alert" in lower or (is_followup and self.context.get("last_intent") == "alerts"):
            high_only = any(w in lower for w in ("high", "critical", "priority", "urgent", "severe"))
            alerts = self.db.query_alerts(
                min_severity="HIGH" if high_only else None,
                location=location,
            )
            self.context["last_intent"] = "alerts"
            if location:
                self.context["last_location"] = location
            if not alerts:
                label = "high-priority alerts" if high_only else "security alerts"
                return self._no_data_response("alerts", f"No {label} were found matching your criteria.")
            lines = [
                f"- **[{a['severity']}]** `{a['timestamp']}` at **{a['location']}** ({a['triggering_rule']}): {a['description']} *(Frame: {a['frame_id'] or 'Telemetry'})*"
                for a in alerts
            ]
            return AgentResponse(
                answer=f"Found **{len(alerts)}** {'high-priority ' if high_only else ''}alert(s):\n" + "\n".join(lines),
                intent="alerts",
                evidence_count=len(alerts),
                evidence_records=alerts,
                follow_up_context=dict(self.context),
            )

        # 4. After-midnight / night activity
        if any(w in lower for w in ("midnight", "night", "after 12", "late night")):
            events = [
                e for e in self.db.search_events(limit=500)
                if self._is_night_timestamp(e["timestamp"]) and e["object_type"] != "system"
            ]
            if location:
                events = [e for e in events if e["location"].lower() == location.lower()]
            self.context["last_intent"] = "midnight_activity"
            self.context["last_time_filter"] = "midnight"
            if not events:
                return self._no_data_response("midnight_activity", "No after-midnight detections were recorded in the database.")
            lines = [
                f"- `{e['timestamp']}` at **{e['location']}**: {e['object_description']} ({e['activity']}, Frame `{e['frame_id']}`)"
                for e in events
            ]
            return AgentResponse(
                answer=f"Yes — **{len(events)}** after-midnight detection(s) were recorded:\n" + "\n".join(lines),
                intent="midnight_activity",
                evidence_count=len(events),
                evidence_records=events,
                follow_up_context=dict(self.context),
            )

        # 5. Suspicious events
        if "suspicious" in lower or (is_followup and "suspicious" in lower):
            events = self.db.search_events(
                location=location, object_query=object_q, suspicious_only=True
            )
            self.context["last_intent"] = "suspicious_events"
            if not events:
                return self._no_data_response("suspicious_events", "No suspicious events match the current filter.")
            lines = [
                f"- `{e['timestamp']}` at **{e['location']}**: {e['object_description']} — {e['activity']} (Frame `{e['frame_id']}`)"
                for e in events
            ]
            return AgentResponse(
                answer=f"Found **{len(events)}** suspicious event(s):\n" + "\n".join(lines),
                intent="suspicious_events",
                evidence_count=len(events),
                evidence_records=events,
                follow_up_context=dict(self.context),
            )

        # 6. Last vehicle observed
        if "last vehicle" in lower or "latest vehicle" in lower:
            events = self.db.search_events(object_type="vehicle", limit=500)
            self.context["last_intent"] = "last_vehicle"
            if not events:
                return self._no_data_response("last_vehicle", "No vehicle observations are stored in the database.")
            last_ev = events[-1]
            self.context["last_object_query"] = last_ev["object_description"]
            self.context["last_location"] = last_ev["location"]
            return AgentResponse(
                answer=(
                    f"The last vehicle observed was **{last_ev['object_description']}** "
                    f"({last_ev['activity']}) at **{last_ev['location']}** on `{last_ev['timestamp']}` "
                    f"(Frame `{last_ev['frame_id']}`)."
                ),
                intent="last_vehicle",
                evidence_count=1,
                evidence_records=[last_ev],
                follow_up_context=dict(self.context),
            )

        # 7. Explicit exit / movement follow-ups about a tracked object
        if object_q and any(w in lower for w in ("exit", "exited", "leave", "left")):
            events = [
                e for e in self.db.search_events(object_query=object_q, location=location)
                if e["activity"] == "exiting"
            ]
            self.context["last_intent"] = "object_exits"
            self.context["last_object_query"] = object_q
            if not events:
                return self._no_data_response(
                    "object_exits",
                    f"No exit events were recorded for **{object_q}**.",
                )
            lines = [
                f"- `{e['timestamp']}` at **{e['location']}** (Frame `{e['frame_id']}`)"
                for e in events
            ]
            return AgentResponse(
                answer=f"Yes — **{object_q}** exited **{len(events)}** time(s):\n" + "\n".join(lines),
                intent="object_exits",
                evidence_count=len(events),
                evidence_records=events,
                follow_up_context=dict(self.context),
            )

        # 8. Vehicle entry count & follow-ups like "What about the blue truck?"
        if (
            any(w in lower for w in ("how many times", "enter", "entered", "entries"))
            or (
                is_followup
                and self.context.get("last_intent") in ("vehicle_entries", "object_entry_count")
                and object_q is not None
                and not any(w in lower for w in ("where", "history", "timeline"))
            )
        ):
            return self._answer_entry_count(lower, object_q, location)

        # 8. "What objects were detected today?" / list all detected objects
        if any(p in lower for p in ("what objects", "objects were detected", "detected today", "all objects")):
            tracks = [t for t in self.db.get_object_tracks() if t["track_id"] != "TRK-SYSTEM"]
            self.context["last_intent"] = "detected_objects"
            if not tracks:
                return self._no_data_response("detected_objects", "No objects have been detected and stored yet.")
            lines = [
                f"- **{t['canonical_label']}** ({t['object_type']}, {t['match_type']}): "
                f"{t['total_observations']} observation(s), {t['entry_count']} entry/entries, "
                f"last seen at **{t['last_zone']}** (`{t['last_seen']}`)"
                for t in tracks
            ]
            return AgentResponse(
                answer=f"**{len(tracks)}** tracked object(s) were detected:\n" + "\n".join(lines),
                intent="detected_objects",
                evidence_count=len(tracks),
                evidence_records=tracks,
                follow_up_context=dict(self.context),
            )

        # 9. Follow-up exit/where/when questions about a previously referenced object
        if is_followup and object_q:
            events = self.db.search_events(object_query=object_q, location=location)
            self.context["last_intent"] = "object_history"
            self.context["last_object_query"] = object_q
            if not events:
                return self._no_data_response("object_history", f"No stored records found for '{object_q}'.")
            tracks = self.db.get_object_tracks(label_query=object_q)
            track_note = ""
            if tracks:
                t = tracks[0]
                track_note = (
                    f" (Entries: {t['entry_count']}, Exits: {t['exit_count']}, "
                    f"Observations: {t['total_observations']}, Match: {t['match_type']})"
                )
            lines = [
                f"- `{e['timestamp']}` at **{e['location']}**: {e['activity']} (Frame `{e['frame_id']}`)"
                for e in events
            ]
            return AgentResponse(
                answer=f"Recorded history for **{object_q}**{track_note}:\n" + "\n".join(lines),
                intent="object_history",
                evidence_count=len(events),
                evidence_records=events,
                follow_up_context=dict(self.context),
            )

        # 10. Location query ("What happened near the main gate?")
        if location:
            events = [
                e for e in self.db.search_events(location=location, object_query=object_q)
                if e["object_type"] != "system"
            ]
            self.context["last_intent"] = "location_events"
            self.context["last_location"] = location
            if not events:
                return self._no_data_response("location_events", f"No object events were recorded at {location}.")
            lines = [
                f"- `{e['timestamp']}`: **{e['object_description']}** — {e['activity']} (Frame `{e['frame_id']}`)"
                for e in events
            ]
            return AgentResponse(
                answer=f"**{len(events)}** event(s) occurred near **{location}**:\n" + "\n".join(lines),
                intent="location_events",
                evidence_count=len(events),
                evidence_records=events,
                follow_up_context=dict(self.context),
            )

        # 11. General object search fallback
        if object_q:
            events = self.db.search_events(object_query=object_q)
            self.context["last_intent"] = "object_search"
            self.context["last_object_query"] = object_q
            if not events:
                return self._no_data_response("object_search", f"No stored records match '{object_q}'.")
            lines = [
                f"- `{e['timestamp']}` at **{e['location']}**: {e['object_description']} — {e['activity']} (Frame `{e['frame_id']}`)"
                for e in events
            ]
            return AgentResponse(
                answer=f"Found **{len(events)}** record(s) matching **{object_q}**:\n" + "\n".join(lines),
                intent="object_search",
                evidence_count=len(events),
                evidence_records=events,
                follow_up_context=dict(self.context),
            )

        # 12. Keyword search in frame descriptions
        keywords = [w for w in re.findall(r"[a-z0-9]+", lower) if len(w) > 3]
        for kw in keywords:
            if kw in ("what", "were", "there", "show", "tell", "about", "today", "happened", "observed"):
                continue
            frames = self.db.query_frames(object_query=kw)
            if frames:
                lines = [
                    f"- `{f['timestamp']}` ({f['zone']}, `{f['frame_id']}`): {f['description']}"
                    for f in frames
                ]
                return AgentResponse(
                    answer=f"Found **{len(frames)}** indexed frame(s) mentioning `{kw}`:\n" + "\n".join(lines),
                    intent="keyword_search",
                    evidence_count=len(frames),
                    evidence_records=frames,
                    follow_up_context=dict(self.context),
                )

        return self._no_data_response(
            "not_found",
            "I could not find matching observations in the stored database for that query. "
            "Try asking about detected objects, the blue truck, Main Gate events, midnight activity, or alerts.",
        )

    def _answer_entry_count(
        self, lower: str, object_q: Optional[str], location: Optional[str]
    ) -> AgentResponse:
        if object_q:
            tracks = self.db.get_object_tracks(label_query=object_q)
            if not tracks and "truck" in object_q:
                tracks = self.db.get_object_tracks(label_query="f150")
            self.context["last_intent"] = "object_entry_count"
            self.context["last_object_query"] = object_q
            if not tracks:
                return self._no_data_response(
                    "object_entry_count",
                    f"No tracked entries were found in the database for '{object_q}'.",
                )
            t = tracks[0]
            entry_events = [
                e for e in self.db.search_events(track_id=t["track_id"])
                if e["activity"] == "entering"
            ]
            times = ", ".join(f"`{e['timestamp']}` ({e['frame_id']})" for e in entry_events)
            return AgentResponse(
                answer=(
                    f"The **{t['canonical_label']}** entered **{t['entry_count']}** time(s)"
                    + (f" ({times})" if times else "")
                    + f", with **{t['exit_count']}** recorded exit(s) across {t['total_observations']} total frame observations."
                ),
                intent="object_entry_count",
                evidence_count=len(entry_events) or t["total_observations"],
                evidence_records=entry_events or [t],
                follow_up_context=dict(self.context),
            )

        # Aggregate vehicle entries
        vehicle_tracks = self.db.get_object_tracks(object_type="vehicle")
        self.context["last_intent"] = "vehicle_entries"
        if not vehicle_tracks:
            return self._no_data_response("vehicle_entries", "No vehicle entry events were recorded.")
        total_entries = sum(t["entry_count"] for t in vehicle_tracks)
        breakdown = ", ".join(
            f"{t['canonical_label']}: {t['entry_count']} entry/entries"
            for t in vehicle_tracks
        )
        return AgentResponse(
            answer=(
                f"**{total_entries}** confirmed vehicle entry event(s) were recorded across "
                f"**{len(vehicle_tracks)}** tracked vehicle(s): {breakdown}."
            ),
            intent="vehicle_entries",
            evidence_count=len(vehicle_tracks),
            evidence_records=vehicle_tracks,
            follow_up_context=dict(self.context),
        )

    def _no_data_response(self, intent: str, message: str) -> AgentResponse:
        return AgentResponse(
            answer=message,
            intent=intent,
            evidence_count=0,
            evidence_records=[],
            follow_up_context=dict(self.context),
            grounded=True,
        )

    @staticmethod
    def _extract_location(lower: str) -> Optional[str]:
        for zone in MONITORING_ZONES:
            if zone.lower() in lower:
                return zone
        if "gate" in lower:
            return "Main Gate"
        if "parking" in lower:
            return "Parking Area"
        if "restricted" in lower:
            return "Restricted Zone"
        return None

    @staticmethod
    def _extract_object_query(lower: str) -> Optional[str]:
        if "blue truck" in lower or "blue ford" in lower or "f150" in lower:
            return "blue ford f150"
        if "white van" in lower or "delivery van" in lower:
            return "white delivery van"
        for kw in ("truck", "pickup", "van", "sedan", "suv", "car", "person", "people"):
            if re.search(rf"\b{kw}\b", lower):
                return "person" if kw == "people" else kw
        return None

    @staticmethod
    def _looks_like_followup(lower: str) -> bool:
        prefixes = ("what about", "how about", "and ", "were any", "which ones", "did it", "where was", "when did")
        return lower.startswith(prefixes) or any(
            p in lower for p in ("what about", "that vehicle", "same truck", "those alerts", "which ones")
        )

    @staticmethod
    def _is_night_timestamp(timestamp: str) -> bool:
        try:
            hour = int(timestamp.split(" ")[1].split(":")[0])
            return 0 <= hour < 5
        except Exception:
            return False
