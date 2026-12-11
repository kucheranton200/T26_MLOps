# Релизная записка ЛР4: lr4-v1

Команда: 2  
Репозиторий: https://github.com/kucheranton200/T26_MLOps  
Контрольная точка: tag `lr4-v1`  
Ответственный за выпуск: @GlooshSl  
Срок сдачи по плану: чт 05.11.2026 (фактически выпуск подготовлен после срока; таблица отклонений в `docs/plans/lr4-plan.md`).

---

## Что выпущено

Изолированный воспроизводимый конвейер для варианта 10 («Отчисление студентов») в каталоге `students/` и модулях `src/mlops_project/students/`, построенный рядом с конвейером ЛР3 без изменения корневых файлов `flights`:

- детерминированный генератор и синтетический датасет `data/students_sample.csv` (1200 строк);
- контракт данных v2.0.0 (`data/students_contract.json`) и автотесты валидации;
- 5-стадийный DVC-конвейер (`students/dvc.yaml`: `validate` → `preprocess` → `split` → `train` → `evaluate`) с параметрами в `students/params.yaml` и двумя конфигурациями признаков (`early` и `late`);
- обучение `majority` и `logreg` (`StandardScaler` + `LogisticRegression(class_weight="balanced")`) с сериализацией в `skops` (без `pickle`) и опциональным журналированием в MLflow (`--mlflow`);
- скрипт сравнения запусков с бутстрепом (`scripts/compare_runs.py`, 1000 повторов);
- отчёт сравнения конфигураций `docs/reports/feature-configs.md` (закрывает недостающие шаги варианта 10 из ЛР3).

---

## Данные

- Файл: `data/students_sample.csv` (1200 строк, 13 целочисленных столбцов, строгий LF).
- SHA-256: `0c383e205124527cde0931896b8df7b67e8d33dbc799ea0b2b1d7cad2220c64c`, размер 39503 байта.
- Классы `Target`: `0` Dropout (28,4%), `1` Enrolled (14,3%), `2` Graduate (57,3%).
- Набор полностью синтетический (`scripts/generate_students.py`, `seed=42`). Контракт: `data/students_contract.json` (v2.0.0), все 42 проверки `validate_data` пройдены (`PASSED`).

---

## Сравнение конфигураций (`students/reports/metrics.json`)

| Конфигурация | `macro_f1` | `f1_dropout` | `f1_enrolled` | `f1_graduate` | `weighted_f1` | `n_test` |
|---|---|---|---|---|---|---|
| Baseline (majority, теор.) | `≈ 0.243` | `—` | `—` | `≈ 0.729` | `—` | `240` |
| `early` (по умолчанию в `main`) | `0.738775` | `0.885496` | `0.468085` | `0.862745` | `0.813281` | `240` |
| `late` (`after_sem2`) | `0.988043` | `1.000000` | `0.971429` | `0.992701` | `0.991755` | `240` |

Подробности и вывод `dvc metrics diff`: [docs/reports/feature-configs.md](../reports/feature-configs.md).
- **Лучшее качество:** `late` (`+0.24927` по `macro_f1`).
- **Пригодно для раннего сигнала:** `early` (доступно при зачислении, без признаков 1–2 семестров).

---

## Проверка воспроизводимости

Выполнено на Windows (PowerShell, Python 3.12.10, `core.autocrlf=false`):

```powershell
python -m pip install -e ".[dev,data,tracking]"
python -m ruff check .
python -m pytest -q
dvc repro students/dvc.yaml
dvc repro students/dvc.yaml
dvc status students/dvc.yaml
```

Результат:
- `ruff check .` — `All checks passed!`;
- `pytest -q` — `50 passed` (включая `skops` и `mlflow` тесты);
- первый `dvc repro students/dvc.yaml`: пройдены все 5 стадий, `macro_f1 = 0.738775`;
- второй `dvc repro students/dvc.yaml`: все 5 стадий пропущены (`Data and pipelines are up to date.`);
- смена `features.config` (`early` → `late`) перезапускает `preprocess`–`evaluate` и корректно пропускает `validate`.

---

## Ограничения и утечки данных

- Данные синтетические, выводы о реальных студентах не делаются.
- `Target` строго исключён из признаков; `StandardScaler` обучается внутри `Pipeline` только на train (`960` строк) и сохраняется в `model.skops` (без `pickle`).
- При локальном запуске на Windows `git status` может показывать изменение `students/dvc.lock` или `students/reports/validation.json` из-за особенностей окончаний строк/платформенного хэша при совпадающих метриках.

---

## Отклонения от плана

1. Сдача переведена с «сводных PR через cherry-pick» на единую рабочую ветку участника со влитием PR в `main` (требование преподавателя Ирины).
2. Зафиксирован фактический SHA-256 сгенерированного `data/students_sample.csv` (`0c383e20...`, 39503 байта).
3. Часть PR по ЛР5 (`#125`, `tests/conftest.py`) и ЛР6 (`#98`, `#130`, `Dockerfile`, `.dockerignore`) была влита в `main` до выпуска тега `lr4-v1`; на изолированный конвейер `students/` и проверки ЛР4 это не повлияло.
4. Оставшиеся задачи Release lead (отчёт `feature-configs.md`, записка, evidence card) вынесены в отдельный PR из ветки `lab4/glooshsl-release` после слияния PR `#66`.

Подробности: `docs/plans/lr4-plan.md`.

---

## Состав работы (основные PR ЛР4)

| Часть | Автор | PR / Issue |
|---|---|---|
| План ЛР4 | @GlooshSl | PR #59 (issue #58) |
| `.gitignore` для MLflow | @kucheranton200 | PR #64 (issue #63) |
| Генератор, набор `students_sample.csv`, обновление плана | @GlooshSl | PR #66 (issue #65) |
| Стадии `students/*`, MLflow, тесты | @Z0rko32 | PR #73 (issue #72) |
| ADR 0002/0003, карточка данных, README, evidence card | @Vikabh | PR #71 (issue #70) |
| Extra `tracking`, контракт v2.0.0, `students/dvc.yaml`, CI | @kerty0 | PR #86, #89, #114, #128 |
| Скрипт сравнения `compare_runs.py`, бутстреп, evidence card | @kucheranton200 | PR #91 (issue #90) |
| Отчёт `feature-configs.md`, записка `lr4-v1.md`, evidence card, тег | @GlooshSl | этот PR |
