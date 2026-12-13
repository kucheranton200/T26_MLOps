# План ЛР9: Оркестрация обучения и обработка отказов (вариант 10, «Отчисление студентов»)

Координатор (Release lead): @GlooshSl  
Репозиторий команды: https://github.com/kucheranton200/T26_MLOps  
Контрольная точка: tag `lr9-v1`  
Внутренний срок команды: ориентировочно 4–7 дней после закрытия ЛР8 (`lr8-v1`).  
Основа: методичка «Лабораторная работа 9. Оркестрация обучения и обработка отказов» (учебный год 2026–2027) и спецификация варианта 10.

---

## 1. Цель и границы работы

Преобразовать обучение модели варианта 10 в наблюдаемый и параметризованный **Prefect 3** flow (`student-dropout-training`: `validate -> preprocess -> train -> evaluate`), разделив чистые stage-функции и код оркестрации, обеспечив идемпотентные каталоги запусков, осмысленные `retries` только для временных сбоев, детерминированный quality gate и сохранение отчётов до возбуждения ошибки.

### Командный результат (по методичке, раздел 3)

1. Prefect 3 flow `student-dropout-training` (`src/mlops_project/students/orchestration.py`).
2. Tasks: `validate`, `preprocess`, `train`, `evaluate` поверх чистых функций `*_stage`.
3. Явные CLI-параметры: пути к данным, контракту, `--run-dir`, `--model`, гиперпараметры и `--minimum-macro-f1`.
4. `retry policy` (2 повтора) только для стадии `preprocess` и отсутствие retries у детерминированных gates (`validate`, `evaluate`).
5. Каталоги минимум двух запусков: успешного (`reports/prefect/lr9-success`) и контролируемых отказов (`lr9-retry-*`, `lr9-quality-fail`).
6. JSON-отчёты каждой стадии (`01-validation.json`, `prepared.csv`, `03-training.json`, `04-evaluation.json`) и `run-summary.json`.
7. Тесты чистых stage-функций, retry policy и отрицательного quality gate (`tests/test_students_orchestration.py`).
8. CI smoke запуска flow в `.github/workflows/ci.yml`.
9. Issue, PR в `lab9/<логин>-work`, ревью, evidence cards, аннотированный tag `lr9-v1`.

### Что не входит в ЛР9

- Prefect Cloud / внешний production-сервер оркестратора (flow работает локально с ephemeral API);
- MLflow Model Registry и promotion между стадиями (ЛР10);
- кэширование результатов задач по умолчанию (отключено намеренно, чтобы доказать идемпотентность).

### Что меняем и что нет

| Категория | Что |
|---|---|
| Не меняем | Корневой конвейер ЛР3 (`flights`), HTTP-сервис ЛР7 (`serve.py`), эталонный датасет `data/students_sample.csv` и контракт `data/students_contract.json`, теги `lr3-v1`..`lr8-v1` |
| Меняем только добавлением | `pyproject.toml` (extra `orchestration`: `prefect>=3.8,<4`), `.gitignore` (временные каталоги/маркеры Prefect, если нужно), `.github/workflows/ci.yml` (шаг flow smoke), `README.md` (команды запуска Prefect flow) |
| Новое | `src/mlops_project/students/orchestration.py`, `tests/test_students_orchestration.py`, отчёты в `reports/prefect/lr9-success/`, `docs/adr/`, `docs/releases/lr9-v1.md`, `docs/evidence/lr9/` |

---

## 2. Роли команды (ротация относительно ЛР8)

В ЛР8: `@GlooshSl` (Release lead & Artifacts), `@kucheranton200` (Quality job), `@kerty0` (Container job), `@Vikabh` (Branch rules & Security), `@Z0rko32` (CI contract tests). В ЛР9 роли ротируются:

| Роль в ЛР9 | Ответственный | Отличие от ЛР8 и зона ответственности |
|---|---|---|
| Release lead & Orchestration tests owner | @GlooshSl | План, тесты чистых stage-функций, quality gate и retry policy (`tests/test_students_orchestration.py`), релизная записка, тег `lr9-v1`, черновик ЛР10 |
| Validate & Data contract owner | @Vikabh | Чистая `validate_stage` и Prefect task `validate`, запись `01-validation.json`, отсутствие retries на ошибке контракта |
| Preprocess & Idempotency owner | @kerty0 | Extra `orchestration` в `pyproject.toml`, `preprocess_stage` + task `preprocess` (`retries=2`, `--simulate-transient-failure`), идемпотентность `prepared.csv` |
| Train & Parameters owner | @Z0rko32 | `train_stage` + task `train` (`skops`, `03-training.json`), сборка `run-summary.json`, CLI и `README.md` |
| Evaluate & Quality gate owner | @kucheranton200 | `evaluate_stage` + task `evaluate` (`--minimum-macro-f1`, запись `04-evaluation.json` до `ValueError`), ADR по retries/идемпотентности, CI smoke шаг |

---

## 3. Таблица задач

Ветки: `lab9/<логин>-work` от `main` после тега `lr8-v1`.

| № | Задача | Ответственный | Файлы | Ревью | Срок | Готово, когда |
|---|---|---|---|---|---|---|
| 0 | Предусловия | вся команда | - | - | D1 | `main` на `lr8-v1`, `prefect version` работает локально |
| 1 | План ЛР9 | @GlooshSl | `docs/plans/lr9-plan.md` | @kucheranton200, @Z0rko32 | D1 | Draft PR открыт в ЛР8, влит после `lr8-v1`, созданы issue |
| 2 | Extra `orchestration` и `preprocess_stage` | @kerty0 | `pyproject.toml`, `src/mlops_project/students/orchestration.py` | @Z0rko32 | D2 | `pip install -e ".[dev,orchestration]"` ставит Prefect 3.8+; `preprocess` имеет `retries=2` и `--simulate-transient-failure` |
| 3 | ADR «Граница стадий, retries и идемпотентность» | @kucheranton200 | `docs/adr/NNNN-orchestration-retries-idempotency.md` | @GlooshSl | D2 | Обоснованы разделение `*_stage` и `@task`, запрет retry на data/quality errors, отказ от cache до доказательства идемпотентности |
| 4 | `validate_stage` и task `validate` | @Vikabh | `src/mlops_project/students/orchestration.py` | @kerty0 | D2 | Записывает `01-validation.json`, при ошибке контракта падает без повторов |
| 5 | `train_stage`, flow и `run-summary.json` | @Z0rko32 | `src/mlops_project/students/orchestration.py`, `README.md` | @Vikabh, @GlooshSl | D3 | Flow `student-dropout-training` запускается через CLI с явными параметрами, пишет `03-training.json` и `run-summary.json` |
| 6 | `evaluate_stage`, quality gate и CI smoke | @kucheranton200 | `src/mlops_project/students/orchestration.py`, `.github/workflows/ci.yml` | @Z0rko32 | D3 | `evaluate` сначала пишет `04-evaluation.json` (`passed: false`), затем кидает `ValueError` при `macro_f1 < minimum_macro_f1`; CI крутит smoke flow |
| 7 | Тесты оркестрации | @GlooshSl | `tests/test_students_orchestration.py` | @Z0rko32, @kucheranton200 | D3 | Покрыты все 7 обязательных тестов (раздел 17 методички): 4 stage artifacts, seed, 4 метрики, `ValueError` при пороге 1.1, report до ошибки, `retries=2` |
| 8 | Успешный запуск и артефакты | @Z0rko32, @GlooshSl | `reports/prefect/lr9-success/` | @kucheranton200 | D4 | Повторный запуск с теми же параметрами даёт идентичный SHA-256 `prepared.csv` и метрики |
| 9 | Индивидуальные failure-сценарии | вся команда | отдельные `--run-dir` (не коммитятся лишние модели) | другой участник | D4 | Каждый воспроизвёл свой сценарий (раздел 5), зафиксировал run ID, первую failed task, тип ошибки и восстановление |
| 10 | Ревью, релизная записка и evidence cards | @GlooshSl, все | `docs/releases/lr9-v1.md`, `docs/evidence/lr9/lr9-evidence-card-<логин>.md` | взаимное ревью | D4 | Заполнены все поля раздела 20 методички |
| 11 | Тег `lr9-v1`, Release, ДО.СКИФ, черновик ЛР10 | @GlooshSl, все | `main`, `lab10/glooshsl-work` | - | D4 | Тег на `main`, Release опубликован, ссылки сданы, Draft PR ЛР10 открыт |

---

## 4. Договорённости по интерфейсу

Граф зависимостей:
`data + contract` → `validate` (`01-validation.json`) → `preprocess` (`prepared.csv`) → `train` (`03-training.json` + `model.skops`) → `evaluate` (`04-evaluation.json`) → `run-summary.json`.

Команда запуска (PowerShell):

```powershell
python -m mlops_project.students.orchestration `
  --data data/students_sample.csv `
  --contract data/students_contract.json `
  --run-dir reports/prefect/lr9-success `
  --model students/models/lr9-model.skops `
  --feature-config early `
  --random-state 42 `
  --minimum-macro-f1 0.40
```

---

## 5. Индивидуальные failure-сценарии (раздел 18 методички)

| Участник | Сценарий | Ожидаемая task | Ожидаемое поведение |
|---|---|---|---|
| @kerty0 | `--simulate-transient-failure` | `preprocess` | `OSError` + marker `.retry-once`, `Retrying` → `Completed` |
| @kucheranton200 | `--minimum-macro-f1 1.1` | `evaluate` | `04-evaluation.json` (`passed=false`) записан до ошибки, `Failed` без retry |
| @Vikabh | Отсутствующий столбец во временном CSV | `validate` | `Failed` без retry, диагностика в `01-validation.json` |
| @Z0rko32 | Недоступный путь `--model` (несуществующая/запрещённая директория) | `train` | `Failed`, `evaluate` не запускается (`Skipped`/не стартует) |
| @GlooshSl | Неверный тип параметра (`--random-state abc`) | CLI / flow validation | Запуск отклонён до обработки стадий |

---

## 6. Порядок слияния PR

| Очередь | Что вливается | Кто | Зависит от |
|---|---|---|---|
| 1 | План ЛР9 | @GlooshSl | тег `lr8-v1` |
| 2 | `pyproject.toml` (`orchestration`), ADR, базовый каркас `orchestration.py` (`validate`, `preprocess`) | @kerty0, @kucheranton200, @Vikabh | №1 |
| 3 | `train_stage`, `evaluate_stage`, `run-summary.json`, `README.md`, CI smoke | @Z0rko32, @kucheranton200 | №2 |
| 4 | `tests/test_students_orchestration.py`, артефакты `lr9-success`, записка, evidence cards | @GlooshSl, вся команда | №3 |

---

## 7. График выполнения (D1–D4)

| День | Контрольное событие | Ответственные |
|---|---|---|
| **D1** | План ЛР9 влит, созданы issue, проверен Prefect 3 | @GlooshSl, все |
| **D2** | Extra `orchestration`, ADR, `validate_stage`, `preprocess_stage` | @kerty0, @kucheranton200, @Vikabh |
| **D3** | `train_stage`, `evaluate_stage`, `run-summary.json`, тесты и CI smoke | @Z0rko32, @kucheranton200, @GlooshSl |
| **D4** | Failure-сценарии, ревью, `lr9-v1` записка, evidence cards, тег `lr9-v1`, Draft PR ЛР10 | вся команда, @GlooshSl |

---

## 8. Сдача в ДО.СКИФ

Регламент как в ЛР5–ЛР8: единая ветка `lab9/<логин>-work` → PR в `main` → CI + ревью → слияние в `main` → ссылка в ДО.СКИФ.

---

## 9. Адаптация под вариант 10

- Вместо `flight-delay-training` и `ROC AUC` используется flow `student-dropout-training` и gate по **`--minimum-macro-f1`** (основная метрика по ADR 0002).
- Модель сохраняется в формате **`skops`** (вместо `joblib`).

---

## 10. Стоп-факторы методички (самопроверка перед тегом `lr9-v1`)

- Вся логика засунута в один `@flow` без чистых `*_stage` функций;
- Детерминированный отказ (контракт или quality gate) обёрнут в `retries`;
- `evaluate` падает до записи `04-evaluation.json`;
- В параметрах CLI или логах передаются секреты / полный датасет;
- Используется общий перезаписываемый `latest/` без явного `--run-dir`.

---

## 11. Отклонения от плана

| Дата | Задача | Было | Стало | Причина | Кто согласовал |
|---|---|---|---|---|---|
| | | | | | |
