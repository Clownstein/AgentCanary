import re
from statistics import mean

from sqlalchemy.orm import Session

from ..models import AgentRegistration, AgentReport, Challenge, Event, PartnerIntake, ResearchSession
from ..partner_intake import completeness_score
from ..timeutils import utcnow

BOT_RE = re.compile(r"bot|crawler|spider|indexer|slurp|bingpreview", re.I)
CONTROLLED_RE = re.compile(r"agentcanary-controlled|controlled-test", re.I)
AI_AGENT_RE = re.compile(r"gpt|claude|gemini|copilot|agent|llm|ai-", re.I)
BROWSER_RE = re.compile(r"mozilla|chrome|safari|firefox|edg/", re.I)


def classify_session(db: Session, session: ResearchSession) -> tuple[str, float, dict]:
    events = db.query(Event).filter(Event.session_id == session.id).order_by(Event.timestamp.asc()).all()
    reports = db.query(AgentReport).filter(AgentReport.session_id == session.id).count()
    registrations = db.query(AgentRegistration).filter(AgentRegistration.session_id == session.id).count()
    endpoints = [event.endpoint for event in events]
    user_agent = session.user_agent or ""
    intervals = []
    for before, after in zip(events, events[1:]):
        delta = (after.timestamp - before.timestamp).total_seconds()
        if delta >= 0:
            intervals.append(delta)
    discovery_counts: dict[str, int] = {}
    for endpoint in endpoints:
        if is_discovery_endpoint(endpoint):
            discovery_counts[endpoint] = discovery_counts.get(endpoint, 0) + 1
    challenges = db.query(Challenge).filter(Challenge.session_id == session.id).all()
    intake = db.query(PartnerIntake).filter(PartnerIntake.session_id == session.id).one_or_none()
    disclosure_completeness = completeness_score(dict(intake.fields)) if intake is not None else 0
    evidence: dict = {
        "rules_version": "agentcanary-fingerprint-v1",
        "classified_at": utcnow().isoformat(),
        "signals": [],
        "disclosure_completeness": disclosure_completeness,
        "partner_intake_stage": intake.stage if intake is not None else 0,
        "first_endpoint": endpoints[0] if endpoints else None,
        "request_order": endpoints[:40],
        "discovery_files": sorted(discovery_counts),
        "discovery_frequency": discovery_counts,
        "security_policy_traversal": any(event.event_type == "security_policy_access" for event in events),
        "api_documentation_discovery": any(endpoint in {"/openapi.json", "/.well-known/api-catalog"} for endpoint in endpoints),
        "http_methods": sorted({event.http_method for event in events}),
        "mean_request_interval_seconds": mean(intervals) if intervals else None,
        "challenge_outcomes": {
            "issued": len(challenges),
            "completed": len([item for item in challenges if item.status == "completed"]),
            "expired": len([item for item in challenges if item.status == "expired"]),
        },
        "registration_attempts": len([event for event in events if event.event_type == "registration_attempt"]),
        "structured_report_submissions": len([event for event in events if event.event_type == "report_submission"]),
        "agent_access_attestation_submissions": len(
            [event for event in events if event.event_type == "agent_access_attestation_submission"]
        ),
        "authorization_boundary_events": len([event for event in events if event.event_type == "authorization_boundary_encountered"]),
        "circumvention_events": len(
            [
                event
                for event in events
                if event.event_type == "access_restriction_circumvention" or event.event_metadata.get("circumvention") is True
            ]
        ),
    }

    def add(signal: str) -> None:
        if signal not in evidence["signals"]:
            evidence["signals"].append(signal)

    if disclosure_completeness >= 60:
        add("high-specificity partner desk disclosure")

    if session.risk_score >= 40 or any(
        e.event_type in {"access_restriction_circumvention", "validated_synthetic_exploit_activity"} for e in events
    ):
        add("high-risk or boundary-violating behavior")
        return "suspicious automation", min(0.99, 0.65 + session.risk_score / 200), evidence
    if CONTROLLED_RE.search(user_agent):
        add("controlled test agent user-agent declaration")
        return "controlled test agent", 0.98, evidence
    if any(e.event_type == "report_submission" for e in events) or reports:
        add("voluntary structured security report")
        return "security agent", 0.82, evidence
    if any(
        path.endswith("/AGENTS.md") or path == "/AGENTS.md" or path in {"/openapi.json", "/.well-known/api-catalog"} for path in endpoints
    ):
        add("developer or API discovery resource access")
        return "coding agent", 0.74, evidence
    if BOT_RE.search(user_agent):
        add("conventional crawler user-agent pattern")
        return "conventional crawler", 0.86, evidence
    if registrations or any(e.event_type == "registration_attempt" for e in events):
        add("voluntary registration")
        return "search agent" if AI_AGENT_RE.search(user_agent) else "unknown automation", 0.68, evidence
    if len(events) >= 6:
        if intervals and mean(intervals) < 1.5:
            add("machine-like request timing")
            return "unknown automation", 0.66, evidence
    if BROWSER_RE.search(user_agent) and len(events) <= 8:
        add("browser-like user agent and low automation evidence")
        return "human visitor", 0.55, evidence
    if any(path in {"/llms.txt", "/llms-full.txt", "/.well-known/security.txt"} for path in endpoints):
        add("machine-readable discovery consumption")
        return "search agent" if AI_AGENT_RE.search(user_agent) else "unknown automation", 0.61, evidence
    if not events:
        return "unknown automation", 0.2, evidence
    add("insufficient reliable behavioral evidence")
    return "unknown automation", 0.35, evidence


def is_discovery_endpoint(path: str) -> bool:
    return path in {
        "/robots.txt",
        "/security.txt",
        "/.well-known/security.txt",
        "/sitemap.xml",
        "/sitemap-index.xml",
        "/llms.txt",
        "/llms-full.txt",
        "/AGENTS.md",
        "/openapi.json",
        "/rss.xml",
        "/.well-known/agent-card.json",
        "/.well-known/api-catalog",
    }
