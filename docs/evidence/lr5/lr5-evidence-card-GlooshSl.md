# Evidence Card ЛР5 — Release lead (@GlooshSl)

## 1. Общая информация

- Лабораторная работа: ЛР5, вариант 10 — «Отчисление студентов»
- Роль: Release lead & Quality reviewer
- Ветка: `lab5/glooshsl-work`
- Issue / PR: [#74](https://github.com/kucheranton200/T26_MLOps/issues/74) / [#67](https://github.com/kucheranton200/T26_MLOps/pull/67)
- Проверка: 2026-12-09, базовый `main` — `346386c`

## 2. Артефакты

- `docs/plans/lr5-plan.md` — план и фактические отклонения.
- `reports/tests/lr5-pass.xml` — машинный отчёт полного прогона.
- `docs/reports/lr5-risks-table.md` — карта рисков и диагностических сигналов.

## 3. Практика Defect Injection

- Дефект: подмена выхода классификатора вероятностью `1.1`.
- Целевой Node ID: `tests/test_students_evaluation.py::test_evaluation_validates_probability_range`.
- Ожидаемый сигнал: `ValueError: Probabilities must be in [0.0, 1.0]`.
- Контроль: временная подмена входа теста приводит к ожидаемому отказу; после восстановления штатной проверки тест проходит.
- Дефект не внесён в рабочий код и не попадает в `main`.

## 4. Итоговая проверка

- `python -m ruff check .` — `All checks passed!`
- `python -m pytest -q --junitxml=reports/tests/lr5-pass.xml` — `62 passed`.
- Все тестовые данные и промежуточные артефакты изолированы через `tmp_path`.
