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
- Docker Engine и Docker Compose v2 нужны для контейнерной части ЛР6; проверки Python до сборки образа запускаются без Docker.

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
python -m pip install -e ".[dev,tracking,orchestration]"
```

Linux или macOS:

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e ".[dev,tracking,orchestration]"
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

## Результаты сравнения (ЛР4, вариант 10 — «Отчисление студентов»)

### Условия и точка отсчёта
* **Основная метрика:** `macro-F1` (дополнительно логируются `f1_dropout`, `f1_enrolled`, `f1_graduate`; `weighted-F1` используется только справочно).
* **Точка отсчёта (baseline):** константный прогноз мажоритарного класса (`Graduate`, доля $p = 0{,}573$), теоретическое значение `macro-F1` $\approx 0{,}243$.
* **Оценка разброса:** бутстреп по тестовой выборке (**1000 повторов** с возвращением), 95 %-й доверительный интервал и парная разность между конфигурациями.
* **Число попыток / запусков в эксперименте (`student-dropout`):** 3 запуска (`baseline-majority-seed42`, `logreg-early-seed42`, `logreg-late-seed42`) на единой версии данных `data/students_sample.csv` (SHA-256 `3128fe6b8c6e7cd67d34597fe14b87312a56461a2531585d8f6bf285e849eadb`).

### Таблица сравнения конфигураций

| Вариант / запуск | Конфигурация признаков (`prediction_moment`) | `macro-F1` (95 % ДИ) | `f1_dropout` | `f1_enrolled` | `f1_graduate` | `weighted-F1` (справочно) |
|---|---|---|---|---|---|---|
| `baseline-majority-seed42` | baseline (`none`) | `0.243` (`[0.228; 0.259]`) | `0.000` | `0.000` | `0.730` | `0.420` |
| `logreg-early-seed42` | ранняя (`enrollment`) | `0.739` (`[0.680; 0.793]`) | `0.885` | `0.468` | `0.863` | `0.813` |
| `logreg-late-seed42` | поздняя (`after_sem2`) | `0.988` (`[0.970; 1.000]`) | `1.000` | `0.971` | `0.993` | `0.992` |

Парная разность (`late` минус `early`) по `macro-F1` (95 % ДИ): `0.251` (`[0.195; 0.310]`, ширина интервала `0.115`).

### Два вывода по результатам сравнения
1. **Лучшее качество:** наибольший `macro-F1` показала конфигурация `logreg-late-seed42` (`0.988`, 95 % ДИ `[0.970; 1.000]`) против `0.739` у `logreg-early-seed42` и `0.243` у `baseline-majority-seed42`. Парная разница `late` минус `early` составляет `0.251` (95 % ДИ `[0.195; 0.310]`) и **превышает** ширину 95 %-го бутстреп-интервала разницы (`0.115`), то есть выигрыш поздней конфигурации устойчив относительно разброса оценки.
2. **Пригодно для раннего сигнала:** **Ранняя конфигурация (`early`, признаки этапа `enrollment`)** — она опирается только на данные, доступные при зачислении студента, поэтому подходит для раннего выявления группы риска куратором (при этом по умолчанию в `main` закреплена ранняя конфигурация согласно ADR 0003, а поздняя конфигурация оценивается с учётом цены раннего прогноза).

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
python scripts/api_contract_smoke.py --base-url http://127.0.0.1:8080 --output reports/api/lr7-contract-smoke.json
```

Установить зависимости для локальных проверок: `python -m pip install -e ".[dev,tracking]"`.
Приложение доступно как `mlops_project.students.serve:app`; штатный запуск
`python -m mlops_project.students.serve` использует Uvicorn, порт 8080.
Для локальной модели задайте `MODEL_PATH=students/models/model.skops`;
в Compose артефакт создаётся внутри стадии quality и переносится в runtime.

Диапазоны API соответствуют контракту 2.0.0: Age 16–99, PrevGrade и
AdmissionGrade 100–185; остальные три поля — целые 0/1. Тест OpenAPI сверяет
эти ограничения с файлом контракта. `predicted_class` остаётся строкой.
`/metrics` возвращает JSON-счётчик `requests_total`; Prometheus — этап ЛР11.
X-Request-ID принимает 1–128 ASCII-символов `[A-Za-z0-9._:-]`, иначе создаётся UUID.

Модель загружается один раз при ASGI startup и освобождается при shutdown.
Отсутствующий файл даёт readiness/predict 503; повреждённый или содержащий
недоверенные skops-типы артефакт останавливает запуск. JSON-ошибки не раскрывают
пути файлов, входные значения и stack trace. Проверки TestClient используют
временные модели без Docker и сетевого порта. Исторический mock-отчёт #101
хранится отдельно в `reports/api/fixtures/` и не является runtime-доказательством.

### Подготовка двух кандидатов
Создание двух моделей-кандидатов используя prefect:

```bash
python -m mlops_project.students.orchestration \
    --data data/students_sample.csv \
    --contract data/students_contract.json \
    --run-dir students/reports/prefect/lr10-run-a \
    --model students/models/lr10-a.skops \
    --C 1.0
python -m mlops_project.students.orchestration \
    --data data/students_sample.csv \
    --contract data/students_contract.json \
    --run-dir students/reports/prefect/lr10-run-b \
    --model students/models/lr10-b.skops \
    --C 0.5
```

## Training–serving parity (ЛР13)

| Feature | Type | Units | Transformation | Offline (training / batch) | Online (inference) | Freshness / as-of | Contract |
|---|---|---|---|---|---|---|---|
| `Age` | int | 16–99 | identity | `students_sample.csv` → `preprocess` | `POST /predict`, `Age` | значение из запроса | `students_contract 2.0.0` |
| `Gender` | int | 0/1 | identity | то же | `POST /predict`, `Gender` | значение из запроса | `students_contract 2.0.0` |
| `DaytimeAttendance` | int | 0/1 | identity | то же | `POST /predict`, `DaytimeAttendance` | значение из запроса | `students_contract 2.0.0` |
| `Scholarship` | int | 0/1 | identity | то же | `POST /predict`, `Scholarship` | значение из запроса | `students_contract 2.0.0` |
| `PrevGrade` | int | 100–185 | identity | то же | `POST /predict`, `PrevGrade` | значение из запроса | `students_contract 2.0.0` |
| `AdmissionGrade` | int | 100–185 | identity | то же | `POST /predict`, `AdmissionGrade` | значение из запроса | `students_contract 2.0.0` |
| `prev_sem_approved_ratio` | float | [0,1] | identity | `point_in_time_join` (as-of) | `get_online_features(student_id, t)` | `feature_time ≤ t`, `available_time ≤ t`, `age ≤ 48 ч` | `feature_contract lr13-v1` |
| `prev_sem_avg_grade` | float | [0,5] | identity | `point_in_time_join` (as-of) | `get_online_features(student_id, t)` | `feature_time ≤ t`, `available_time ≤ t`, `age ≤ 48 ч` | `feature_contract lr13-v1` |
