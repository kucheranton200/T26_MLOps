# План ЛР15: Нагрузочный протокол, масштабирование и обзор LLMOps (вариант 10, «Отчисление студентов»)

Координатор (Release lead): @GlooshSl  
Репозиторий команды: https://github.com/kucheranton200/T26_MLOps  
Контрольная точка: tag `lr15-v1`  
Внутренний срок команды: ориентировочно 4–7 дней после закрытия ЛР14 (`lr14-v1`).  
Основа: методичка «Лабораторная работа 15. Нагрузочный протокол, масштабирование и обзор LLMOps» (учебный год 2026–2027) и спецификация варианта 10.

---

## 1. Цель и границы работы

Провести воспроизводимый нагрузочный эксперимент (`warm-up` → `steady` → `burst` → `recovery`) над сервисом варианта 10 в Docker Compose, рассчитать `nearest-rank` перцентили (`p50`, `p95`, `max`) и `throughput`, сопоставить latency с ресурсами (CPU/RAM), локализовать bottleneck через однофакторный эксперимент, провести `recovery drill` до трёх последовательных 200 `/readyz`, оценить условную стоимость (`replica-hour`) и выполнить ревью Kubernetes-манифестов (`Deployment`, `HPA`, `PDB`) и LLMOps eval cases.

### Командный результат (по методичке, раздел 3)

1. `docs/capacity-plan.md` с workload model и целевыми SLO.
2. `capacity/load_policy.json` и модуль аудита `src/mlops_project/students/capacity.py`.
3. Скрипт нагрузки `scripts/load_profile.py` (5 warm-up + 3 повторных raw-прогона steady/burst).
4. Evidence восстановления (`reports/capacity/lr15-recovery.json` с timestamps 3 подряд `/readyz == 200`).
5. Наблюдение ресурсов (`CPU`, `memory`, `request rate` из Prometheus/Grafana или `docker stats` с timestamps) и однофакторный эксперимент.
6. Итоговое решение (`keep_baseline` / `investigate_then_scale` / `optimize`) с оценкой стоимости в условных `replica-hour` и rollback trigger.
7. Обзорные артефакты: `k8s/` (`deployment.yaml`, `hpa.yaml`, `pdb.yaml`) и `llmops/eval_cases.json` + заметка про `mlflow.genai.evaluate()`.
8. Тесты (`tests/test_students_capacity.py`), CI-анализ синтетического sample (`reports/capacity/lr15-ci.json`), issue, PR в `lab15/<логин>-work`, ревью, evidence cards, tag `lr15-v1`.

### Что не входит в ЛР15

- реальный Kubernetes-кластер и metrics-server;
- вызовы внешних платных LLM API и передача реальных секретов;
- запуск live load test на shared CI runner (CI проверяет синтетический sample).

### Что меняем и что нет

| Категория | Что |
|---|---|
| Не меняем | Код модели и API-контракт ЛР7–ЛР14, теги `lr3-v1`..`lr14-v1` |
| Меняем только добавлением | `.github/workflows/ci.yml` (запуск `test_students_capacity.py` и анализ sample в `reports/capacity/lr15-ci.json`), `README.md` |
| Новое | `docs/capacity-plan.md`, `capacity/load_policy.json`, `scripts/load_profile.py`, `src/mlops_project/students/capacity.py`, `tests/test_students_capacity.py`, `k8s/deployment.yaml`, `k8s/hpa.yaml`, `k8s/pdb.yaml`, `llmops/eval_cases.json`, `reports/capacity/`, `docs/releases/lr15-v1.md`, `docs/evidence/lr15/` |

---

## 2. Роли команды (ротация относительно ЛР14)

| Роль в ЛР15 | Ответственный | Отличие от ЛР14 и зона ответственности |
|---|---|---|
| Release lead & Recovery / K8s review owner | @GlooshSl | План, `recovery drill` (`docker compose restart app` + 3 подряд `/readyz`), ревью `k8s/` (`Deployment`, `HPA`, `PDB`), релизная записка, тег `lr15-v1`, черновик ЛР16 |
| Workload / Protocol & Generator owner | @kucheranton200 | `docs/capacity-plan.md` (workload model, coordinated omission), `scripts/load_profile.py` (warm-up 5, ThreadPoolExecutor steady/burst, raw JSON) |
| Metrics / SLO & Capacity audit owner | @Vikabh | `capacity/load_policy.json`, `src/mlops_project/students/capacity.py` (nearest-rank `p50`/`p95`/`max`, throughput, закон Литтла), `tests/test_students_capacity.py` и CI sample |
| Resource observation & Bottleneck owner | @kerty0 | Снятие CPU/memory (Prometheus/Grafana или `docker stats`) во время steady/burst, однофакторный эксперимент (например, смена concurrency или CPU limit) и таблица сравнения |
| Cost decision & LLMOps eval owner | @Z0rko32 | Расчёт условных `replica-hour`, `llmops/eval_cases.json` (format, refusal, injection, grounding), документация `mlflow.genai.evaluate()` vs `mlflow.models.evaluate()`, `README.md` |

---

## 3. Таблица задач

Ветки: `lab15/<логин>-work` от `main` после тега `lr14-v1`.

| № | Задача | Ответственный | Файлы | Ревью | Срок | Готово, когда |
|---|---|---|---|---|---|---|
| 0 | Предусловия | вся команда | - | - | D1 | Compose (`app` + Prometheus + Grafana) поднимается, `/readyz` 200, зафиксированы CPU/RAM стенда |
| 1 | План ЛР15 | @GlooshSl | `docs/plans/lr15-plan.md` | @kucheranton200, @Z0rko32 | D1 | Draft PR открыт в ЛР14, влит после `lr14-v1`, созданы issue |
| 2 | `capacity-plan.md` и `load_profile.py` | @kucheranton200 | `docs/capacity-plan.md`, `scripts/load_profile.py` | @Vikabh | D2 | 5 warm-up запросов отделены от steady; raw JSON хранит latency каждого запроса, статусы, wall duration |
| 3 | `load_policy.json`, `capacity.py`, тесты и CI | @Vikabh | `capacity/load_policy.json`, `src/mlops_project/students/capacity.py`, `tests/test_students_capacity.py`, `.github/workflows/ci.yml` | @kerty0, @GlooshSl | D2 | Nearest-rank `ceil(q*n)` детерминирован; покрыты 6 тестов (раздел 28 методички); CI строит `lr15-ci.json` |
| 4 | K8s манифесты и Recovery drill | @GlooshSl | `k8s/*.yaml`, `reports/capacity/lr15-recovery.json` | @Z0rko32 | D3 | В `k8s/` заданы `requests/limits`, 3 probes, `autoscaling/v2` (2–6 реплик), `minAvailable: 1`; recovery фиксирует 3 подряд 200 `/readyz` |
| 5 | Ресурсы и однофакторный bottleneck-эксперимент | @kerty0 | `docs/reports/lr15-bottleneck.md` | @kucheranton200 | D3 | Сравнение таблицей до/после изменения 1 фактора с timestamps CPU/RAM и latency |
| 6 | Стоимость, LLMOps eval cases и `README.md` | @Z0rko32 | `llmops/eval_cases.json`, `docs/reports/lr15-llmops.md`, `README.md` | @GlooshSl | D3 | У каждого участника ревью/вклад в eval case; таблица MLOps↔LLMOps, оговорка по стоимости |
| 7 | Три raw-прогона каждым участником | вся команда | `reports/capacity/lr15-<логин>-run*.json` | взаимное ревью | D4 | 3 повтора с одинаковыми параметрами, расчёт throughput и проверка bottleneck |
| 8 | Записка, evidence cards, тег `lr15-v1`, черновик ЛР16 | @GlooshSl, все | `docs/releases/lr15-v1.md`, `docs/evidence/lr15/*`, `lab16/glooshsl-work` | взаимное ревью | D4 | Тег на `main`, Release, ссылки в ДО.СКИФ, Draft PR ЛР16 |

---

## 4. Адаптация под вариант 10

- В `scripts/load_profile.py` отправляется валидный ранний payload варианта 10 (`Age`, `Gender`, `DaytimeAttendance`, `Scholarship`, `PrevGrade`, `AdmissionGrade`) на `POST /predict`.
- В `llmops/eval_cases.json` безопасные учебные кейсы адаптируются под тему «помощник куратора по рискам отчисления» (проверка отказа от выдачи персональных данных и защиты от prompt injection).

---

## 5. Отклонения от плана

| Дата | Задача | Было | Стало | Причина | Кто согласовал |
|---|---|---|---|---|---|
| | | | | | |
