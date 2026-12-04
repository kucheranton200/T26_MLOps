# Evidence Card ЛР4 — Кучер Антон (@kucheranton200)

**Роль в ЛР4:** Repository administrator  
**Команда:** team-2  
**Репозиторий:** https://github.com/kucheranton200/T26_MLOps  
**Ветки:** `lr4-base`, `lab4/gitignore-mlflow`, `lab4/compare-runs`  
**Issues:** [#62](https://github.com/kucheranton200/T26_MLOps/issues/62), [#63](https://github.com/kucheranton200/T26_MLOps/issues/63), [#90](https://github.com/kucheranton200/T26_MLOps/issues/90), [#93](https://github.com/kucheranton200/T26_MLOps/issues/93)  
**Pull Requests:** [#64](https://github.com/kucheranton200/T26_MLOps/pull/64), [#91](https://github.com/kucheranton200/T26_MLOps/pull/91)  
**Тег:** `lr4-v1` _(ставится координатором @GlooshSl после слияния всех PR ЛР4)_

---

## 1. Выполненные задачи (роль Repository administrator)

| Задача | Артефакт / Ветка | Issue / PR | Назначение |
|---|---|---|---|
| Ветка `lr4-base` | `lr4-base` (от `c0283a6`) | [#62](https://github.com/kucheranton200/T26_MLOps/issues/62) | Базовая ветка до слияния плана ЛР4 (не удаляется и не двигается) |
| `.gitignore` для MLflow | `.gitignore` | [#63](https://github.com/kucheranton200/T26_MLOps/issues/63) / [#64](https://github.com/kucheranton200/T26_MLOps/pull/64) | Исключены `mlflow.db`, `mlruns/`, `mlartifacts/`, `students/reports/run.json` |
| Скрипт сравнения запусков и бутстреп | `scripts/compare_runs.py`, `tests/test_compare_runs.py` | [#90](https://github.com/kucheranton200/T26_MLOps/issues/90) / [#91](https://github.com/kucheranton200/T26_MLOps/pull/91) | Запрос `mlflow.search_runs`, 1000-повторный бутстреп 95%-интервалов `macro_f1` и `f1_dropout`, парный бутстреп разности (`late - early`), Markdown-отчёт |
| Повтор лучшего запуска на чистом клоне | — | [#93](https://github.com/kucheranton200/T26_MLOps/issues/93) | Проверка воспроизводимости `dvc repro students/dvc.yaml`, `dvc status`, `git ls-files --eol` и совпадения `macro_f1` |

---

## 2. Локальная проверка и тесты

```bash
.venv/bin/ruff check .
.venv/bin/pytest -q
```

- `ruff check .` — `All checks passed!`
- `pytest -q` — `45 passed` (включая 4 теста в `tests/test_compare_runs.py`, проверяющих бутстреп, парную разность, Markdown-форматирование и сквозную интеграцию с `mlflow.search_runs`).
- `git ls-files --eol | grep -i crlf` — пустой вывод (CRLF в отслеживаемых файлах отсутствует).

---

## 3. Сквозной прогон и повтор лучшего запуска (с временным моком конфига)

Так как на момент выполнения задачи файлы `students/params.yaml` и `students/dvc.yaml` (задача `@kerty0`) ещё не влиты в `main`, сквозной прогон `compare_runs.py` и повтор лучшего запуска на чистом клоне выполнены во временных директориях с локальным моком `students/params.yaml` и `students/dvc.yaml` на реальном наборе `data/students_sample.csv` (`data_sha256`: `0c383e205124527cde0931896b8df7b67e8d33dbc799ea0b2b1d7cad2220c64c`):

```text
### Сравнение запусков (MLflow + бутстреп по тесту)

| Run | feature_set | prediction_moment | macro-F1 (95% CI) | F1 Dropout (95% CI) | F1 Enrolled | F1 Graduate | weighted-F1 (ref) |
|---|---|---|---|---|---|---|---|
| `baseline-majority-seed42` | `none` | `none` | 0.243 [0.228; 0.259] | 0.000 [0.000; 0.000] | 0.000 | 0.730 | 0.420 |
| `logreg-early-seed42` | `early` | `enrollment` | 0.739 [0.680; 0.793] | 0.885 [0.816; 0.939] | 0.468 | 0.863 | 0.813 |
| `logreg-late-seed42` | `late` | `after_sem2` | 0.988 [0.970; 1.000] | 1.000 [1.000; 1.000] | 0.971 | 0.993 | 0.992 |

- `data_sha256` (совпадает для всех запусков): `0c383e205124527cde0931896b8df7b67e8d33dbc799ea0b2b1d7cad2220c64c`
- Число бутстреп-повторов: `1000`

### Парный бутстреп разности (`late - early`)

| Метрика | Early | Late | Разность (Late - Early) | 95% CI разности | Ширина CI | Значимо (0 вне CI) |
|---|---|---|---|---|---|---|
| macro-F1 | 0.739 | 0.988 | +0.249 | [+0.195; +0.310] | 0.115 | Да |
| F1 Dropout | 0.885 | 1.000 | +0.115 | [+0.061; +0.184] | 0.123 | Да |
```

На чистом клоне подтверждено:
- `dvc repro students/dvc.yaml` отрабатывает с нуля; повторный запуск пропускает все стадии (`Data and pipelines are up to date.`).
- `dvc status students/dvc.yaml` пуст (`Data and pipelines are up to date.`).
- `logreg-late-seed42` с собственным `mlflow.db` воспроизводит `macro_f1 = 0.988043` (`0.988 [0.970; 1.000]`).
