# Evidence Card ЛР15 — Кныш Радион (@Z0rko32)

**Роль в ЛР15:** Cost decision & LLMOps eval owner  
**Команда:** team-2  
**Репозиторий:** https://github.com/kucheranton200/T26_MLOps  
**Ветка:** `lab15/zorko32-work`  
**Тег:** `lr15-v1` _(ставится координатором @GlooshSl после слияния всех PR ЛР15)_

---

## 1. Выполненные задачи

| Задача | Файл | Назначение |
|---|---|---|
| Безопасные eval-кейсы LLMOps | `llmops/eval_cases.json` | 4 учебные категории (`format`, `refusal`, `injection`, `grounding`) для домена «помощник куратора по рискам отчисления», без ПДн |
| Отчёт по стоимости и LLMOps | `docs/reports/lr15-llmops.md` | Расчёт условных `replica-hour` (с оговоркой об условности), решение `investigate_then_scale` и rollback trigger, таблица `MLOps ↔ LLMOps`, сравнение `mlflow.genai.evaluate()` и `mlflow.models.evaluate()` |
| Автотесты | `tests/test_llmops_eval_cases.py` | 2 теста на валидность JSON, покрытие всех 4 категорий eval cases и наличие ключевых разделов в отчёте |

---

## 2. Локальная проверка

```powershell
python -m ruff check .
python -m pytest tests/test_llmops_eval_cases.py -v
```

- `ruff check .` — `All checks passed!`
- `pytest tests/test_llmops_eval_cases.py -v` — `2 passed`
