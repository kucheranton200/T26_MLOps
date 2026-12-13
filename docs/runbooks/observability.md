# Observability runbook (LR11 draft)

This runbook is a controlled response guide for the LR11 training service. It does not claim a production incident.

## First response

1. Record UTC time, commit/image tag, active model version, alert name and dashboard window.
2. Check `/healthz` and `/readyz` without sending user payloads.
3. Check container status, recent structured logs, Prometheus target health and the alert expression.
4. Preserve the run ID and dashboard/export references before changing anything.

## Down / readiness failure

- Signal: target is down or `/readyz` is not 200.
- Actions: inspect container and model loading errors; compare model/contract/params paths; stop promotion if the artifact is not ready.
- Recovery: restart only through the declared Compose/CI procedure, then verify `/healthz`, `/readyz`, target health and error-free logs.

## High 5xx ratio

- Signal: route-level 5xx ratio exceeds the configured alert threshold.
- Actions: separate validation errors from server errors; inspect the bounded route/status labels; do not log or export request payloads.
- Recovery: after the cause is fixed, require a new observation window showing the alert resolved before closing the incident.

## High p95 latency

- Signal: `/predict` p95 exceeds the configured SLO threshold.
- Actions: record baseline, request rate, image/model version and resource usage; run the approved load profile; do not change model or thresholds during diagnosis.
- Recovery: compare a fresh bounded-cardinality baseline and document the corrective action.

## Evidence checklist

- alert expression and threshold;
- UTC observation window;
- run/image/commit identifiers;
- firing and resolved output;
- dashboard or Prometheus references;
- no payloads, secrets or personal data.
