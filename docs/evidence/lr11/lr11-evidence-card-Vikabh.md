# Evidence Card ЛР11 — Бахарева Виктория (@Vikabh)

**Роль в ЛР11:** Metrics & JSON logging owner  
**Issue:** #159 (https://github.com/kucheranton200/T26_MLOps/issues/159)
**PR:** #160 (https://github.com/kucheranton200/T26_MLOps/pull/160)
**Команда:** team-2  
**Репозиторий:** https://github.com/kucheranton200/T26_MLOps  
**Ветка:** `lab11/Vikabh-work`  
**Ревью (оставлено мной в PR #131):** https://github.com/kucheranton200/T26_MLOps/pull/131#pullrequestreview-6287604878  
**Тег:** `lr11-v1` _(ставится координатором @GlooshSl после слияния всех PR ЛР11)_

---

## 1. Выполненные задачи

| Задача | Файл | Назначение |
|---|---|---|
| Метрики Prometheus, нормализация `route` и JSON-логи | `src/mlops_project/students/serve.py` | Эндпоинт `/metrics`, 4 метрики (`http_requests_total`, `http_request_duration_seconds`, `prediction_outcomes_total`, `model_info`), `route="unmatched"` для неизвестных путей, структурированные JSON-логи без секретов и high-cardinality labels |
| Шаблон переменных окружения | `.env.example` | Переменные `MODEL_NAME`, `MODEL_VERSION`, `SOURCE_COMMIT`, `GRAFANA_ADMIN_PASSWORD` без реальных секретов |
| Зависимость метрик | `pyproject.toml` | Добавлена зависимость `prometheus-client>=0.26,<1` |
| Ревью PR #131 (`@Z0rko32`) | https://github.com/kucheranton200/T26_MLOps/pull/131#pullrequestreview-6287604878 | Оставлено ревью на задачу Grafana provisioning & Dashboard owner |

---

## 2. Проверка сценария и качества

- **Контролируемый сценарий участника (неверный `MODEL_PATH`):** при недоступной модели `/readyz` возвращает статус `503` (`not_ready`), а счётчик `prediction_outcomes_total` фиксирует исходы с меткой `outcome="not_ready"`.
- **Логи и метрики:** в JSON-логах фиксируются `request_id`, `status`, `duration_ms`, `model_name`, `model_version` без сырого payload и секретов; в метриках нет `request_id` и сырых URL.
- **Ссылка на оставленное ревью:** https://github.com/kucheranton200/T26_MLOps/pull/131#pullrequestreview-6287604878

---

## 3. Ожидающие интеграционные проверки

- Живой прогон Compose-стека (`app` + `Prometheus` + `Grafana`) и сбор метрик в Prometheus выполняются после слияния связанных PR ЛР11 и установки тега `lr11-v1`.
