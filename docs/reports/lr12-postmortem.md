# LR12 monitoring postmortem (training simulation)

> This document is a controlled educational simulation. It is not a report of a production incident.

## Incident summary

Pending the team baseline run. The completed version must name one concrete scenario from the LR12 plan, its policy version and the model/data artifacts used.

## Required timeline

| Time (UTC) | Event | Evidence |
|---|---|---|
|  | Reference/current window selected | input manifest |
|  | Schema and duplicate checks completed | validation report |
|  | Drift/delayed-quality calculation completed | monitoring JSON |
|  | Decision gate evaluated | policy rule and output |
|  | Owner response recorded | runbook reference |
|  | Recovery/next observation defined | follow-up evidence |

## Root cause and impact

To be filled from the selected controlled scenario. Do not infer a root cause from PSI alone. Separate data-quality failure, distribution drift, insufficient labels and actual model-quality degradation.

## Corrective actions

1. Preserve the exact policy, inputs, model version and output hashes.
2. Fix the responsible data or pipeline defect only in a separate change.
3. Re-run validation and monitoring with a new run ID.
4. Require human approval before any retraining or promotion.
5. Add a regression test for the discovered failure mode.

## Closure criteria

The simulation is complete only when the decision is reproduced from versioned inputs, the runbook action is documented, and the next observation window is explicitly defined.
