# План ЛР8: Непрерывная интеграция и quality gates (вариант 10, «Отчисление студентов»)

Координатор (Release lead): @GlooshSl  
Репозиторий команды: https://github.com/kucheranton200/T26_MLOps  
Контрольная точка: tag `lr8-v1`  
Внутренний срок команды: ориентировочно 4–7 дней после закрытия ЛР7 (`lr7-v1`).  
Основа: методичка «Лабораторная работа 8. Непрерывная интеграция и quality gates» (учебный год 2026–2027) и спецификация варианта 10.

---

## 1. Цель и границы работы

Преобразовать локальные проверки проекта в воспроизводимый GitHub Actions pipeline (`.github/workflows/ci.yml`), который автоматически блокирует принятие дефектных изменений, разделяет быстрые `quality` и дорогие `container` gates, сохраняет диагностические артефакты без секретов и защищает ветку `main` через required checks.

### Командный результат (по методичке, раздел 3)

1. Workflow `.github/workflows/ci.yml`.
2. События запуска: `pull_request`, `push` в `main` и ручной `workflow_dispatch` (без `pull_request_target`).
3. Минимальные права `permissions: contents: read` и `persist-credentials: false` при checkout.
4. `concurrency` с группой `${{ github.workflow }}-${{ github.ref }}` и `cancel-in-progress: true`.
5. Job `quality`: `ruff check`, `ruff format --check`, валидация контракта студентов, `pytest` с JUnit XML, экспорт OpenAPI, smoke training.
6. Job `container` с `needs: quality` и тегом образа `mlops-students-dropout:${{ github.sha }}` (без `latest`).
7. Diagnostic artifact `reports/` (с `github.run_id` в имени, срок 14 дней, шаг с `if: always()`): `reports/validation/ci.json`, `reports/tests/ci.xml`, `reports/openapi/ci-openapi.json`.
8. Тест CI-контракта `tests/test_ci_contract.py`.
9. Required status checks `quality` и `container` для `main` (или документированное ограничение тарифа).
10. Индивидуальный controlled failure (красный run → диагностика → исправляющий commit → зелёный run) у каждого участника.
11. Issue, PR в `lab8/<логин>-work`, ревью, evidence cards, аннотированный tag `lr8-v1`.

### Что не входит в ЛР8

- публикация образа в внешний container registry (GHCR / Docker Hub);
- оркестрация обучения Prefect 3 (ЛР9);
- MLflow Model Registry (ЛР10).

### Что меняем и что нет

| Категория | Что |
|---|---|
| Не меняем | Код сервиса ЛР7 (`serve.py`), конвейер `students/dvc.yaml`, данные и контракт (`data/students_*`), корневые файлы ЛР3, теги `lr3-v1`..`lr7-v1` |
| Меняем только добавлением | `.github/workflows/ci.yml` (разделение на `quality` и `container`, `concurrency`, `workflow_dispatch`, upload artifacts), `README.md` (раздел про CI gates и required checks), `docs/adr/` |
| Новое | `tests/test_ci_contract.py`, `docs/reports/lr8-ci-security.md`, `docs/releases/lr8-v1.md`, `docs/evidence/lr8/` |

---

## 2. Роли команды (ротация относительно ЛР7)

В ЛР7: `@GlooshSl` (Release lead & OpenAPI), `@Z0rko32` (API contract), `@Vikabh` (Compatibility & Lifecycle), `@kerty0` (Contract tests), `@kucheranton200` (HTTP smoke). В ЛР8 роли ротируются:

| Роль в ЛР8 | Ответственный | Отличие от ЛР7 и зона ответственности |
|---|---|---|
| Release lead & Diagnostic artifacts owner | @GlooshSl | План, настройка и проверка загрузки/содержимого diagnostic artifacts (`ci.json`, `ci.xml`, `ci-openapi.json`), релизная записка, тег `lr8-v1`, черновик ЛР9 |
| Quality job owner | @kucheranton200 | Реализация job `quality` в `.github/workflows/ci.yml` (порядок быстрых и дорогих проверок, smoke training, `workflow_dispatch`) |
| Container job owner | @kerty0 | Реализация job `container` (`needs: quality`, тег `${{ github.sha }}`), permissions и `concurrency` |
| Branch rules & PR process owner | @Vikabh | Настройка/документирование ruleset `main` (`quality`, `container`), `docs/reports/lr8-ci-security.md` (supply-chain риски), `README.md` |
| CI/security contract reviewer | @Z0rko32 | Тест `tests/test_ci_contract.py` (запрет `pull_request_target` и `latest`, проверка permissions, concurrency, artifact upload, `needs: quality`) |

---

## 3. Таблица задач

Ветки: `lab8/<логин>-work` от `main` после тега `lr7-v1`.

| № | Задача | Ответственный | Файлы | Ревью | Срок | Готово, когда |
|---|---|---|---|---|---|---|
| 0 | Предусловия | вся команда | - | - | D1 | `main` на `lr7-v1`, локально `ruff format --check .` и `pytest` зелёные |
| 1 | План ЛР8 | @GlooshSl | `docs/plans/lr8-plan.md` | @kucheranton200, @Z0rko32 | D1 | Draft PR открыт в ЛР7, влит после `lr7-v1`, созданы issue |
| 2 | ADR «Порядок gates и permissions в CI» | @Vikabh | `docs/adr/NNNN-ci-gates-and-permissions.md` | @GlooshSl | D2 | Зафиксированы: `contents: read`, `persist-credentials: false`, запрет `pull_request_target`, порядок `quality` → `container` |
| 3 | Job `quality` в CI | @kucheranton200 | `.github/workflows/ci.yml` | @Z0rko32, @GlooshSl | D2 | Выполняет: checkout, Python + pip cache, install, `ruff check`, `ruff format --check`, contract validation, pytest+JUnit, OpenAPI export, smoke training |
| 4 | Job `container`, `concurrency`, `permissions` | @kerty0 | `.github/workflows/ci.yml` | @kucheranton200 | D2 | `container` имеет `needs: quality`, строит `mlops-students-dropout:${{ github.sha }}`; заданы `concurrency` и `permissions` |
| 5 | Diagnostic artifacts (`if: always()`) | @GlooshSl | `.github/workflows/ci.yml` | @kerty0 | D2 | Сохраняет `reports/validation/ci.json`, `reports/tests/ci.xml`, `reports/openapi/ci-openapi.json` на 14 дней с `github.run_id` в имени |
| 6 | Тест CI-контракта | @Z0rko32 | `tests/test_ci_contract.py` | @kucheranton200, @Vikabh | D3 | Проверяет YAML workflow: permissions, concurrency, обязательные шаги, `needs: quality`, запрет `pull_request_target` и `latest` |
| 7 | Защита `main` и отчёт по безопасности CI | @Vikabh | `docs/reports/lr8-ci-security.md`, `README.md` | @GlooshSl | D3 | Required checks `quality` и `container` включены (или документированы), описаны риски actions/tokens/artifacts |
| 8 | Положительный run и проверка artifact | @GlooshSl, @kucheranton200 | - | - | D3 | Оба job зелёные на `main`, artifact скачан и 3 отчёта проверены без секретов |
| 9 | Индивидуальный controlled failure + fix | вся команда | своя ветка `lab8/<логин>-work` | другой участник | D4 | Каждый в своей ветке создал 1 красный run (раздел 5), зафиксировал run ID/step/ошибку и починил отдельным commit |
| 10 | Ревью, релизная записка и evidence cards | @GlooshSl, все | `docs/releases/lr8-v1.md`, `docs/evidence/lr8/lr8-evidence-card-<логин>.md` | взаимное ревью | D4 | В каждой карточке ссылки на negative run, исправляющий commit, green run и проверенный artifact (раздел 17 методички) |
| 11 | Тег `lr8-v1`, Release, ДО.СКИФ, черновик ЛР9 | @GlooshSl, все | `main`, `lab9/glooshsl-work` | - | D4 | Тег на `main`, Release опубликован, ссылки сданы, Draft PR ЛР9 открыт |

---

## 4. Договорённости по интерфейсу CI

```yaml
permissions:
  contents: read

concurrency:
  group: ${{ github.workflow }}-${{ github.ref }}
  cancel-in-progress: true
```

Порядок шагов в `quality`:
1. `actions/checkout@v7` с `persist-credentials: false`
2. `actions/setup-python@v7` (Python 3.12, `cache: pip`)
3. `python -m pip install -e ".[dev,data,tracking,serve]"`
4. `python -m ruff check .`
5. `python -m ruff format --check .`
6. `python -m mlops_project.validate_data --data data/students_sample.csv --contract data/students_contract.json --report reports/validation/ci.json`
7. `python -m pytest -q --junitxml=reports/tests/ci.xml`
8. `python scripts/export_openapi.py --output reports/openapi/ci-openapi.json`
9. Smoke training: `python -m mlops_project.students.preprocess --config students/params.yaml` → `split_data` → `train`
10. `actions/upload-artifact@v4` (`if: always()`, `retention-days: 14`, имя `diagnostics-${{ github.run_id }}`)

В `container` (`needs: quality`):
- `docker build --tag mlops-students-dropout:${{ github.sha }} .`

---

## 5. Варианты индивидуального controlled failure (раздел 14 методички)

У каждого участника свой дефект в своей ветке; **в `main` и `lr8-v1` не попадает**. Нельзя имитировать отказ отменой run или отключением checks.

| Участник | Дефект | Ожидаемый упавший step | Диагностическое доказательство |
|---|---|---|---|
| @GlooshSl | Сломанный инвариант теста | Run tests (`pytest`) | `test node ID` и JUnit failure в `ci.xml` |
| @kucheranton200 | Нарушение Ruff (неиспользуемый импорт) | Lint (`ruff check`) | файл, строка и код правила |
| @kerty0 | Неотформатированный файл | Check formatting (`ruff format --check`) | diff formatter в логе |
| @Vikabh | Неверный тип в данных (временная копия или тест) | Validate data contract | `ci.json` и нарушение схемы |
| @Z0rko32 | Синтаксическая ошибка в `Dockerfile` | Build immutable image tag (`container`) | стадия build и сообщение ошибки |

---

## 6. Порядок слияния PR

| Очередь | Что вливается | Кто | Зависит от |
|---|---|---|---|
| 1 | План ЛР8 | @GlooshSl | тег `lr7-v1` |
| 2 | ADR, обновление `.github/workflows/ci.yml` (`quality`, `container`, `artifacts`) | @Vikabh, @kucheranton200, @kerty0, @GlooshSl | №1 |
| 3 | `tests/test_ci_contract.py`, `docs/reports/lr8-ci-security.md`, `README.md` | @Z0rko32, @Vikabh | №2 |
| 4 | Controlled failure + fix в ветке каждого участника, ревью, записка, evidence cards | вся команда | №3 |

---

## 7. График выполнения (D1–D4)

| День | Контрольное событие | Ответственные |
|---|---|---|
| **D1** | План ЛР8 влит, созданы issue | @GlooshSl, все |
| **D2** | ADR, обновление `ci.yml` (`quality`, `container`, `artifacts`) | @Vikabh, @kucheranton200, @kerty0, @GlooshSl |
| **D3** | `test_ci_contract.py`, правила защиты `main`, проверка artifact на зелёном run | @Z0rko32, @Vikabh, @GlooshSl |
| **D4** | Индивидуальные failure/fix runs, ревью, релизная записка, evidence cards, тег `lr8-v1`, Draft PR ЛР9 | вся команда, @GlooshSl |

---

## 8. Сдача в ДО.СКИФ

Регламент как в ЛР5–ЛР7: единая ветка `lab8/<логин>-work` → PR в `main` → CI + ревью → слияние в `main` → ссылка в ДО.СКИФ.

---

## 9. Адаптация под вариант 10

- Вместо `data/flights_sample.csv` и `mlops-flight-delay` валидируются `data/students_sample.csv` / `data/students_contract.json`, а образ строится с тегом `mlops-students-dropout:${{ github.sha }}`.
- Smoke training запускает модули `mlops_project.students.{preprocess,split_data,train}` по `students/params.yaml`.

---

## 10. Стоп-факторы методички (самопроверка перед тегом `lr8-v1`)

- Workflow запускается только вручную;
- Merge выполнен с красным required check;
- `contents: write` без обоснования или используется `pull_request_target`;
- Образ помечен только `latest`;
- В reports или логах есть секреты / ПДн;
- Negative run общий на команду или сделан отменой run.

---

## 11. Отклонения от плана

| Дата | Задача | Было | Стало | Причина | Кто согласовал |
|---|---|---|---|---|---|
| | | | | | |
