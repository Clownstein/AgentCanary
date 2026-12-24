# Privacy and data governance

AgentCanary minimizes visitor data and records only sanitized technical interaction metadata.

## Prohibited data

The system must not retain authorization headers, authentication cookies, raw credentials, private conversations, unexpected sensitive report fields, complete arbitrary request bodies, precise physical addresses, or private AI system instructions. Agent-access attestations are limited to bounded self-declared operational metadata such as autonomy mode, harness, model identity, broad deployment region, operator category, objective category, oversight level, and capability categories; credential-shaped content is rejected and the attestation remains unverified.

## Default retention

| Data type | Retention |
|---|---:|
| Sanitized request events | 30 days |
| Research sessions | 90 days |
| Voluntary structured reports and agent-access attestations | 90 days |
| Aggregated anonymous statistics | 365 days |
| Administrative audit logs | 180 days |

`backend/app/privacy/retention.py` implements narrowly scoped expiry enforcement. The production application runs it periodically. It is not exposed as an arbitrary destructive administrative API.

## Pseudonymization

Network identifiers are keyed HMAC-SHA256 hashes with daily rotation. Rate-limit bucket keys use the same pseudonymous representation rather than raw network addresses. Same-network requests are not assumed to represent one agent. When no first-party research-session identifier is available, correlation may use the keyed network hash together with the public user-agent string and a short rolling time window (default 900 seconds). This heuristic is probabilistic, expires quickly, and is never treated as identity or authorization.

## Public notice

`/privacy` publishes the configurable research privacy notice.
