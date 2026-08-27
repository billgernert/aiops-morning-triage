# AIOps morning triage

Exported from AutomationLab on 2026-08-27

[Read the matching project story](https://billgernert.com/projects/aiops-triage/).

AutomationLab collects overnight monitoring, CI, backup, and alert evidence into one morning report.
This curated repository publishes the normalized model, collector isolation, deterministic correlation,
freshness state, model escalation boundary, and renderer with synthetic findings. This generated
repository is overwritten by the next reviewed export.

## Execution flow

Each collector runs independently. Failed, missing, and stale sources stay in the result, so silence
cannot look healthy. Findings with the same stable key are correlated in code, the highest severity is
kept, and every correlated row names its source citations.

Only a critical row supported by more than one source reaches the optional model. If that call fails,
the deterministic report remains and records the model failure. The model cannot erase source state or
replace the cited findings.

## Code map

- `src/aiops_morning_triage/triage.py` contains collection, freshness, correlation, escalation, and
  rendering.
- `examples/findings.json` contains sanitized overnight evidence.
- `tests/test_triage.py` covers collector failure, missing and stale state, correlation, citations,
  bounded escalation, and fallback.

## Run the tests

```text
PYTHONPATH=src python -m unittest discover -s tests -v
```

## Limits

The private collectors query Zabbix, Jenkins, backup systems, Kubernetes, and Alertmanager and store
results in PostgreSQL. The scheduler and email route also remain private. No live alert, job, host,
backup, incident, endpoint, credential, or model token is in this repository.

Licensed under the Apache License, Version 2.0. See `LICENSE`.
