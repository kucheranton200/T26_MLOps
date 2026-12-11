# ЛР5 — таблица рисков и проверок

Дата проверки: 2026-12-09. Базовый коммит: `346386c`.

| Риск | Проверка / Node ID | Ожидаемый сигнал | Фактический результат |
|---|---|---|---|
| Некорректная схема данных | `tests/test_students_contract.py` и `tests/test_data_contract.py` | Валидатор отклоняет диапазон, класс, пропуск, дубликат или размер | Покрыто, тесты проходят |
| Нарушение контракта модели | `tests/test_students_model_invariants.py::test_predict_proba_shape_range_and_row_sum` | Форма `(N, 3)`, вероятности `[0, 1]`, сумма строки `1 ± 1e-5` | Покрыто, тест проходит |
| Изменение порядка признаков | `tests/test_students_model_invariants.py::test_model_features_order` | `AssertionError: feature names mismatch` | Defect Injection подтверждён карточкой @Z0rko32 |
| Разрыв полного pipeline | `tests/test_students_integration_smoke.py::test_students_pipeline_end_to_end_smoke` | Ошибка конкретного шага validate → predict | Два сценария (`early`, `late`) проходят |
| Повреждение skops-артефакта | `tests/test_students_integration_smoke.py::test_pipeline_load_model_corrupted` | Контролируемое исключение загрузки | Покрыто через `pytest.raises`, тест проходит |
| Недопустимые вероятности оценки | `tests/test_students_evaluation.py::test_evaluation_validates_probability_range` | `ValueError: Probabilities must be in [0.0, 1.0]` | Defect Injection подтверждён этой карточкой |

## Итог проверки

`python -m ruff check .` — успешно.  
`python -m pytest -q --junitxml=reports/tests/lr5-pass.xml` — `62 passed`.
