# Experiment definitions

`experiments.json` is the canonical human-reviewable definition set for EXP-001 through EXP-010. Each record includes variants, weights, challenge type, hypothesis, primary metrics, and guardrails.

Definitions are drafts by default. They do not affect traffic until synchronized and explicitly activated by an authorized researcher.

## Dry-run validation

```bash
python research/experiment-definitions/sync_experiments.py --dry-run
```

## Sync as drafts

```bash
python research/experiment-definitions/sync_experiments.py --database-url sqlite:///backend/agentcanary.db
```

## Activate reviewed experiments

```bash
python research/experiment-definitions/sync_experiments.py --activate EXP-001 EXP-002
python research/experiment-definitions/sync_experiments.py --activate all
```

The administrative dashboard can also start, pause, or export experiments. Randomized assignments are recorded on research sessions; use the export endpoint or `research/analysis/calculate_metrics.py` for comparisons.

## Analysis rules

- Equivalent challenge variants must use comparable content.
- Sessions without recorded assignments must be excluded from variant comparisons.
- Unknown internet visitors do not have ground-truth labels.
- Precision, recall, and false-positive rates are valid only for controlled test populations.
- Pause an experiment immediately if data collection or behavior falls outside the stated guardrails.
