# Evidence Card ЛР14 — Кныш Радион (@Z0rko32)

**Роль в ЛР14:** Model card & Completeness owner  
**Команда:** team-2  
**Репозиторий:** https://github.com/kucheranton200/T26_MLOps  
**Ветка:** `lab14/zorko32-work`  
**Тег:** `lr14-v1` _(ставится координатором @GlooshSl после слияния всех PR ЛР14)_

---

## 1. Выполненные задачи

| Задача | Файл | Назначение |
|---|---|---|
| Карточка модели | `docs/model-card.md` | Заполнена без плейсхолдеров: обязательные заголовки `## Intended Use`, `## Out-of-Scope`, `## Metrics & Limitations` (совместимы с `governance/responsible_ai_policy.json` из PR #119), точный SHA-256 датасета `0c383e20...`, формат `skops`, метрики `early`/`late`/`baseline`, запрет автоматического отчисления и ПДн, оговорка об учебном синтетическом срезе |
| Автотесты полноты | `tests/test_model_card_completeness.py` | 3 теста на наличие обязательных H2-заголовков, отсутствие `TODO`/`TBD`/плейсхолдеров, наличие SHA-256 и дисклеймера |

---

## 2. Локальная проверка

```powershell
python -m ruff check .
python -m pytest tests/test_model_card_completeness.py -v
```

- `ruff check .` — `All checks passed!`
- `pytest tests/test_model_card_completeness.py -v` — `3 passed`
