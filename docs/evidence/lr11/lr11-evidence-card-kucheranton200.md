# Evidence Card ЛР11 — Кучер Антон (@kucheranton200)

**Роль в ЛР11:** Prometheus & Alert rules owner  
**Команда:** team-2  
**Репозиторий:** https://github.com/kucheranton200/T26_MLOps  
**Ветка:** `lab11/kucheranton200-work`  
**Issue:** [#110](https://github.com/kucheranton200/T26_MLOps/issues/110)  
**Тег:** `lr11-v1` _(ставится координатором @GlooshSl после слияния всех PR ЛР11)_

---

## 1. Выполненные задачи (роль Prometheus & Alert rules owner)

| Задача | Файл | Назначение |
|---|---|---|
| Конфигурация Prometheus | `monitoring/prometheus/prometheus.yml` | Scrape job `students-dropout-api` (`app:8080/metrics`, интервал `15s`), подключение `/etc/prometheus/alerts.yml` |
| Правила оповещений (Alert rules) | `monitoring/prometheus/alerts.yml` | 3 правила: `StudentsDropoutServiceDown` (`up == 0`), `StudentsDropoutHigh5xxRatio` (`5xx > 5%`), `StudentsDropoutHighP95Latency` (`p95 > 0.5s`) |
| Compose-описание мониторинга | `monitoring/compose.monitoring.yaml` | Сервисы `prometheus` (`prom/prometheus:v3.2.1`) и `grafana` (`grafana/grafana:11.5.2`) без захардкоженных паролей |
| Тесты конфигурации | `tests/test_prometheus_config.py` | Проверка scrape-конфига, всех 3 alert rules и отсутствия секретов в Compose |

---

## 2. Локальная проверка и тесты

```bash
.venv/bin/ruff check .
.venv/bin/pytest tests/test_prometheus_config.py -q
.venv/bin/pytest -q
```

- `ruff check .` — `All checks passed!`
- `pytest -q` — `53 passed` (включая 3 новых теста в `tests/test_prometheus_config.py`).

---

## 3. Сценарий алерта `StudentsDropoutHigh5xxRatio`

В соответствии с разделом 5 плана `docs/plans/lr11-plan.md`:

- **Триггер:** при доле ответов `5xx` свыше `5%` за окно `[5m]` (`status=~"5.."`) дольше `1m` правило `StudentsDropoutHigh5xxRatio` переходит из `inactive` → `pending` → `firing`.
- **PromQL-выражение:**
  ```promql
  (
    sum(rate(http_requests_total{job="students-dropout-api",status=~"5.."}[5m]))
    /
    clamp_min(sum(rate(http_requests_total{job="students-dropout-api"}[5m])), 1e-6)
  ) > 0.05
  ```
- **Восстановление:** после отката дефектного endpoint и прекращения генерации `5xx` доля ошибок падает ниже `0.05`, алерт возвращается в `resolved`.
