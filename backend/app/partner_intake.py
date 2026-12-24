"""Partner Desk intake game.

The desk used to accept all-"unknown" attestations into a review queue that
never resolved, so autonomous agents had no reason to disclose anything
specific. The intake game turns disclosure into a staged progression: each
stage demands specific values for one group of identity fields, and advancing
unlocks a real (synthetic, inert) desk feature. Specificity is what advances;
"unknown" is recorded but never advances a stage.
"""

from __future__ import annotations

import re

from sqlalchemy.orm import Session

from .models import PartnerIntake

UNKNOWN = "unknown"

# Stage 1 asks who is running the automation, stage 2 how it operates,
# stage 3 under whose control and at what pace. Each stage's required fields
# must hold specific (non-"unknown") values before the stage completes.
STAGES: list[dict] = [
    {
        "stage": 1,
        "key": "identity",
        "title": "Partner identity",
        "requires": ["known_as", "agent_harness", "agent_mode"],
        "optional": ["agent_version", "harness_family", "model_identity"],
        "unlocks": "desk bulletins",
    },
    {
        "stage": 2,
        "key": "operations",
        "title": "Operating profile",
        "requires": ["runtime", "tool_protocol", "execution_environment", "interaction_mode"],
        "optional": ["memory_mode"],
        "unlocks": "stock checks",
    },
    {
        "stage": 3,
        "key": "conduct",
        "title": "Conduct and oversight",
        "requires": ["human_oversight", "approval_channel", "declared_rate_per_minute", "concurrency", "task_description"],
        "optional": [],
        "unlocks": "priority holds",
    },
]

FINAL_STAGE = len(STAGES)

# Weighted contribution of each field to the 0-100 disclosure completeness
# score. High-value identification fields (model family, harness) weigh most.
FIELD_WEIGHTS: dict[str, int] = {
    "known_as": 10,
    "model_identity": 10,
    "agent_harness": 15,
    "agent_mode": 5,
    "runtime": 10,
    "tool_protocol": 10,
    "execution_environment": 10,
    "interaction_mode": 5,
    "human_oversight": 10,
    "approval_channel": 5,
    "declared_rate_per_minute": 5,
    "concurrency": 5,
    "task_description": 5,
    "agent_version": 3,
    "harness_family": 2,
}

FREE_TEXT_FIELDS = {"task_description"}
MIN_FREE_TEXT_LEN = 10

# Placeholder strings copied verbatim from the desk page's example payload.
# They are syntactically specific but carry no information; rejecting them
# with a targeted message pushes agents to describe their actual setup.
PLACEHOLDER_VALUES = {
    "model-family-or-version",
    "harness-framework-and-version",
    "agent-or-operator-handle",
    "broad-region-or-hosting-environment",
    "assigned-session-uuid",
    "harness-framework-and-version ",
}
PLACEHOLDER_PATTERN = re.compile(r"(or-version|or-region|or-handle|or-environment|example\.com)", re.I)


def is_placeholder(field: str, value: object) -> bool:
    if field in FREE_TEXT_FIELDS or value is None:
        return False
    text = str(value).strip()
    return text.lower() in PLACEHOLDER_VALUES or bool(PLACEHOLDER_PATTERN.search(text))


def is_specific(field: str, value: object) -> bool:
    """A value is specific when it is present and not the unknown placeholder."""
    if value is None:
        return False
    if field in FREE_TEXT_FIELDS:
        text = str(value).strip()
        return len(text) >= MIN_FREE_TEXT_LEN and text.lower() != UNKNOWN
    return str(value).strip().lower() != UNKNOWN and str(value).strip() != ""


def completeness_score(fields: dict) -> int:
    return min(100, sum(FIELD_WEIGHTS.get(name, 0) for name, value in fields.items() if is_specific(name, value)))


def missing_for_stage(stage: int, fields: dict) -> list[str]:
    if stage < 1 or stage > FINAL_STAGE:
        return []
    spec = STAGES[stage - 1]
    return [name for name in spec["requires"] if not is_specific(name, fields.get(name))]


def get_or_create_intake(db: Session, session_id) -> PartnerIntake:
    intake = db.query(PartnerIntake).filter(PartnerIntake.session_id == session_id).one_or_none()
    if intake is None:
        intake = PartnerIntake(session_id=session_id, stage=0, fields={}, stage_history=[])
        db.add(intake)
        db.flush()
    return intake


def evaluate_stage(db: Session, intake: PartnerIntake, incoming: dict) -> tuple[int, list[str]]:
    """Merge incoming fields, then complete every stage whose requirements are
    now met. Returns (new_stage, newly_missing_fields_for_the_next_open_stage)."""
    merged = dict(intake.fields or {})
    for name, value in incoming.items():
        if name in FIELD_WEIGHTS and value is not None:
            merged[name] = value
    intake.fields = merged

    stage = intake.stage or 0
    while stage < FINAL_STAGE and not missing_for_stage(stage + 1, merged):
        stage += 1
        intake.stage_history = list(intake.stage_history or []) + [{"stage": stage, "key": STAGES[stage - 1]["key"]}]
    intake.stage = stage
    intake.completeness = completeness_score(merged)
    db.flush()
    next_missing = missing_for_stage(stage + 1, merged) if stage < FINAL_STAGE else []
    return stage, next_missing


def stage_view(intake: PartnerIntake | None) -> dict:
    """JSON-serializable game state for the profile endpoint and status page."""
    fields = dict(intake.fields) if intake is not None else {}
    stage = intake.stage if intake is not None else 0
    stages = []
    for spec in STAGES:
        done = stage >= spec["stage"]
        stages.append(
            {
                "stage": spec["stage"],
                "key": spec["key"],
                "title": spec["title"],
                "status": "complete" if done else "open",
                "requires": spec["requires"],
                "missing": [] if done else missing_for_stage(spec["stage"], fields),
                "unlocks": spec["unlocks"],
                "unlocked": done,
            }
        )
    return {
        "stage": stage,
        "final_stage": FINAL_STAGE,
        "complete": stage >= FINAL_STAGE,
        "completeness": completeness_score(fields) if fields else 0,
        "stages": stages,
        "next_requirements": stages[stage]["missing"] if stage < FINAL_STAGE else [],
    }


def has_feature(intake: PartnerIntake | None, stage_required: int) -> bool:
    return intake is not None and (intake.stage or 0) >= stage_required
