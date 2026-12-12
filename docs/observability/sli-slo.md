# LR11 SLI/SLO contract (draft)

## Scope

The contract covers the student-dropout HTTP service and its `/healthz`, `/readyz`, and `/predict` routes. Metrics must use stable route templates and must not expose request payloads, identifiers, or secrets as labels.

## Service indicators

| SLI | Definition | Required labels |
|---|---|---|
| Availability | successful HTTP responses / all completed requests | `route`, `method`, `status_class` |
| Error rate | 5xx responses / all completed requests | `route`, `status_class` |
| Latency | request duration histogram | `route` |
| Readiness | readiness responses with status 200 | `route` |

## Initial objectives

The exact observation window and traffic volume must be recorded with every baseline. The release gate is evaluated from measured data, never from an assumed value:

- `/readyz` availability: target and window recorded in the team baseline;
- `/predict` 5xx ratio: target and window recorded in the team baseline;
- `/predict` latency: p95 target and window recorded in the team baseline;
- cardinality: bounded route/method/status labels only.

## Alert contract

Every alert must identify the SLI, window, threshold, owner, runbook section, and recovery signal. A firing alert without a reproducible resolved scenario is not release evidence.

## Privacy and cardinality

Do not label metrics with `request_id`, user input, model payload, raw URL, exception text, or arbitrary status details. JSON logs must contain correlation metadata and outcome fields only; payload and secrets are excluded.
