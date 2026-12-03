# План ЛР10: MLflow Registry и управляемый выпуск модели (вариант 10, «Отчисление студентов»)

Координатор (Release lead): @GlooshSl  
Репозиторий команды: https://github.com/kucheranton200/T26_MLOps  
Контрольная точка: tag `lr10-v1`  
Внутренний срок команды: ориентировочно 4–7 дней после закрытия ЛР9 (`lr9-v1`).  
Основа: методичка «Лабораторная работа 10. MLflow Registry и управляемый выпуск модели» (учебный год 2026–2027) и спецификация варианта 10.

---

## 1. Цель и границы работы

Построить воспроизводимый процесс регистрации и управляемого выпуска модели варианта 10 в **MLflow Model Registry** (`mlflow>=3.16,<4` на SQLite backend): связать успешный Prefect run из ЛР9 с `model version`, использовать **aliases** (`candidate`, `champion`) и **version tags** вместо устаревших stages, зафиксировать `release manifest`, доказать отказ gate для rejected candidate без изменения `champion` и выполнить контролируемый `rollback` без переобучения.

### Командный результат (по методичке, раздел 3)

1. Локальный MLflow Tracking/Registry с database-backed backend (`sqlite:///mlflow.db`, в Git не коммитится).
2. Зарегистрированная модель команды: `team-2-students-dropout-classifier`.
3. Минимум две model versions из разных Prefect runs (например, `early` и `late` или `C=0.5` и `C=1.0`).
4. Signature и безопасный input example у каждой принимаемой версии (сериализация `skops`).
5. Version tags происхождения и проверки (`validation_status`, `source_commit`, `data_sha256`, `quality_report`, `owner_team`, `release_status`).
6. Aliases `candidate` и `champion` (deprecated stages `Staging`/`Production`/`Archived` не используются).
7. Успешный `release manifest` (`reports/releases/lr10-release.json`).
8. Отчёт rejected gate (`reports/releases/lr10-rejected.json`), не изменивший `champion`.
9. Rollback manifest (`reports/releases/lr10-rollback.json`) и подтверждение загрузки восстановленной версии.
10. Тесты pure-логики manifest/gate (`tests/test_students_registry.py`) и проверка в CI.
11. Issue, PR в `lab10/<логин>-work`, ревью, evidence cards, аннотированный tag `lr10-v1`.

### Что не входит в ЛР10

- deprecated API `transition_model_version_stage()`;
- настройка Prometheus/Grafana и SLI/SLO (ЛР11);
- расчёт drift и отложенного качества (ЛР12).

### Что меняем и что нет

| Категория | Что |
|---|---|
| Не меняем | Корневой конвейер ЛР3, эталонный датасет и контракт студентов, логику `serve.py` ЛР7, теги `lr3-v1`..`lr9-v1` |
| Меняем только добавлением | `pyproject.toml` (фиксация `mlflow>=3.16,<4` в `tracking`), `.github/workflows/ci.yml` (прогон `test_students_registry.py`), `README.md` (инструкция запуска MLflow Server и команд `register`/`promote`/`rollback`), `docs/adr/` |
| Новое | `src/mlops_project/students/registry.py`, `tests/test_students_registry.py`, `reports/registry/lr10-candidate-*.json`, `reports/releases/lr10-*.json`, `docs/releases/lr10-v1.md`, `docs/evidence/lr10/` |

---

## 2. Роли команды (ротация относительно ЛР9)

| Роль в ЛР10 | Ответственный | Отличие от ЛР9 и зона ответственности |
|---|---|---|
| Release lead & Rollback/Manifest owner | @GlooshSl | План, команды `promote` и `rollback`, `lr10-release.json` и `lr10-rollback.json`, релизная записка, тег `lr10-v1`, черновик ЛР11 |
| Registry CLI `register` owner | @Z0rko32 | Модуль `src/mlops_project/students/registry.py` (команда `register`: проверка summary/hash, signature, input example, tags, alias `candidate`) |
| Gate & Rejected candidate owner | @Vikabh | Автоматический gate перед promotion, воспроизведение rejected candidate (`--minimum-macro-f1 1.1`), ADR про aliases/tags вместо stages |
| Backend & Candidate runs owner | @kerty0 | Подготовка 2 разных Prefect runs (кандидаты A и B), локальный SQLite MLflow server, `pyproject.toml` (`mlflow>=3.16,<4`), `README.md` |
| Registry tests & CI owner | @kucheranton200 | Pure-логика и unit/mock-тесты `tests/test_students_registry.py`, шаг в CI |

---

## 3. Таблица задач

Ветки: `lab10/<логин>-work` от `main` после тега `lr9-v1`.

| № | Задача | Ответственный | Файлы | Ревью | Срок | Готово, когда |
|---|---|---|---|---|---|---|
| 0 | Предусловия | вся команда | - | - | D1 | `mlflow --version` >= 3.16; `sqlite:///mlflow.db` и `mlartifacts/` в `.gitignore` |
| 1 | План ЛР10 | @GlooshSl | `docs/plans/lr10-plan.md` | @kucheranton200, @Z0rko32 | D1 | Draft PR открыт в ЛР9, влит после `lr9-v1`, созданы issue |
| 2 | ADR «Aliases и version tags вместо stages» | @Vikabh | `docs/adr/NNNN-mlflow-aliases-not-stages.md` | @GlooshSl | D2 | Обоснован отказ от `Staging`/`Production`, зафиксирована схема `candidate`/`champion` и tags |
| 3 | Команда `register` в `registry.py` | @Z0rko32 | `src/mlops_project/students/registry.py` | @Vikabh, @kucheranton200 | D2 | Логирует `skops`-модель с signature и input example, ставит 6 обязательных tags и alias `candidate` |
| 4 | Команды `promote` и `rollback`, gate | @GlooshSl, @Vikabh | `src/mlops_project/students/registry.py` | @Z0rko32 | D2 | `promote` проверяет все 9 условий gate и сохраняет `previous_champion_version`; `rollback` возвращает target version без переобучения |
| 5 | Два прогона Prefect и `README.md` | @kerty0 | `pyproject.toml`, `README.md` | @Z0rko32 | D3 | Два разных `run-dir` и `model.skops` (например, `C=0.5` и `C=1.0`), команды в README воспроизводимы |
| 6 | Тесты Registry и шаг CI | @kucheranton200 | `tests/test_students_registry.py`, `.github/workflows/ci.yml` | @Z0rko32, @GlooshSl | D3 | Тесты проверяют schema manifest, gate failure, сохранность `champion` при отказе, формат SHA |
| 7 | Регистрация v1/v2, `promote`, `rejected`, `rollback` | @GlooshSl, @Vikabh | `reports/registry/lr10-candidate-*.json`, `reports/releases/lr10-*.json` | @kucheranton200 | D4 | Подтверждена одинаковая resolved version для `models:/<name>/<v>` и `models:/<name>@candidate`; `rejected` не меняет `champion` |
| 8 | Индивидуальная диагностика, ревью, записка, evidence cards | вся команда | `docs/releases/lr10-v1.md`, `docs/evidence/lr10/lr10-evidence-card-<логин>.md` | взаимное ревью | D4 | У каждого зафиксированы exact version, run ID, tags, результат загрузки по alias |
| 9 | Тег `lr10-v1`, Release, ДО.СКИФ, черновик ЛР11 | @GlooshSl, все | `main`, `lab11/glooshsl-work` | - | D4 | Тег на `main`, Release опубликован, ссылки сданы, Draft PR ЛР11 открыт |

---

## 4. Договорённости по интерфейсу

- **Имя модели:** `team-2-students-dropout-classifier`
- **Команды (`python -m mlops_project.students.registry`):**
  - `register` → пишет `reports/registry/lr10-candidate-<a|b>.json`
  - `promote` → проверяет gate, ставит `champion`, пишет `reports/releases/lr10-release.json`
  - `rollback` → откатывает `champion` на `--target-version`, пишет `reports/releases/lr10-rollback.json`
- **Обязательные tags:** `validation_status`, `source_commit` (полный SHA), `data_sha256`, `quality_report`, `owner_team` (`team-2`), `release_status` (`candidate`/`approved`/`rolled_back`).

---

## 5. Адаптация под вариант 10

- Вместо `team-03-flight-delay-classifier` используется `team-2-students-dropout-classifier`.
- Вместо `ROC AUC` в gate используется **`--minimum-macro-f1`** (и `skops`-модель вместо `joblib`).
- Безопасный input example формируется из 6 ранних признаков `Age..AdmissionGrade` (без ПДн и признаков будущего).

---

## 6. Стоп-факторы методички

- Использование deprecated stages (`Staging`, `Production`, `transition_model_version_stage`);
- Регистрация одного и того же файла модели дважды под разными именами;
- Rejected candidate перезаписал `champion`;
- Коммит `mlflow.db` или `mlartifacts/` в Git;
- В tags или manifest есть секреты или локальные абсолютные пути.

---

## 7. Отклонения от плана

| Дата | Задача | Было | Стало | Причина | Кто согласовал |
|---|---|---|---|---|---|
| | | | | | |
