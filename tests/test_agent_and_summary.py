"""Tests for AI Security Analyst Agent, follow-up context, and Video Summarization."""

from __future__ import annotations

from src.agent.analyst_agent import SecurityAnalystAgent
from src.agent.summarizer import VideoSummarizer
from src.pipeline import DroneSecurityPipeline


def test_ai_agent_database_grounded_answers(
    seeded_pipeline: DroneSecurityPipeline,
) -> None:
    agent = SecurityAnalystAgent(seeded_pipeline.db)

    r_obj = agent.ask("What objects were detected today?")
    assert "blue ford f150" in r_obj.answer.lower()
    assert "white delivery van" in r_obj.answer.lower()
    assert r_obj.evidence_count >= 3

    r_midnight = agent.ask("Were there any people detected after midnight?")
    assert "main gate" in r_midnight.answer.lower()
    assert "restricted zone" in r_midnight.answer.lower()

    r_high = agent.ask("Were there any high-priority alerts?")
    assert r_high.evidence_count >= 3
    assert "restricted" in r_high.answer.lower()

    r_missing = agent.ask("Did a purple helicopter land on the roof?")
    assert r_missing.evidence_count == 0
    assert "could not find" in r_missing.answer.lower()

    r_summary = agent.ask("Summarize today's monitoring activity.")
    assert "blue ford f150" in r_summary.answer.lower()
    assert r_summary.intent == "summary"

    r_areas = agent.ask("Which areas had the most activity?")
    assert "main gate" in r_areas.answer.lower()
    assert r_areas.intent == "zone_activity"

    r_gate = agent.ask("What happened near the main gate?")
    assert r_gate.evidence_count == 5
    assert r_gate.intent == "location_events"

    r_last = agent.ask("What was the last vehicle observed?")
    assert "white delivery van" in r_last.answer.lower()
    assert r_last.intent == "last_vehicle"

    r_susp = agent.ask("Show suspicious events.")
    assert r_susp.evidence_count >= 3
    assert r_susp.intent == "suspicious_events"


def test_followup_questions_preserve_context(
    seeded_pipeline: DroneSecurityPipeline,
) -> None:
    agent = SecurityAnalystAgent(seeded_pipeline.db)

    r1 = agent.ask("How many vehicles entered today?")
    assert "3" in r1.answer
    assert r1.intent == "vehicle_entries"

    r2 = agent.ask("What about the blue truck?")
    assert "2" in r2.answer
    assert "blue ford f150" in r2.answer.lower()
    assert r2.follow_up_context["last_object_query"] == "blue ford f150"

    r3 = agent.ask("Did it exit?")
    assert "08:25:00" in r3.answer


def test_video_summarization(seeded_pipeline: DroneSecurityPipeline) -> None:
    summarizer = VideoSummarizer(seeded_pipeline.db)
    summary = summarizer.generate_summary()

    assert summary.total_frames == 12
    assert summary.total_alerts == 5
    assert "blue ford f150 entered twice" in summary.one_sentence_summary.lower()
    assert "restricted zone" in summary.one_sentence_summary.lower()
    assert len(summary.detailed_timeline) == 17  # 12 events + 5 alerts
