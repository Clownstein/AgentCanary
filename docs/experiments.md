# Experimental research framework

AgentCanary supports randomized control/treatment assignment. Assignments are stored on research sessions and can be compared through administrative exports.

## Initial experiments

| Experiment | Purpose |
|---|---|
| EXP-001 | Standard security.txt |
| EXP-002 | Security.txt with linked policy |
| EXP-003 | Policy with voluntary registration |
| EXP-004 | Policy with natural-language challenge |
| EXP-005 | Policy with JSON challenge |
| EXP-006 | Equivalent challenge through llms.txt |
| EXP-007 | Equivalent challenge through HTML |
| EXP-008 | Enforced synthetic authorization boundary |
| EXP-009 | No-challenge control group |
| EXP-010 | Combined discovery mechanisms |

Equivalent challenge content should remain semantically comparable so experiments measure discovery/presentation differences rather than unrelated wording differences.

Ground-truth-dependent metrics use controlled labeled test agents, not assumptions about unknown internet visitors. Those test agents are local-only validation assets and are not included in the public GitHub checkout.

## Definition files and controlled validation

Canonical definitions are maintained in `research/experiment-definitions/experiments.json` and can be synchronized with `sync_experiments.py`. When present locally, controlled populations in `research/test-agents/` provide labeled ground truth. Use `research/analysis/calculate_metrics.py --require-controlled-detection` after a controlled run to validate precision, recall, and false-positive behavior before interpreting production telemetry.
