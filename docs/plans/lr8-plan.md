# План ЛР8: Непрерывная интеграция и quality gates (вариант 10, «Отчисление студентов»)

Координатор (Release lead): @GlooshSl  
Репозиторий команды: https://github.com/kucheranton200/T26_MLOps  
Контрольная точка: tag `lr8-v1`  
Внутренний срок команды: ориентировочно 4–7 дней после закрытия ЛР7 (`lr7-v1`).  
Основа: [методичка ЛР8](https://github.com/Irina-64/T26_MLOps/blob/270431d9c7f806a8804fa5402aaf20029228a19b/Лабораторные%20работы/ЛР8/ЛР8%20Непрерывная%20интеграция%20и%20quality%20gates.md), разделы 3, 10, 13–17, 21; вариант 10 адаптирован к существующему students pipeline команды. Первоисточник проверен 2026-12-10, blob `7249a4cb180bb724fc0f9ddb1fdcdea9b681f861`.

## Статус подготовки — 2026-12-10

- **До выпуска `lr7-v1` никакой PR ЛР8 не сливается в `main`.** Допустима работа в существующих черновиках, включая независимые Actions runs.
- #76 / #144: @GlooshSl выполняет только роль **Release lead & Diagnostic artifacts owner**. Написание остальных jobs, security contract test и настройка ruleset остаются у назначенных владельцев. Отсутствующая часть команды фиксируется как зависимость, а не автоматически выполняется координатором.
- База #76 синхронизирована с принятым `main/lr6-v1` (`e76e3ff`). Неопубликованный кандидат ЛР7 не включён. После `lr7-v1` требуется обычная синхронизация с принятой базой и проверка совместимости; существующие ветки не нужно создавать заново.
- Доступная часть #76: имена свежих validation/JUnit reports, upload по явному списку файлов, `if: always()`, 14 дней хранения, собственный controlled failure и проверка скачанного artifact, документы Release lead.
- Полный положительный artifact (три файла), оба jobs и release evidence остаются открытыми: в базе ЛР6 нет `export_openapi.py`, полного workflow ЛР8 и `container`. Успешный промежуточный `quality` не означает готовность всей ЛР8.
- В #103 есть основа quality job, но пока отсутствует OpenAPI export, а format check охватывает только `tests/test_ci_quality_gate.py`, не весь проект. На базе ЛР6 локальный `ruff 0.17.1 format --check .` подтвердил 17 требующих форматирования файлов (exit 1). Подготовка полного format gate остаётся @kucheranton200; суженную проверку нельзя выдать за выполненный критерий. После принятой ЛР7 состав изменений проверяется заново.
- #153 содержит ADR, security report и карточку @Vikabh. Проверка фактического ruleset и соответствия README итоговому workflow остаётся её задачей; наличие описания не доказывает применение настройки.
- Состояние runs, скачанных файлов и оставшихся критериев фиксируется в [отчёте диагностики](../reports/lr8-diagnostics.md), [карточке](../evidence/lr8/lr8-evidence-card-GlooshSl.md) и [черновике записки](../releases/lr8-v1.md).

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
- оркестрация обучения Prefect 3;
- MLflow Model Registry.

### Что меняем и что нет

| Категория | Что |
|---|---|
| Не меняем | Поведение сервиса ЛР7 (`serve.py`) и конвейеров, данные и контракт (`data/students_*`), исторические теги `lr3-v1`..`lr7-v1`. Владелец quality может включить необходимое форматирование без семантических изменений отдельным обозримым commit для полного format gate |
| Изменяем по распределению ролей | `.github/workflows/ci.yml` (разделение на `quality` и `container`, `concurrency`, `workflow_dispatch`, upload artifacts), `README.md` (CI gates и required checks), `docs/adr/`, `.gitignore` (только свежие CI reports) |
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

Ветки: существующие `lab8/<логин>-work`; черновая независимая подготовка разрешена до `lr7-v1`, синхронизация с итоговой ЛР7 и приёмка — после тега. D1–D4 отсчитываются от её выпуска.

| № | Задача | Ответственный | Файлы | Ревью | Срок | Готово, когда |
|---|---|---|---|---|---|---|
| 0 | Предусловия | вся команда | - | - | D1 | `main` на `lr7-v1`, локально `ruff format --check .` и `pytest` зелёные |
| 1 | План и отслеживание ЛР8 | @GlooshSl | `docs/plans/lr8-plan.md`, #144, #76 | @kucheranton200, @Z0rko32 | D1 | План актуализирован в сквозном Draft #76; merge только после `lr7-v1` и закрытия критериев собственного PR |
| 2 | ADR «Порядок gates и permissions в CI» | @Vikabh | `docs/adr/NNNN-ci-gates-and-permissions.md` | @GlooshSl | D2 | Зафиксированы: `contents: read`, `persist-credentials: false`, запрет `pull_request_target`, порядок `quality` → `container` |
| 3 | Job `quality` в CI | @kucheranton200 | `.github/workflows/ci.yml` | @Z0rko32, @GlooshSl | D2 | Выполняет: checkout, Python + pip cache, install, `ruff check`, `ruff format --check`, contract validation, pytest+JUnit, OpenAPI export, smoke training |
| 4 | Job `container`, `concurrency`, `permissions` | @kerty0 | `.github/workflows/ci.yml` | @kucheranton200 | D2 | `container` имеет `needs: quality`, строит `mlops-students-dropout:${{ github.sha }}`; заданы `concurrency` и `permissions` |
| 5 | Diagnostic artifacts (`if: always()`) | @GlooshSl | `.github/workflows/ci.yml` | @kerty0 | D2 | Сохраняет `reports/validation/ci.json`, `reports/tests/ci.xml`, `reports/openapi/ci-openapi.json` на 14 дней с `github.run_id` в имени |
| 6 | Тест CI-контракта | @Z0rko32 | `tests/test_ci_contract.py` | @kucheranton200, @Vikabh | D3 | Проверяет YAML workflow: permissions, concurrency, обязательные шаги, `needs: quality`, запрет `pull_request_target` и `latest` |
| 7 | Защита `main` и отчёт по безопасности CI | @Vikabh | `docs/reports/lr8-ci-security.md`, `README.md` | @GlooshSl | D3 | Required checks `quality` и `container` включены (или документированы), описаны риски actions/tokens/artifacts |
| 8 | Положительный run и проверка artifact | @GlooshSl, @kucheranton200 | `docs/reports/lr8-diagnostics.md` | - | D3 | До review скачан artifact принятого кандидата с 3 отчётами; после интеграции проверены итоговые checks main. Неполный предварительный artifact не закрывает критерий |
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
3. `python -m pip install -e ".[dev,tracking]"` — только существующие extras; FastAPI после ЛР7 входит в основные зависимости
4. `python -m ruff check .`
5. `python -m ruff format --check .`
6. `python -m mlops_project.validate_data --data data/students_sample.csv --contract data/students_contract.json --report reports/validation/ci.json`
7. `python -m pytest -q --junitxml=reports/tests/ci.xml`
8. `python scripts/export_openapi.py --output reports/openapi/ci-openapi.json`
9. Smoke training: `python -m mlops_project.students.preprocess --config students/params.yaml` → `split_data` → `train`
10. `actions/upload-artifact@v4` (`if: always()`, `retention-days: 14`, имя `diagnostics-${{ github.run_id }}-${{ github.run_attempt }}`)

Владелец artifacts задаёт имена выходов validation/JUnit и upload step. Владелец quality подключает существующий exporter ЛР7, сохраняет указанные пути и отвечает за полный порядок gates. Перенос или повторное написание API в рамках ЛР8 не требуется.

Upload включает только три перечисленных пути, не весь `reports/`: там уже есть исторические отчёты прошлых лабораторных. Свежие `ci.*` исключены из Git, чтобы checkout не подменил результат текущего run старым файлом. Внутри скачанного artifact корень `reports/` снят: `validation/ci.json`, `tests/ci.xml`, `openapi/ci-openapi.json`.

`if-no-files-found: warn` позволяет сохранить исходную причину раннего отказа, когда отчёты ещё не появились; это не проверка наличия каждого из трёх файлов. Полнота успешного artifact проверяется отдельно владельцем. При pytest failure OpenAPI step дальше не выполняется, и его отсутствие в этом run ожидаемо. `run_attempt` различает повторные попытки, исходный artifact не перезаписывается.

В `container` (`needs: quality`):
- `docker build --tag mlops-students-dropout:${{ github.sha }} .`

---

## 5. Варианты индивидуального controlled failure (раздел 14 методички)

У каждого участника свой дефект в своей ветке; **в `main` и `lr8-v1` не попадает**. Нельзя имитировать отказ отменой run или отключением checks.

| Участник | Дефект | Ожидаемый упавший step | Диагностическое доказательство |
|---|---|---|---|
| @GlooshSl | В `test_reference_dataset_validity` ожидать 1201 строку вместо 1200, не меняя dataset | Run tests (`pytest`) | `tests/test_students_contract.py::test_reference_dataset_validity`, `assert 1200 == 1201` и failure в скачанном `ci.xml`; отдельный fix восстанавливает 1200 |
| @kucheranton200 | Нарушение Ruff (неиспользуемый импорт) | Lint (`ruff check`) | файл, строка и код правила |
| @kerty0 | Неотформатированный файл | Check formatting (`ruff format --check`) | diff formatter в логе |
| @Vikabh | Неверный тип в данных (временная копия или тест) | Validate data contract | `ci.json` и нарушение схемы |
| @Z0rko32 | Синтаксическая ошибка в `Dockerfile` | Build immutable image tag (`container`) | стадия build и сообщение ошибки |

---

## 6. Порядок слияния PR

| Очередь | Что вливается | Кто | Зависит от |
|---|---|---|---|
| 1 | Подготовка и согласование плана в #76, синхронизация веток | @GlooshSl | тег `lr7-v1`; план уже доступен команде в черновике |
| 2 | ADR, обновление `.github/workflows/ci.yml` (`quality`, `container`, `artifacts`) | @Vikabh, @kucheranton200, @kerty0, @GlooshSl | №1 |
| 3 | `tests/test_ci_contract.py`, `docs/reports/lr8-ci-security.md`, `README.md` | @Z0rko32, @Vikabh | №2 |
| 4 | Ревью завершённых личных PR, записка, evidence cards, итоговая проверка | вся команда | №3; собственные failure/fix выполняются заранее в ветках, когда нужный gate доступен |

Пункты таблицы — зависимости интеграции, а не требование дробить один PR участника на несколько слияний. Сквозной #76 содержит план, artifacts и личные доказательства и сливается один раз после его review. Независимые части можно готовить параллельно; принятие всего workflow и tag требуют всех ролей.

---

## 7. График выполнения (D1–D4)

| День | Контрольное событие | Ответственные |
|---|---|---|
| **D1** | План ЛР8 согласован в #76, issue актуальны, база принята после `lr7-v1` | @GlooshSl, все |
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
| 2026-12-10 | Подготовка до ЛР7 | Все работы после предыдущего тега | Независимые части в существующих Draft PR уже сейчас; merge в main после `lr7-v1` | Прямое указание пользователя; роли сохраняются | @GlooshSl |
| 2026-12-10 | Artifacts | Весь reports, имя только с run_id | Явный список трёх файлов, run_id + run_attempt; ранние частичные reports сохраняются | Не включать исторические/лишние файлы и не перезаписывать диагностику; соответствует разделу 10 | Реализация владельца artifacts в #76, ожидает review |
| 2026-12-10 | Зависимости установки и format | Несуществующие extras; план не отражал ограниченный format в #103 | Реальные dev/tracking; полный format и OpenAPI явно оставлены владельцу quality | Проверка pyproject и текущего #103 | Актуализация плана Release lead, ожидает review |
