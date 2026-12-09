# ЛР5 v1 — релизная записка

Дата подготовки: 2026-12-09. Проект: `kucheranton200/T26_MLOps`, вариант 10.

## Состав

Релиз объединяет contract-, evaluation-, model-invariant и integration-smoke тесты для pipeline студентов. Проверяется путь `validate → preprocess → split → train → load → predict`, включая конфигурации `early` и `late`, форму вероятностей `(N, 3)`, детерминированность обучения и обработку повреждённого skops-файла.

## Проверка

```powershell
python -m ruff check .
python -m pytest -q --junitxml=reports/tests/lr5-pass.xml
```

Результат: `62 passed`; JUnit XML сохранён в `reports/tests/lr5-pass.xml`.

## Документы

- [План ЛР5](../plans/lr5-plan.md)
- [Таблица рисков](../reports/lr5-risks-table.md)
- [Evidence card Release lead](../evidence/lr5/lr5-evidence-card-GlooshSl.md)

Контрольный тег `lr5-v1` создаётся после финального ревью и слияния PR #67.
