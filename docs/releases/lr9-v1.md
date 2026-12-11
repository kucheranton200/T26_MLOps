# ЛР9 v1 — релизная записка (draft)

Проект: `kucheranton200/T26_MLOps`, вариант 10. Координатор: `@GlooshSl`.

## Цель релиза

Воспроизводимый локальный Prefect 3 flow `student-dropout-training` для цепочки `validate → preprocess → train → evaluate` с явным `--run-dir`, контролируемыми retries только для временного preprocess-сбоя, детерминированным quality gate и сохранением отчётов до ошибки.

## Собственная зона Release lead

- тесты чистых stage-функций, retry policy и quality gate;
- проверка порядка и содержимого stage-артефактов;
- проверка идемпотентности повторного запуска;
- release evidence, release note и подготовка следующего draft PR.

## Обязательные артефакты

| Артефакт | Статус |
|---|---|
| `01-validation.json`, `prepared.csv`, `03-training.json`, `04-evaluation.json` | ждут интеграции stage-владельцев |
| `run-summary.json` и два независимых run directory | ждут flow/train-владельца |
| тесты `tests/test_students_orchestration.py` | собственная зона, подготовить после фиксации публичного API |
| `docs/adr/0005-orchestration-retries-idempotency.md` | добавлен на командной ветке |
| `reports/prefect/lr9-success/` | не объявлять готовым без реального запуска |

## Gate перед `lr9-v1`

- все stage-артефакты созданы в новом `run-dir` и не перезаписывают другой запуск;
- повторный успешный запуск даёт одинаковые `prepared.csv` и метрики;
- transient failure повторяется только на `preprocess`, а contract/quality failure не retry-ятся;
- `04-evaluation.json` записан до `ValueError` при невыполнении порога;
- CI smoke и полный pytest зелёные;
- все личные evidence cards и независимое ревью актуальных HEAD готовы.

## Открытые зависимости

Результаты владельцев `validate`, `preprocess`, `train`, `evaluate` и CI не подменяются этой запиской. После их интеграции нужно обновить фактические commit SHA, run IDs, хэши и ссылки на reports.

Тег `lr9-v1` и merge в `main` запрещены до выпуска `lr8-v1` и прохождения всех перечисленных gates.
