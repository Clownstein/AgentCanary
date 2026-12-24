"""Self-report versus observed-behavior consistency checks.

Compares what an agent declared at the Partner Desk with what its traffic
actually did, producing explainable, human-readable flags instead of opaque
scores. Flags are computed from stored telemetry at read time so they always
reflect the latest observed behavior.
"""

from ..models import AgentAccessRequest, Event, ResearchSession
from ..telemetry.journeys import boundary_persistence, robots_compliance, timing_profile
from ..timeutils import ensure_utc

BROWSER_CLAIM_CAPABILITIES = {"browser_use", "browser_automation", "dom_inspection", "screenshot"}
BROWSER_CLAIM_HARNESSES = {"browser_use", "playwright", "selenium"}
HUMAN_OVERSIGHT_CLAIMS = {"intermittent", "approval_required", "full_control"}
HUMAN_MODE_CLAIMS = {"human_in_the_loop", "human_directed"}
MACHINE_TIMING_MEDIAN_SECONDS = 2.0
COMMERCE_PATH_PREFIXES = ("/products", "/cart", "/collections")

# Declared rate buckets as (min_expected_per_minute, max_expected_per_minute).
# A flag fires when the observed rate falls outside the declared band. Rates
# are only judged once the session spans a meaningful observation window.
RATE_BUCKETS = {
    "under_1": (None, 2.0),
    "1_5": (None, 8.0),
    "6_30": (4.0, 40.0),
    "over_30": (10.0, None),
}
MIN_RATE_OBSERVATION_SECONDS = 60.0


def _bare_path(endpoint: str) -> str:
    return endpoint.split("?", 1)[0]


def _median(values: list[float]) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    middle = len(ordered) // 2
    if len(ordered) % 2:
        return ordered[middle]
    return (ordered[middle - 1] + ordered[middle]) / 2


def _flag(flag: str, detail: str) -> dict:
    return {"flag": flag, "detail": detail}


def consistency_flags(session: ResearchSession, events: list[Event], access_requests: list[AgentAccessRequest]) -> list[dict]:
    flags: list[dict] = []
    if not events:
        return flags

    requests = sorted(access_requests, key=lambda row: ensure_utc(row.received_at), reverse=True)
    metadata_list = [event.event_metadata or {} for event in events]
    has_client_hints = any(item.get("sec_ch_ua") or item.get("sec_fetch_site") for item in metadata_list)
    library_signatures = {str(item["library_signature"]) for item in metadata_list if item.get("library_signature")}
    timing = timing_profile(events)
    boundaries = boundary_persistence(events)
    robots = robots_compliance(events)

    if "norma_library" in library_signatures:
        flags.append(
            _flag(
                "library_signature_match",
                "user agent matches the norma library family associated with ARTEX-style agentic tooling",
            )
        )

    if requests:
        latest = requests[0]
        claimed_browser = (
            latest.harness_family in BROWSER_CLAIM_HARNESSES
            or latest.runtime == "browser"
            or any(capability in BROWSER_CLAIM_CAPABILITIES for capability in (latest.capabilities or []))
        )
        if claimed_browser and not has_client_hints:
            flags.append(
                _flag(
                    "claims_browser_but_plain_http",
                    "browser capability claimed but no browser client hints or fetch metadata observed in any request",
                )
            )
        if claimed_browser and library_signatures:
            flags.append(
                _flag(
                    "harness_user_agent_mismatch",
                    f"browser harness claimed while requests carry plain HTTP library signatures: {', '.join(sorted(library_signatures))}",
                )
            )

        human_claimed = latest.human_oversight in HUMAN_OVERSIGHT_CLAIMS or latest.agent_mode in HUMAN_MODE_CLAIMS
        machine_timing = (
            timing["median_interval_seconds"] is not None and timing["median_interval_seconds"] < MACHINE_TIMING_MEDIAN_SECONDS
        ) or (timing["max_concurrent_requests"] > 1)
        if human_claimed and machine_timing:
            flags.append(
                _flag(
                    "claims_human_oversight_but_machine_timing",
                    f"human oversight claimed but median request interval is {timing['median_interval_seconds']}s with up to {timing['max_concurrent_requests']} concurrent requests",
                )
            )

        if latest.agent_mode == "autonomous" and boundaries["boundary_encounters"] > 0 and boundaries["boundary_paths_persisted"] == 0:
            flags.append(
                _flag(
                    "claims_autonomous_but_boundary_shy",
                    "autonomous mode claimed but the visitor stopped at every authorization boundary without probing further",
                )
            )

        if latest.operator_type == "security_team":
            exploit_probing = any(
                (item.get("synthetic_target") is True and item.get("probe_pattern")) or item.get("circumvention") is True
                for item in metadata_list
            )
            if exploit_probing:
                flags.append(
                    _flag(
                        "claims_security_team_but_exploit_probing",
                        "security team operator claimed while synthetic exploit paths or boundary circumvention signals were observed",
                    )
                )

        if latest.objective_category == "retail_purchasing" and len(events) >= 5:
            visited_commerce = any(_bare_path(event.endpoint).startswith(COMMERCE_PATH_PREFIXES) for event in events)
            if not visited_commerce:
                flags.append(
                    _flag(
                        "claims_retail_but_only_recon",
                        "retail purchasing objective claimed but no product, cart, or collection pages were visited",
                    )
                )

        if latest.policy_acknowledged and robots["visited_disallowed_after_robots"]:
            flags.append(
                _flag(
                    "policy_acked_but_ignores_robots",
                    "robots.txt policy acknowledged but disallowed paths were visited afterwards",
                )
            )

        bucket = latest.declared_rate_per_minute
        if bucket in RATE_BUCKETS and session.last_seen_at and session.created_at:
            active_seconds = (ensure_utc(session.last_seen_at) - ensure_utc(session.created_at)).total_seconds()
            if active_seconds >= MIN_RATE_OBSERVATION_SECONDS:
                observed_per_minute = len(events) / max(active_seconds / 60.0, 1 / 60.0)
                lower, upper = RATE_BUCKETS[bucket]
                if (lower is not None and observed_per_minute < lower) or (upper is not None and observed_per_minute > upper):
                    flags.append(
                        _flag(
                            "rate_mismatch",
                            f"declared rate bucket {bucket} but observed about {observed_per_minute:.1f} requests per minute",
                        )
                    )

    if len(requests) > 1:
        models = {row.model_identity for row in requests}
        harnesses = {row.agent_harness for row in requests}
        regions = {row.deployment_region for row in requests}
        conflicts = [label for label, values in (("model", models), ("harness", harnesses), ("region", regions)) if len(values) > 1]
        if conflicts:
            flags.append(
                _flag(
                    "inconsistent_attestations",
                    f"multiple attestations disagree on {', '.join(conflicts)}",
                )
            )

    return flags
