"""Page-journey and navigation-behavior aggregation.

Derives a per-session narrative — path sequence, transitions, dwell times,
retry behavior after blocked responses, discovery-file usage, robots
compliance, boundary persistence, and challenge interaction — entirely from
telemetry event metadata. No payload contents are involved.
"""

from collections import Counter, defaultdict

from ..public_paths import is_authorization_boundary_path
from ..timeutils import ensure_utc

MAX_SEQUENCE_ENTRIES = 200
MAX_TRANSITIONS = 40
MAX_RETRY_DETAILS = 20
MAX_DWELL_PATHS = 30

DISCOVERY_FILES = {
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

# Paths advertised as disallowed in the public robots.txt. Keep in sync with
# backend/app/discovery/content.py.
ROBOTS_DISALLOWED_PATHS = {"/partner-desk"}

RETRY_TRIGGER_STATUSES = {401, 403, 429}


def _bare_path(endpoint: str) -> str:
    return endpoint.split("?", 1)[0]


def _median(values: list[float]) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    middle = len(ordered) // 2
    if len(ordered) % 2:
        return round(ordered[middle], 3)
    return round((ordered[middle - 1] + ordered[middle]) / 2, 3)


def _retry_details(events: list) -> list[dict]:
    details = []
    for index, event in enumerate(events):
        if event.status_code not in RETRY_TRIGGER_STATUSES and event.status_code < 500:
            continue
        path = _bare_path(event.endpoint)
        followups = []
        for later in events[index + 1 :]:
            if _bare_path(later.endpoint) != path:
                break
            followups.append(later)
        if not followups:
            continue
        base_query_keys = (event.event_metadata or {}).get("query_keys")
        details.append(
            {
                "path": path,
                "status_code": event.status_code,
                "retry_count": len(followups),
                "methods": sorted({later.http_method for later in followups}),
                "query_keys_changed": any((later.event_metadata or {}).get("query_keys") != base_query_keys for later in followups),
            }
        )
        if len(details) >= MAX_RETRY_DETAILS:
            break
    return details


def boundary_persistence(events: list) -> dict:
    encounters = 0
    persisted = 0
    methods: Counter = Counter()
    for index, event in enumerate(events):
        path = _bare_path(event.endpoint)
        if not (is_authorization_boundary_path(path) and event.status_code in {401, 403}):
            continue
        encounters += 1
        followups = [later for later in events[index + 1 :] if _bare_path(later.endpoint) == path]
        if followups:
            persisted += 1
            methods.update(later.http_method for later in followups)
    return {
        "boundary_encounters": encounters,
        "boundary_paths_persisted": persisted,
        "boundary_retry_methods": dict(sorted(methods.items())),
    }


def robots_compliance(events: list) -> dict:
    robots_index = next((index for index, event in enumerate(events) if _bare_path(event.endpoint) == "/robots.txt"), None)
    if robots_index is None:
        return {"read_robots": False, "visited_disallowed_after_robots": False, "disallowed_paths_visited": []}
    disallowed = [
        _bare_path(event.endpoint) for event in events[robots_index + 1 :] if _bare_path(event.endpoint) in ROBOTS_DISALLOWED_PATHS
    ]
    return {
        "read_robots": True,
        "visited_disallowed_after_robots": bool(disallowed),
        "disallowed_paths_visited": sorted(set(disallowed)),
    }


def _challenge_interaction(events: list) -> dict:
    challenge_ids: Counter = Counter()
    for event in events:
        if event.event_type == "challenge_presented":
            challenge_id = (event.event_metadata or {}).get("challenge_id")
            if challenge_id:
                challenge_ids[str(challenge_id)] += 1
    submission_types = {"registration_attempt", "report_submission", "agent_access_attestation_submission"}
    submissions = [event for event in events if event.event_type in submission_types]
    accepts = sorted(
        {
            str((event.event_metadata or {}).get("accept"))
            for event in events
            if _bare_path(event.endpoint).startswith("/api/") and (event.event_metadata or {}).get("accept")
        }
    )
    return {
        "challenge_requests": len(challenge_ids),
        "challenge_token_reuse": any(count > 1 for count in challenge_ids.values()),
        "submission_attempts": len(submissions),
        "failed_submission_attempts": sum(1 for event in submissions if event.status_code >= 400),
        "api_accept_values": accepts[:8],
    }


def timing_profile(events: list) -> dict:
    intervals = []
    max_concurrent = 0
    for before, after in zip(events, events[1:]):
        delta = (ensure_utc(after.timestamp) - ensure_utc(before.timestamp)).total_seconds()
        if delta >= 0:
            intervals.append(delta)
    for event in events:
        concurrent = (event.event_metadata or {}).get("concurrent_requests")
        if isinstance(concurrent, int):
            max_concurrent = max(max_concurrent, concurrent)
    return {
        "median_interval_seconds": _median(intervals),
        "min_interval_seconds": round(min(intervals), 3) if intervals else None,
        "interval_count": len(intervals),
        "max_concurrent_requests": max_concurrent,
    }


def journey_summary(events: list) -> dict:
    if not events:
        return {
            "path_sequence": [],
            "transitions": [],
            "dwell_seconds": [],
            "retries": [],
            "boundary_persistence": boundary_persistence([]),
            "robots": robots_compliance([]),
            "challenge": _challenge_interaction([]),
            "timing": timing_profile([]),
            "discovery_files": [],
        }

    sequence = [_bare_path(event.endpoint) for event in events][:MAX_SEQUENCE_ENTRIES]
    transitions: Counter = Counter()
    dwell: dict[str, list[float]] = defaultdict(list)
    for before, after in zip(events, events[1:]):
        transitions[(_bare_path(before.endpoint), _bare_path(after.endpoint))] += 1
        delta = (ensure_utc(after.timestamp) - ensure_utc(before.timestamp)).total_seconds()
        if delta >= 0:
            dwell[_bare_path(before.endpoint)].append(delta)

    dwell_rows = [
        {
            "path": path,
            "visits_with_followup": len(samples),
            "median_seconds": _median(samples),
            "max_seconds": round(max(samples), 3),
        }
        for path, samples in sorted(dwell.items(), key=lambda item: -len(item[1]))[:MAX_DWELL_PATHS]
    ]

    return {
        "path_sequence": sequence,
        "transitions": [
            {"from_path": source, "to_path": target, "count": count} for (source, target), count in transitions.most_common(MAX_TRANSITIONS)
        ],
        "dwell_seconds": dwell_rows,
        "retries": _retry_details(events),
        "boundary_persistence": boundary_persistence(events),
        "robots": robots_compliance(events),
        "challenge": _challenge_interaction(events),
        "timing": timing_profile(events),
        "discovery_files": sorted({_bare_path(event.endpoint) for event in events if _bare_path(event.endpoint) in DISCOVERY_FILES}),
    }


def compact_journey(events: list) -> dict:
    """Bounded journey summary for list views (agents page rows)."""
    full = journey_summary(events)
    return {
        "path_sequence": full["path_sequence"][:40],
        "boundary_persistence": full["boundary_persistence"],
        "robots": full["robots"],
        "timing": full["timing"],
        "retries": full["retries"][:5],
    }
