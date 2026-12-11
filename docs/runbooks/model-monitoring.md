# Model monitoring runbook (LR12 draft)

This runbook describes a controlled monitoring decision. It is not a production incident record and must not be populated with invented measurements.

## Inputs and preconditions

Record policy version, model version, reference/current time boundaries, `as_of`, expected label delay, source commit and input hashes. Validate schemas before calculating PSI. Reject duplicate `request_id`, invalid classes, invalid timestamps and impossible feature values.

## Mature cohort

Compute:

```text
eligible_cutoff = as_of - expected_label_delay_hours
```

Only predictions and labels eligible at that cutoff enter delayed-quality metrics. Join labels one-to-one by `request_id`; unmatched or duplicate rows are explicit evidence, not silently dropped data.

## Decision procedure

1. Validate reference/current windows and policy.
2. Calculate numeric PSI using bins derived from reference only.
3. Calculate categorical PSI, including unseen current categories.
4. Build the mature cohort and calculate label coverage.
5. Calculate macro-F1 only when the cohort has sufficient labeled rows and class evidence.
6. Apply the version-controlled decision policy.
7. Save the JSON report before raising a gate error.

## Decision handling

- `no_action`: thresholds are within policy and evidence is sufficient.
- `hold`: evidence is insufficient; do not promote or retrain automatically.
- `investigate`: drift signal requires diagnosis, not automatic retraining.
- `incident_review`: severe data/quality signal requires owner review.
- `retraining_review`: policy permits a human decision to prepare retraining.

## Evidence checklist

- policy and model versions;
- reference/current boundaries and row counts;
- PSI by feature and bin/category details;
- mature cutoff and label coverage;
- macro-F1 and class support when valid;
- decision, rule that fired, owner and next action;
- input/output SHA-256 and CI run reference.
