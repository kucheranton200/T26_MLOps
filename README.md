# MLOps: учебный проект команды 2

Учебный ML-проект курса «Управление процессами машинного обучения (MLOps)».
Тема проекта: Система рекомендаций
Описание: MLOps система для рекомендации товаров/контента пользователям

* Бахарева Виктория,
* Глущенко Вячеслав,
* Кабаков Григорий,
* Кныш Радион,
* Кучер Антон  teamLead

- Git
- Python 3.12 (версия зафиксирована в `.python-version`)
- Docker пока не требуется

## Установка

Клонирование:

```bash
git clone https://github.com/kucheranton200/T26_MLOps.git
cd T26_MLOps
```

Windows PowerShell:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -e ".[dev,tracking]"
```

Linux или macOS:

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e ".[dev,tracking]"
```

## Проверки

```bash
python -m ruff check .
python -m pytest -q
```

## Воспроизведение

```bash
python -m dvc repro
```

Создаст:
```bash
# validate ──→ preprocess ──→ split ──→ train ──→ evaluate
#     │            │            │         │          │
#  lr3.json   processed.csv  X_train  model.pkl  metrics.json
#                            X_test
#                            y_train
#                            y_test
#                            scaler.pkl
```

## Данные и проверка качества

Происхождение, состав и ограничения набора: [docs/data-card.md](docs/data-card.md).
Машинный контракт данных: [data/students_contract.json](data/students_contract.json).

Проверка данных (код завершения 0 только для корректного набора):

```bash
python -m mlops_project.validate_data --data data/<файл>.csv --contract data/contract.json --report reports/validation/lr2.json
```

В PowerShell команду можно записать в одну строку, как выше. Отчёт содержит версию контракта,
SHA-256 проверенного файла, число строк и результаты отдельных проверок.

Тесты контракта и линтер:

```bash
python -m pytest -q tests/test_data_contract.py
python -m ruff check src tests
```

## Версионирование контракта

| Изменение | Версия |
|---|---|
| Исправление описания без изменения проверки | patch |
| Совместимое добавление необязательного поля | minor |
| Удаление или переименование поля, смена типа или смысла | major |

## Отчёты валидации

Отчёты `reports/validation/*.json` хранятся в Git. Отчёт создаётся командой выше и также сохраняется как артефакт CI. Воспроизвести его по tag `lr2-v1` можно запуском этой же команды.

## Какие данные нельзя добавлять в Git

Полные закрытые или лицензионно ограниченные наборы, персональные данные, секреты и токены,
выгрузки с неизвестным происхождением, воспроизводимые обработанные копии (`data/raw/`,
`data/processed/`). В репозитории хранится только разрешённый обезличенный образец.

## Структура

```
.github/        шаблоны issue и PR, CI workflow
data/           контракт данных и разрешённый образец (data/raw и data/processed не в Git)
docs/           ADR, карточка данных, evidence cards, роли команды
reports/        отчёты валидации
src/            исходный код пакета mlops_project
tests/          тесты
```

## Как работать с репозиторием

Правила веток, commit, pull request и review: [CONTRIBUTING.md](CONTRIBUTING.md).

---

## Итоговый сводный отчёт проекта (Вариант 10 — «Отчисление студентов»)

### Задача и архитектура
Проект реализует полный жизненный цикл ML-модели прогнозирования риска отчисления студентов (`Target`: `0=Dropout`, `1=Enrolled`, `2=Graduate`) с разделением на:
- **Данные и контракты:** [data/students_contract.json](data/students_contract.json), [data/students_sample.csv](data/students_sample.csv) (синтетический набор, 1200 строк).
- **Воспроизводимый конвейер и эксперименты:** `src/mlops_project/students/` (`preprocess`, `split_data`, `train`, `evaluate`), сериализация моделей строго в `skops` (без `pickle`), отслеживание в MLflow (`student-dropout`, `team-2-students-dropout-classifier`), сравнение с бутстрепом в [scripts/compare_runs.py](scripts/compare_runs.py).
- **Контейнеризация и API:** HTTP-сервис на порту `8080` (`/healthz`, `/readyz`, `/predict`, `/metrics`, OpenAPI `0.3.0`), строгая валидация ранних признаков (`Age`, `Gender`, `DaytimeAttendance`, `Scholarship`, `PrevGrade`, `AdmissionGrade`), запуск от non-root с `read_only: true`.
- **Качество, мониторинг и управление:** CI gates (`ruff`, `pytest`, DVC), оркестрация и quality gate (`--minimum-macro-f1`), Prometheus/Grafana алерты, PSI/mature-cohort мониторинг, point-in-time feature join (TTL 48ч), Responsible AI и release-политика ([release/release_policy.json](release/release_policy.json)).

### Quick Start
```bash
python -m pip install -e ".[dev,tracking]"
python -m ruff check .
python -m pytest -q
```

### Ограничения и Rollback
- Модель обучена на синтетических данных и предназначена только для учебного раннего сигнала (`enrollment`), а не для автоматического отчисления без участия куратора.
- При деградации качества в production alias `champion` в MLflow Model Registry откатывается на `previous_champion_version` без переобучения модели, с последующей проверкой `/readyz` и `/predict`.

### Вклад команды (team-2)
- **@kucheranton200 (Team Lead):** структура репозитория, CI/CD gates, `.gitignore`/`.dockerignore`, скрипт сравнения и бутстрепа, HTTP/integration smoke, quality/monitoring/PIT/governance модули и итоговый README.
- **@GlooshSl (Release Lead):** координация планов ЛР1–ЛР16, генератор данных, релизные записки, теги и манифесты.
- **@Z0rko32:** валидатор данных, стадии конвейера `students/`, модели и тесты.
- **@kerty0:** окружение, зависимости, контракты данных, тесты API и сборки.
- **@Vikabh:** карточки данных/модели, ADR, анализ рисков и отчёты.
