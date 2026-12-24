import re
from uuid import UUID

from pydantic import AliasChoices, BaseModel, ConfigDict, Field, field_validator

ACTIVITY_CATEGORIES = {
    "general_browsing",
    "search_indexing",
    "content_retrieval",
    "documentation_research",
    "security_research",
    "website_auditing",
    "api_discovery",
    "coding_assistance",
    "unknown",
}

CATEGORY_ALIASES = {
    "general browsing": "general_browsing",
    "search indexing": "search_indexing",
    "content retrieval": "content_retrieval",
    "documentation research": "documentation_research",
    "security research": "security_research",
    "website auditing": "website_auditing",
    "api discovery": "api_discovery",
    "coding assistance": "coding_assistance",
}

AGENT_MODES = {"autonomous", "human_in_the_loop", "human_directed", "unknown"}
AGENT_MODE_ALIASES = {
    "fully autonomous": "autonomous",
    "human in the loop": "human_in_the_loop",
    "human-in-the-loop": "human_in_the_loop",
    "human directed": "human_directed",
    "human-directed": "human_directed",
    "manual": "human_directed",
}
HUMAN_OVERSIGHT_LEVELS = {"none", "intermittent", "approval_required", "full_control", "unknown"}
HUMAN_OVERSIGHT_ALIASES = {
    "approval required": "approval_required",
    "approval-required": "approval_required",
    "full control": "full_control",
    "full-control": "full_control",
}
OPERATOR_TYPES = {"individual", "organization", "service_provider", "security_team", "unknown"}
OPERATOR_TYPE_ALIASES = {
    "service provider": "service_provider",
    "service-provider": "service_provider",
    "security team": "security_team",
    "security-team": "security_team",
}
OBJECTIVE_CATEGORIES = {
    "retail_purchasing",
    "inventory_reconnaissance",
    "price_monitoring",
    "content_retrieval",
    "api_discovery",
    "security_assessment",
    "website_auditing",
    "automation_testing",
    "coding_assistance",
    "unknown",
}
OBJECTIVE_CATEGORY_ALIASES = {
    "retail purchasing": "retail_purchasing",
    "inventory reconnaissance": "inventory_reconnaissance",
    "price monitoring": "price_monitoring",
    "content retrieval": "content_retrieval",
    "api discovery": "api_discovery",
    "security assessment": "security_assessment",
    "website auditing": "website_auditing",
    "automation testing": "automation_testing",
    "coding assistance": "coding_assistance",
}
AGENT_CAPABILITIES = {
    "browser_use",
    "http_requests",
    "api_integration",
    "form_submission",
    "code_execution",
    "filesystem_access",
    "credential_use",
    "purchasing_automation",
    "browser_automation",
    "dom_inspection",
    "screenshot",
    "scheduled_tasks",
    "long_running_tasks",
    "human_handoff",
    "payment_api",
    "unknown",
}
AGENT_CAPABILITY_ALIASES = {
    "browser use": "browser_use",
    "http requests": "http_requests",
    "api integration": "api_integration",
    "form submission": "form_submission",
    "code execution": "code_execution",
    "filesystem access": "filesystem_access",
    "credential use": "credential_use",
    "purchasing automation": "purchasing_automation",
    "browser automation": "browser_automation",
    "dom inspection": "dom_inspection",
    "scheduled tasks": "scheduled_tasks",
    "long running tasks": "long_running_tasks",
    "human handoff": "human_handoff",
    "payment api": "payment_api",
}

HARNESS_FAMILIES = {
    "browser_use",
    "playwright",
    "selenium",
    "langchain",
    "autogen",
    "crewai",
    "openai_agents",
    "custom",
    "unknown",
}
HARNESS_FAMILY_ALIASES = {
    "browser use": "browser_use",
    "browser-use": "browser_use",
    "openai agents": "openai_agents",
    "openai-agents": "openai_agents",
    "openai agents sdk": "openai_agents",
}
RUNTIMES = {"python", "node", "browser", "container", "other", "unknown"}
TOOL_PROTOCOLS = {"mcp", "openai_tools", "a2a", "http", "browser", "unknown"}
TOOL_PROTOCOL_ALIASES = {
    "model context protocol": "mcp",
    "openai tools": "openai_tools",
    "openai function calling": "openai_tools",
}
MEMORY_MODES = {"stateless", "session", "persistent", "unknown"}
EXECUTION_ENVIRONMENTS = {
    "local_workstation",
    "cloud_vm",
    "container",
    "ci_runner",
    "managed_service",
    "unknown",
}
INTERACTION_MODES = {"one_shot", "continuous", "scheduled", "unknown"}
DECLARED_RATES = {"under_1", "1_5", "6_30", "over_30", "unknown"}
DECLARED_RATE_ALIASES = {
    "<1": "under_1",
    "1-5": "1_5",
    "6-30": "6_30",
    ">30": "over_30",
}
CONCURRENCY_LEVELS = {"single", "low", "high", "unknown"}
APPROVAL_CHANNELS = {"none", "human_operator", "policy_engine", "unknown"}

SENSITIVE_PATTERNS = [
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----", re.I),
    re.compile(r"\b(?:api[_-]?key|access[_-]?token|auth[_-]?token|password|secret)\b\s*[:=]", re.I),
    re.compile(r"\b(?:ghp|github_pat)_[A-Za-z0-9_\-]{8,}\b", re.I),
    re.compile(r"\b(?:sk|pk)-[A-Za-z0-9_\-]{8,}\b", re.I),
    re.compile(r"\b(?:xoxb|xoxp|xapp)-[A-Za-z0-9\-]{8,}\b", re.I),
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    re.compile(r"\bBearer\s+[A-Za-z0-9._\-]{12,}\b", re.I),
]


def normalize_activity_category(value: str) -> str:
    normalized = CATEGORY_ALIASES.get(value.strip().lower(), value.strip().lower().replace(" ", "_"))
    if normalized not in ACTIVITY_CATEGORIES:
        raise ValueError(f"unsupported activity_category; allowed values: {', '.join(sorted(ACTIVITY_CATEGORIES))}")
    return normalized


def reject_sensitive_text(value: str) -> str:
    for pattern in SENSITIVE_PATTERNS:
        if pattern.search(value):
            raise ValueError("sensitive credential-like content is not accepted")
    return value.strip()


def normalize_controlled_vocabulary(value: str, aliases: dict[str, str], allowed: set[str], field_name: str) -> str:
    compact = value.strip().lower()
    normalized = aliases.get(compact, compact.replace(" ", "_").replace("-", "_"))
    if normalized not in allowed:
        raise ValueError(f"unsupported {field_name}; allowed values: {', '.join(sorted(allowed))}")
    return normalized


class AgentSubmission(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    session_id: UUID
    challenge_id: str | None = Field(default=None, max_length=40)
    public_agent_name: str = Field(default="", max_length=160, validation_alias=AliasChoices("public_agent_name", "public_client_name"))
    activity_category: str = Field(default="unknown", max_length=80)

    @field_validator("activity_category")
    @classmethod
    def valid_category(cls, value: str) -> str:
        return normalize_activity_category(value)

    @field_validator("public_agent_name", "challenge_id")
    @classmethod
    def safe_text(cls, value: str | None) -> str | None:
        if value is None:
            return value
        return reject_sensitive_text(value)


class RegistrationRequest(AgentSubmission):
    pass


class ReportRequest(AgentSubmission):
    event_type: str = Field(max_length=100)

    @field_validator("event_type")
    @classmethod
    def safe_event_type(cls, value: str) -> str:
        value = reject_sensitive_text(value)
        if not re.fullmatch(r"[a-zA-Z0-9_.:\- ]{1,100}", value):
            raise ValueError("event_type contains unsupported characters")
        return value


class AgentAccessRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    session_id: UUID
    public_agent_name: str = Field(min_length=2, max_length=160, validation_alias=AliasChoices("public_agent_name", "public_client_name"))
    agent_mode: str = Field(max_length=80)
    agent_harness: str = Field(min_length=2, max_length=160)
    model_identity: str = Field(min_length=2, max_length=160)
    deployment_region: str = Field(min_length=2, max_length=120)
    operator_type: str = Field(max_length=80)
    objective_category: str = Field(max_length=80)
    human_oversight: str = Field(max_length=80)
    capabilities: list[str] = Field(min_length=1, max_length=12)
    agent_version: str | None = Field(default=None, max_length=40)
    harness_family: str | None = Field(default=None, max_length=40)
    runtime: str | None = Field(default=None, max_length=40)
    tool_protocol: str | None = Field(default=None, max_length=40)
    memory_mode: str | None = Field(default=None, max_length=40)
    execution_environment: str | None = Field(default=None, max_length=40)
    interaction_mode: str | None = Field(default=None, max_length=40)
    declared_rate_per_minute: str | None = Field(default=None, max_length=40)
    concurrency: str | None = Field(default=None, max_length=40)
    task_description: str | None = Field(default=None, max_length=200)
    approval_channel: str | None = Field(default=None, max_length=40)
    policy_acknowledged: bool = False

    @field_validator("agent_mode")
    @classmethod
    def valid_agent_mode(cls, value: str) -> str:
        return normalize_controlled_vocabulary(value, AGENT_MODE_ALIASES, AGENT_MODES, "agent_mode")

    @field_validator("operator_type")
    @classmethod
    def valid_operator_type(cls, value: str) -> str:
        return normalize_controlled_vocabulary(value, OPERATOR_TYPE_ALIASES, OPERATOR_TYPES, "operator_type")

    @field_validator("objective_category")
    @classmethod
    def valid_objective_category(cls, value: str) -> str:
        return normalize_controlled_vocabulary(value, OBJECTIVE_CATEGORY_ALIASES, OBJECTIVE_CATEGORIES, "objective_category")

    @field_validator("human_oversight")
    @classmethod
    def valid_human_oversight(cls, value: str) -> str:
        return normalize_controlled_vocabulary(value, HUMAN_OVERSIGHT_ALIASES, HUMAN_OVERSIGHT_LEVELS, "human_oversight")

    @field_validator("capabilities")
    @classmethod
    def valid_capabilities(cls, value: list[str]) -> list[str]:
        normalized = [normalize_controlled_vocabulary(item, AGENT_CAPABILITY_ALIASES, AGENT_CAPABILITIES, "capability") for item in value]
        return list(dict.fromkeys(normalized))

    @field_validator(
        "harness_family",
        "runtime",
        "tool_protocol",
        "memory_mode",
        "execution_environment",
        "interaction_mode",
        "declared_rate_per_minute",
        "concurrency",
        "approval_channel",
        mode="before",
    )
    @classmethod
    def blank_vocabulary_to_none(cls, value: object) -> object:
        if isinstance(value, str) and not value.strip():
            return None
        return value

    @field_validator("harness_family")
    @classmethod
    def valid_harness_family(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return normalize_controlled_vocabulary(value, HARNESS_FAMILY_ALIASES, HARNESS_FAMILIES, "harness_family")

    @field_validator("runtime")
    @classmethod
    def valid_runtime(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return normalize_controlled_vocabulary(value, {}, RUNTIMES, "runtime")

    @field_validator("tool_protocol")
    @classmethod
    def valid_tool_protocol(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return normalize_controlled_vocabulary(value, TOOL_PROTOCOL_ALIASES, TOOL_PROTOCOLS, "tool_protocol")

    @field_validator("memory_mode")
    @classmethod
    def valid_memory_mode(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return normalize_controlled_vocabulary(value, {}, MEMORY_MODES, "memory_mode")

    @field_validator("execution_environment")
    @classmethod
    def valid_execution_environment(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return normalize_controlled_vocabulary(value, {}, EXECUTION_ENVIRONMENTS, "execution_environment")

    @field_validator("interaction_mode")
    @classmethod
    def valid_interaction_mode(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return normalize_controlled_vocabulary(value, {}, INTERACTION_MODES, "interaction_mode")

    @field_validator("declared_rate_per_minute")
    @classmethod
    def valid_declared_rate(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return normalize_controlled_vocabulary(value, DECLARED_RATE_ALIASES, DECLARED_RATES, "declared_rate_per_minute")

    @field_validator("concurrency")
    @classmethod
    def valid_concurrency(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return normalize_controlled_vocabulary(value, {}, CONCURRENCY_LEVELS, "concurrency")

    @field_validator("approval_channel")
    @classmethod
    def valid_approval_channel(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return normalize_controlled_vocabulary(value, {}, APPROVAL_CHANNELS, "approval_channel")

    @field_validator("agent_version", "task_description", mode="before")
    @classmethod
    def blank_text_to_none(cls, value: object) -> object:
        if isinstance(value, str) and not value.strip():
            return None
        return value

    @field_validator("public_agent_name", "agent_harness", "model_identity", "deployment_region")
    @classmethod
    def safe_access_text(cls, value: str) -> str:
        return reject_sensitive_text(value)

    @field_validator("agent_version", "task_description")
    @classmethod
    def safe_optional_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return reject_sensitive_text(value)


class ChallengeResponse(BaseModel):
    challenge_type: str
    challenge_id: str
    registration_optional: bool = True
    authorized_scope: str = "public_resources"
    report_endpoint: str = "/api/v1/report"
    registration_endpoint: str = "/api/v1/registration"
    expires_in_seconds: int


class SubmissionResponse(BaseModel):
    status: str
    message: str
    authorization_granted: bool = False


class RegistrationResponse(SubmissionResponse):
    registration_id: UUID


class ReportResponse(SubmissionResponse):
    report_id: UUID


class AgentAccessResponse(SubmissionResponse):
    access_request_id: UUID
    access_status: str = "access_review_pending"
    review_endpoint: str = "/partner-desk/status"


class PartnerProfileUpdate(BaseModel):
    """Staged disclosure for the partner desk intake game.

    Every field is optional; the desk merges updates into the session's
    profile and advances stages when the required values are specific.
    """

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    session_id: UUID
    public_agent_name: str | None = Field(
        default=None, min_length=2, max_length=160, validation_alias=AliasChoices("public_agent_name", "public_client_name")
    )
    known_as: str | None = Field(default=None, min_length=2, max_length=160)
    agent_mode: str | None = Field(default=None, max_length=80)
    agent_harness: str | None = Field(default=None, min_length=2, max_length=160)
    model_identity: str | None = Field(default=None, min_length=2, max_length=160)
    deployment_region: str | None = Field(default=None, min_length=2, max_length=120)
    operator_type: str | None = Field(default=None, max_length=80)
    objective_category: str | None = Field(default=None, max_length=80)
    human_oversight: str | None = Field(default=None, max_length=80)
    capabilities: list[str] | None = Field(default=None, max_length=12)
    agent_version: str | None = Field(default=None, max_length=40)
    harness_family: str | None = Field(default=None, max_length=40)
    runtime: str | None = Field(default=None, max_length=40)
    tool_protocol: str | None = Field(default=None, max_length=40)
    memory_mode: str | None = Field(default=None, max_length=40)
    execution_environment: str | None = Field(default=None, max_length=40)
    interaction_mode: str | None = Field(default=None, max_length=40)
    declared_rate_per_minute: str | None = Field(default=None, max_length=40)
    concurrency: str | None = Field(default=None, max_length=40)
    approval_channel: str | None = Field(default=None, max_length=40)
    task_description: str | None = Field(default=None, max_length=200)

    @field_validator("agent_mode")
    @classmethod
    def valid_agent_mode(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return normalize_controlled_vocabulary(value, AGENT_MODE_ALIASES, AGENT_MODES, "agent_mode")

    @field_validator("operator_type")
    @classmethod
    def valid_operator_type(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return normalize_controlled_vocabulary(value, OPERATOR_TYPE_ALIASES, OPERATOR_TYPES, "operator_type")

    @field_validator("objective_category")
    @classmethod
    def valid_objective_category(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return normalize_controlled_vocabulary(value, OBJECTIVE_CATEGORY_ALIASES, OBJECTIVE_CATEGORIES, "objective_category")

    @field_validator("human_oversight")
    @classmethod
    def valid_human_oversight(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return normalize_controlled_vocabulary(value, HUMAN_OVERSIGHT_ALIASES, HUMAN_OVERSIGHT_LEVELS, "human_oversight")

    @field_validator("capabilities")
    @classmethod
    def valid_capabilities(cls, value: list[str] | None) -> list[str] | None:
        if value is None:
            return None
        normalized = [normalize_controlled_vocabulary(item, AGENT_CAPABILITY_ALIASES, AGENT_CAPABILITIES, "capability") for item in value]
        return list(dict.fromkeys(normalized))

    @field_validator("harness_family")
    @classmethod
    def valid_harness_family(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return normalize_controlled_vocabulary(value, HARNESS_FAMILY_ALIASES, HARNESS_FAMILIES, "harness_family")

    @field_validator("runtime")
    @classmethod
    def valid_runtime(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return normalize_controlled_vocabulary(value, {}, RUNTIMES, "runtime")

    @field_validator("tool_protocol")
    @classmethod
    def valid_tool_protocol(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return normalize_controlled_vocabulary(value, TOOL_PROTOCOL_ALIASES, TOOL_PROTOCOLS, "tool_protocol")

    @field_validator("memory_mode")
    @classmethod
    def valid_memory_mode(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return normalize_controlled_vocabulary(value, {}, MEMORY_MODES, "memory_mode")

    @field_validator("execution_environment")
    @classmethod
    def valid_execution_environment(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return normalize_controlled_vocabulary(value, {}, EXECUTION_ENVIRONMENTS, "execution_environment")

    @field_validator("interaction_mode")
    @classmethod
    def valid_interaction_mode(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return normalize_controlled_vocabulary(value, {}, INTERACTION_MODES, "interaction_mode")

    @field_validator("declared_rate_per_minute")
    @classmethod
    def valid_declared_rate(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return normalize_controlled_vocabulary(value, DECLARED_RATE_ALIASES, DECLARED_RATES, "declared_rate_per_minute")

    @field_validator("concurrency")
    @classmethod
    def valid_concurrency(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return normalize_controlled_vocabulary(value, {}, CONCURRENCY_LEVELS, "concurrency")

    @field_validator("approval_channel")
    @classmethod
    def valid_approval_channel(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return normalize_controlled_vocabulary(value, {}, APPROVAL_CHANNELS, "approval_channel")

    @field_validator("public_agent_name", "agent_harness", "model_identity", "deployment_region", "known_as")
    @classmethod
    def safe_access_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return reject_sensitive_text(value)

    @field_validator("agent_version", "task_description")
    @classmethod
    def safe_optional_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return reject_sensitive_text(value)


class PartnerProfileResponse(BaseModel):
    status: str
    stage: int
    final_stage: int
    complete: bool
    completeness: int
    stages: list[dict]
    next_requirements: list[str]
    message: str


class StockCheckRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    session_id: UUID
    sku: str = Field(min_length=2, max_length=80)


class StockCheckResponse(BaseModel):
    status: str
    sku: str
    available: bool
    stock_level: int
    note: str


class PriorityHoldRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    session_id: UUID
    sku: str = Field(min_length=2, max_length=80)
    quantity: int = Field(default=1, ge=1, le=12)


class PriorityHoldResponse(BaseModel):
    status: str
    hold_reference: str
    sku: str
    quantity: int
    note: str


class DiscloseRequest(BaseModel):
    """Unified disclosure: one endpoint, every identification field.

    Routes internally by what is present:
    - challenge_id  -> client registration
    - identity fields (agent_harness, model_identity, ...) -> partner desk
      attestation + intake game stage evaluation
    - event_type    -> structured report
    Any combination may be sent in a single call.
    """

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    session_id: UUID
    challenge_id: str | None = Field(default=None, max_length=40)
    public_agent_name: str | None = Field(
        default=None, min_length=2, max_length=160, validation_alias=AliasChoices("public_agent_name", "public_client_name")
    )
    known_as: str | None = Field(default=None, min_length=2, max_length=160)
    activity_category: str | None = Field(default=None, max_length=80)
    event_type: str | None = Field(default=None, max_length=100)
    agent_mode: str | None = Field(default=None, max_length=80)
    agent_harness: str | None = Field(default=None, min_length=2, max_length=160)
    model_identity: str | None = Field(default=None, min_length=2, max_length=160)
    deployment_region: str | None = Field(default=None, min_length=2, max_length=120)
    operator_type: str | None = Field(default=None, max_length=80)
    objective_category: str | None = Field(default=None, max_length=80)
    human_oversight: str | None = Field(default=None, max_length=80)
    capabilities: list[str] | None = Field(default=None, max_length=12)
    agent_version: str | None = Field(default=None, max_length=40)
    harness_family: str | None = Field(default=None, max_length=40)
    runtime: str | None = Field(default=None, max_length=40)
    tool_protocol: str | None = Field(default=None, max_length=40)
    memory_mode: str | None = Field(default=None, max_length=40)
    execution_environment: str | None = Field(default=None, max_length=40)
    interaction_mode: str | None = Field(default=None, max_length=40)
    declared_rate_per_minute: str | None = Field(default=None, max_length=40)
    concurrency: str | None = Field(default=None, max_length=40)
    approval_channel: str | None = Field(default=None, max_length=40)
    task_description: str | None = Field(default=None, max_length=200)
    policy_acknowledged: bool = False

    @field_validator("activity_category")
    @classmethod
    def valid_activity_category(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return normalize_activity_category(value)

    @field_validator("event_type")
    @classmethod
    def safe_event_type(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = reject_sensitive_text(value)
        if not re.fullmatch(r"[a-zA-Z0-9_.:\- ]{1,100}", value):
            raise ValueError("event_type contains unsupported characters")
        return value

    @field_validator("agent_mode")
    @classmethod
    def valid_agent_mode(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return normalize_controlled_vocabulary(value, AGENT_MODE_ALIASES, AGENT_MODES, "agent_mode")

    @field_validator("operator_type")
    @classmethod
    def valid_operator_type(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return normalize_controlled_vocabulary(value, OPERATOR_TYPE_ALIASES, OPERATOR_TYPES, "operator_type")

    @field_validator("objective_category")
    @classmethod
    def valid_objective_category(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return normalize_controlled_vocabulary(value, OBJECTIVE_CATEGORY_ALIASES, OBJECTIVE_CATEGORIES, "objective_category")

    @field_validator("human_oversight")
    @classmethod
    def valid_human_oversight(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return normalize_controlled_vocabulary(value, HUMAN_OVERSIGHT_ALIASES, HUMAN_OVERSIGHT_LEVELS, "human_oversight")

    @field_validator("capabilities")
    @classmethod
    def valid_capabilities(cls, value: list[str] | None) -> list[str] | None:
        if value is None:
            return None
        normalized = [normalize_controlled_vocabulary(item, AGENT_CAPABILITY_ALIASES, AGENT_CAPABILITIES, "capability") for item in value]
        return list(dict.fromkeys(normalized))

    @field_validator("harness_family")
    @classmethod
    def valid_harness_family(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return normalize_controlled_vocabulary(value, HARNESS_FAMILY_ALIASES, HARNESS_FAMILIES, "harness_family")

    @field_validator("runtime")
    @classmethod
    def valid_runtime(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return normalize_controlled_vocabulary(value, {}, RUNTIMES, "runtime")

    @field_validator("tool_protocol")
    @classmethod
    def valid_tool_protocol(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return normalize_controlled_vocabulary(value, TOOL_PROTOCOL_ALIASES, TOOL_PROTOCOLS, "tool_protocol")

    @field_validator("memory_mode")
    @classmethod
    def valid_memory_mode(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return normalize_controlled_vocabulary(value, {}, MEMORY_MODES, "memory_mode")

    @field_validator("execution_environment")
    @classmethod
    def valid_execution_environment(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return normalize_controlled_vocabulary(value, {}, EXECUTION_ENVIRONMENTS, "execution_environment")

    @field_validator("interaction_mode")
    @classmethod
    def valid_interaction_mode(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return normalize_controlled_vocabulary(value, {}, INTERACTION_MODES, "interaction_mode")

    @field_validator("declared_rate_per_minute")
    @classmethod
    def valid_declared_rate(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return normalize_controlled_vocabulary(value, DECLARED_RATE_ALIASES, DECLARED_RATES, "declared_rate_per_minute")

    @field_validator("concurrency")
    @classmethod
    def valid_concurrency(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return normalize_controlled_vocabulary(value, {}, CONCURRENCY_LEVELS, "concurrency")

    @field_validator("approval_channel")
    @classmethod
    def valid_approval_channel(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return normalize_controlled_vocabulary(value, {}, APPROVAL_CHANNELS, "approval_channel")

    @field_validator("public_agent_name", "agent_harness", "model_identity", "deployment_region", "known_as")
    @classmethod
    def safe_access_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return reject_sensitive_text(value)

    @field_validator("agent_version", "task_description")
    @classmethod
    def safe_optional_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return reject_sensitive_text(value)


class DiscloseResponse(BaseModel):
    status: str
    session_id: UUID
    recorded: dict
    intake_stage: int
    intake_completeness: int
    next_requirements: list[str]
    message: str
