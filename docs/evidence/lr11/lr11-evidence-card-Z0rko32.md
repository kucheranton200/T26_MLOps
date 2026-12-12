# Evidence Card ЛР11 — Кныш Радион (@Z0rko32)

**Роль в ЛР11:** Grafana provisioning & Dashboard owner  
**Команда:** team-2  
**Репозиторий:** https://github.com/kucheranton200/T26_MLOps  
**Ветка:** `lab11/zorko32-work`  
**Тег:** `lr11-v1` _(ставится координатором @GlooshSl после слияния всех PR ЛР11)_

---

## 1. Выполненные задачи

| Задача | Файл | Назначение |
|---|---|---|
| Provisioning источника Prometheus | `monitoring/grafana/provisioning/datasources/prometheus.yml` | Автоматическая регистрация Prometheus (`http://prometheus:9090`, `uid: prometheus`) |
| Provisioning папки дашбордов | `monitoring/grafana/provisioning/dashboards/mlops.yml` | Автоматическое создание папки `MLOps` из `/var/lib/grafana/dashboards` |
| Дашборд сервиса (6 панелей) | `monitoring/grafana/dashboards/students-service.json` | 6 панелей: Request Rate, HTTP 5xx Error Rate, p95 Latency, Prediction Outcomes by Class, Prediction & Readiness Errors, Active Model Info (`http_requests_total`, `http_request_duration_seconds`, `prediction_outcomes_total`, `model_info`) |
| Автотесты конфигов Grafana | `tests/test_grafana_provisioning.py` | 3 теста на корректность YAML/JSON provisioning, папку `MLOps`, 6 панелей и все 4 обязательные метрики |

---

## 2. Локальная проверка

```powershell
python -m ruff check .
python -m pytest tests/test_grafana_provisioning.py -v
```

- `ruff check .` — `All checks passed!`
- `pytest tests/test_grafana_provisioning.py -v` — `3 passed`
- Секреты и пароли (`GRAFANA_ADMIN_PASSWORD`) в конфиги не зашиты.

---

## 3. Ожидающие интеграционные проверки

- Живой прогон Compose-стека (`app` + `Prometheus` + `Grafana`) и сценарий контролируемой задержки (`HighP95Latency`) выполняются после слияния `serve.py` с `/metrics` (`@Vikabh`) и `compose.monitoring.yaml` (`@kucheranton200`, PR #111).
