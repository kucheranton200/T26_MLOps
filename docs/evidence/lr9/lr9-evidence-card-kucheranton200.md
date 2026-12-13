# Evidence Card ЛР9 — Кучер Антон (@kucheranton200)

**Роль в ЛР9:** Evaluate & Quality gate owner  
**Команда:** team-2  
**Репозиторий:** https://github.com/kucheranton200/T26_MLOps  
**Ветка:** `lab9/kucheranton200-work`  
**Issue:** [#104](https://github.com/kucheranton200/T26_MLOps/issues/104)  
**Тег:** `lr9-v1` _(ставится координатором @GlooshSl после слияния всех PR ЛР9)_

---

## 1. Выполненные задачи (роль Evaluate & Quality gate owner)

| Задача | Файл | Назначение |
|---|---|---|
| ADR по границам стадий, retries и идемпотентности | `docs/adr/0005-orchestration-retries-idempotency.md` | Обоснование разделения `*_stage` и `@task`, запрета retry на data/quality errors, записи `04-evaluation.json` до `ValueError`, отказа от кэширования до доказательства идемпотентности |
| Стадия оценки и quality gate | `src/mlops_project/students/evaluate_gate.py` | Реализация `evaluate_stage` и `run_evaluate_task` (`retries=0`) с порогом `--minimum-macro-f1` и обязательным сохранением `04-evaluation.json` |
| Тесты quality gate | `tests/test_students_evaluate_gate.py` | Проверка прохождения gate (`minimum_macro_f1=0.40`), падения (`minimum_macro_f1=1.1`) с сохранением `04-evaluation.json` (`passed: false`) и CLI |
| CI smoke шаг | `.github/workflows/ci.yml` | Добавлен шаг `Smoke orchestration quality gate (LR9)` в `quality` job |

---

## 2. Локальная проверка и тесты

```bash
.venv/bin/ruff check .
.venv/bin/pytest -q
```

- `ruff check .` — `All checks passed!`
- `pytest -q` — `52 passed` (включая 2 новых теста в `tests/test_students_evaluate_gate.py`).

---

## 3. Failure-сценарий (`--minimum-macro-f1 1.1`)

В соответствии с разделом 5 плана `docs/plans/lr9-plan.md`:

- **Сценарий:** запуск `evaluate_stage` с недостижимым порогом `--minimum-macro-f1 1.1` на реальном наборе `data/students_sample.csv` (`early`, `seed=42`).
- **Наблюдаемое поведение:**
  ```text
  ERROR: Quality gate failed: macro_f1=0.738775 < minimum_macro_f1=1.100000
  EXIT_CODE: 1
  ```
- **Содержимое `04-evaluation.json`, записанного до выброса `ValueError`:**
  ```json
  {
    "stage": "evaluate",
    "model_path": "/tmp/lr9_fail_demo/models/lr9-model.skops",
    "minimum_macro_f1": 1.1,
    "macro_f1": 0.738775,
    "f1_dropout": 0.885496,
    "f1_enrolled": 0.468085,
    "f1_graduate": 0.862745,
    "weighted_f1": 0.813281,
    "n_test": 240,
    "passed": false
  }
  ```
- **Вывод:** отчёт `04-evaluation.json` формируется до ошибки, а `retries=0` обеспечивает немедленный отказ без бессмысленных повторов.
