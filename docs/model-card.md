# Model Card — Student Dropout Early-Warning Classifier (Variant 10)

## Model Details

- **Model name:** `student-dropout-early-logreg`
- **Model type:** `scikit-learn` `Pipeline` (`StandardScaler` + `LogisticRegression(C=1.0, class_weight="balanced", random_state=42)`)
- **Serialization format:** `skops` (`students/models/model.skops`, `pickle` is forbidden per ADR-0002)
- **Contract version:** `2.0.0` (`data/students_contract.json`)
- **Training dataset:** `data/students_sample.csv` (1200 synthetic rows, 960 train / 240 test stratified split, `seed=42`)
- **Dataset SHA-256:** `0c383e205124527cde0931896b8df7b67e8d33dbc799ea0b2b1d7cad2220c64c`
- **Owner:** Team 2 (`kucheranton200/T26_MLOps`)

## Intended Use

### Primary Users
- Academic advisors (кураторы учебных групп) and dean's office support staff who prioritize early academic tutoring and outreach.

### Prediction Moment and Input Features
- **Prediction moment:** `enrollment` (момент зачисления, до окончания 1-го семестра).
- **Features (early configuration, 6 integer fields):** `Age`, `Gender`, `DaytimeAttendance`, `Scholarship`, `PrevGrade`, `AdmissionGrade`.
- **Target classes:** `0` (`Dropout`), `1` (`Enrolled`), `2` (`Graduate`).
- **Decision role:** Advisory risk signal only — a human advisor reviews every alert before taking supportive action.

## Out-of-Scope

- **Automated disciplinary or admission decisions:** The model MUST NOT be used for automatic expulsion (отчисление), denial of enrollment (отказ в зачислении), or scholarship revocation without human review.
- **Real student production deployment without re-validation:** The model is trained strictly on a synthetic educational dataset (`data/students_sample.csv`) and is not validated on real university records.
- **Personal data (ПДн) processing or logging:** Student identifiers (`student_id`), names, tokens, passwords, and raw feature values are prohibited in application logs (`prohibited_log_fields`).
- **Late-semester feature leakage:** Semester grades (`Sem1*`, `Sem2*`) are intentionally excluded from the default `early` configuration because they are unavailable at enrollment.

## Metrics & Limitations

### Baseline & Early-Configuration Evaluation (`students/reports/metrics.json`)

| Variant | Prediction Moment | `macro_f1` | `f1_dropout` | `f1_enrolled` | `f1_graduate` | `weighted_f1` (ref) |
|---|---|---|---|---|---|---|
| Majority baseline | `none` | `0.243386` | `0.000000` | `0.000000` | `0.730159` | `0.419841` |
| LogReg (`early`, default) | `enrollment` | `0.738775` | `0.885496` | `0.468085` | `0.862745` | `0.813281` |
| LogReg (`late`, reference) | `after_sem2` | `0.988043` | `1.000000` | `0.971429` | `0.992701` | `0.991755` |

### Key Limitations and Fairness Disclaimer
- **Weakness on minority class `Enrolled`:** In the `early` configuration, `f1_enrolled = 0.468085` is noticeably lower than `f1_dropout` (`0.885496`) and `f1_graduate` (`0.862745`). Relying on `weighted_f1` alone would hide this weakness.
- **Synthetic educational slice:** Grouped evaluation is performed on the safe educational slice `DaytimeAttendance` (`0` vs `1`) under `governance/responsible_ai_policy.json`. **Educational slice on synthetic data; does not prove fairness.**
- **Small-group uncertainty:** Any segment with fewer than `minimum_group_rows` (10) observations must be marked `insufficient_sample` rather than treated as statistically significant.
- **Drift sensitivity:** Distribution shifts in `Age`, `PrevGrade`, `AdmissionGrade`, or attendance patterns require monitoring (`PSI`) and human `investigate` review before any retraining.
