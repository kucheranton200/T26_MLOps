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

## Сервис предсказаний и контракт API (ЛР7, версия `0.3.0`)

Сервис (`src/mlops_project/students/serve.py`, порт `8080`, вариант 10 — «Отчисление студентов») работает с жёстким контрактом данных и единым форматом ошибок.

### Эндпоинты и контракт
- `GET /healthz` — проверка живости процесса.
- `GET /readyz` — проверка готовности загруженной модели `skops`; при отсутствии модели возвращает `503` с `ErrorResponse` (`error_code="not_ready"`).
- `POST /predict` — предсказание риска отчисления (`Dropout`, `Enrolled`, `Graduate`) по 6 целым признакам ранней конфигурации (`Age`, `Gender`, `DaytimeAttendance`, `Scholarship`, `PrevGrade`, `AdmissionGrade`) без неизвестных полей (`extra="forbid"`), без неявного приведения типов (`strict=True`, строки `"19"`, `bool` и `float` отклоняются с `422`) и без признаков будущего (`Sem1*`, `Sem2*`, `Target`).
- `GET /metrics` — базовые технические метрики процесса и запросов.
- `GET /openapi.json` и `GET /docs` — спецификация OpenAPI версии `0.3.0` и Swagger UI.
- Заголовок `X-Request-ID` возвращается в ответе и совпадает с полем `request_id` в теле ответа и ошибок (`422` и `503`).

### Проверка OpenAPI и smoke-тестов
Экспорт схемы OpenAPI и запуск проверок:

```bash
python scripts/export_openapi.py --output reports/openapi/lr7-openapi.json
python -m ruff check .
python -m pytest -q
python scripts/api_contract_smoke.py --base-url [http://127.0.0.1:8080](http://127.0.0.1:8080) --output reports/api/lr7-contract-smoke.json
