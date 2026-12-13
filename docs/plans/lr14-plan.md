# План ЛР14: Документация, безопасность и ответственное применение ML (вариант 10, «Отчисление студентов»)

Координатор (Release lead): @GlooshSl  
Репозиторий команды: https://github.com/kucheranton200/T26_MLOps  
Контрольная точка: tag `lr14-v1`  
Внутренний срок команды: ориентировочно 4–7 дней после закрытия ЛР13 (`lr13-v1`).  
Основа: методичка «Лабораторная работа 14. Документация, безопасность и ответственное применение ML» (учебный год 2026–2027) и спецификация варианта 10.

---

## 1. Цель и границы работы

Сформировать проверяемый комплект evidence ответственного учебного выпуска модели варианта 10: актуальные `docs/model-card.md` и `docs/data-card.md`, `governance/responsible_ai_policy.json` (policy as code), групповой аудит на безопасном учебном сегменте (без реальных ПДн и защищённых атрибутов), completeness audit заголовков, `docs/security/threat-model.md`, `SECURITY.md`, учебный secret incident drill, проверку лицензий зависимостей и обоснованное решение (`release`, `review` или `stop`).

### Командный результат (по методичке, раздел 3)

1. Заполненные `docs/model-card.md` (intended use, out-of-scope, ограничения, ссылки на отчёты) и `docs/data-card.md` (provenance, retention, удаление).
2. Version-controlled `governance/responsible_ai_policy.json`.
3. Воспроизводимый отчёт `reports/governance/lr14-team-baseline.json` (status, общие и групповые метрики, F1 gap, completeness).
4. `docs/security/threat-model.md` (активы, границы доверия, >= 5 угроз, вкл. >= 1 ML-угрозу, контроли, residual risk) и `SECURITY.md`.
5. Отчёт/реестр фактических зависимостей и их лицензий (`docs/security/licenses.md`).
6. Responsible-use checklist и решение (`release` / `review` / `stop`).
7. Минимум 6 автоматических тестов (`tests/test_students_governance.py`) и CI gate.
8. Issue, PR в `lab14/<логин>-work`, ревью, evidence cards, аннотированный tag `lr14-v1`.

### Что не входит в ЛР14

- добавление реальных персональных или чувствительных атрибутов студентов;
- выдача учебного сегментного аудита за доказанную fairness;
- нагрузочное тестирование и Kubernetes (ЛР15).

### Что меняем и что нет

| Категория | Что |
|---|---|
| Не меняем | Код обучения/сервиса и данные ЛР1–ЛР13, теги `lr3-v1`..`lr13-v1` |
| Меняем только добавлением | `docs/data-card.md` (дополнение по retention/удалению/правам), `.github/workflows/ci.yml` (шаг `governance` CLI после PIT-аудита + artifact), `README.md` |
| Новое | `docs/model-card.md`, `governance/responsible_ai_policy.json`, `data/governance/evaluation.csv`, `src/mlops_project/students/governance.py`, `tests/test_students_governance.py`, `docs/security/threat-model.md`, `SECURITY.md`, `docs/security/licenses.md`, `reports/governance/`, `docs/releases/lr14-v1.md`, `docs/evidence/lr14/` |

---

## 2. Роли команды (ротация относительно ЛР13)

| Роль в ЛР14 | Ответственный | Отличие от ЛР13 и зона ответственности |
|---|---|---|
| Release lead & Threat model / Security drill owner | @GlooshSl | План, `docs/security/threat-model.md`, `SECURITY.md`, secret incident drill с `DEMO_REVOKED_TOKEN` (в локальном fixture), релизная записка, тег `lr14-v1`, черновик ЛР15 |
| Model card & Completeness owner | @Z0rko32 | `docs/model-card.md` (intended use, out-of-scope, точные версии и SHA), проверка полноты H2/H3, `README.md` |
| Data card & Privacy logs owner | @kerty0 | Дополнение `docs/data-card.md` (provenance, retention, удаление), сверка логов с `prohibited_log_fields` (раздел 20 методички) |
| Grouped metrics & Policy owner | @kucheranton200 | `governance/responsible_ai_policy.json`, `data/governance/evaluation.csv`, `src/mlops_project/students/governance.py` (общие и групповые метрики, F1 gap, `insufficient_sample`, release decision) |
| Licenses / SBOM & Governance tests owner | @Vikabh | Фактический список runtime-зависимостей и лицензий (`docs/security/licenses.md`), `tests/test_students_governance.py`, CI gate |

---

## 3. Таблица задач

Ветки: `lab14/<логин>-work` от `main` после тега `lr13-v1`.

| № | Задача | Ответственный | Файлы | Ревью | Срок | Готово, когда |
|---|---|---|---|---|---|---|
| 0 | Предусловия | вся команда | - | - | D1 | `main` на `lr13-v1`, PIT и прошлые gates зелёные |
| 1 | План ЛР14 | @GlooshSl | `docs/plans/lr14-plan.md` | @kucheranton200, @Z0rko32 | D1 | Draft PR открыт в ЛР13, влит после `lr13-v1`, созданы issue |
| 2 | `responsible_ai_policy.json` и `governance.py` | @kucheranton200 | `governance/responsible_ai_policy.json`, `data/governance/evaluation.csv`, `src/mlops_project/students/governance.py` | @Z0rko32 | D2 | Считает общие/групповые метрики (`DaytimeAttendance`), F1 gap, `insufficient_sample`, проверяет H2/H3 в `model-card.md` |
| 3 | `docs/model-card.md` и `README.md` | @Z0rko32 | `docs/model-card.md`, `README.md` | @GlooshSl | D2 | Нет placeholders; указаны пользователь, момент прогноза, недопустимые сценарии (зачисление без куратора, ПДн) |
| 4 | Дополнение `docs/data-card.md` и проверка privacy логов | @kerty0 | `docs/data-card.md` | @Vikabh | D2 | Указаны retention/удаление/права; тестом или поиском подтверждено отсутствие raw features/секретов в логах |
| 5 | `threat-model.md`, `SECURITY.md` и secret drill | @GlooshSl | `docs/security/threat-model.md`, `SECURITY.md` | @kucheranton200 | D3 | >= 5 угроз (вкл. ML-угрозу poisoning/leakage/substitution), описан порядок реакции на `DEMO_REVOKED_TOKEN` |
| 6 | Лицензии, тесты и CI gate | @Vikabh | `docs/security/licenses.md`, `tests/test_students_governance.py`, `.github/workflows/ci.yml` | @kerty0, @Z0rko32 | D3 | Покрыты 6 обязательных тестов (раздел 23 методички); CI падает при нарушении policy или неполной model card |
| 7 | Baseline отчёт и личные edge-сценарии | вся команда | `reports/governance/lr14-*` | взаимное ревью | D4 | Каждый прогнал свой сценарий (малая группа `insufficient_sample`, сдвиг threshold, удаление heading) |
| 8 | Записка, evidence cards, тег `lr14-v1`, черновик ЛР15 | @GlooshSl, все | `docs/releases/lr14-v1.md`, `docs/evidence/lr14/*`, `lab15/glooshsl-work` | взаимное ревью | D4 | Тег на `main`, Release, ссылки в ДО.СКИФ, Draft PR ЛР15 |

---

## 4. Адаптация под вариант 10

- Безопасный учебный сегмент для механики группового аудита: **`DaytimeAttendance`** (`0` — заочная/вечерняя, `1` — дневная форма) или `Scholarship` (`0`/`1`), с явным предупреждением в отчёте, что это учебный срез и он **не доказывает fairness**.
- Метрика оценки gap: `macro-F1` / `f1_dropout` (и многоклассовые предсказания).
- Недопустимые сценарии (out-of-scope): автоматическое отчисление или отказ в зачислении без участия куратора/деканата; использование модели на реальных студентах без валидации.

---

## 5. Отклонения от плана

| Дата | Задача | Было | Стало | Причина | Кто согласовал |
|---|---|---|---|---|---|
| | | | | | |
