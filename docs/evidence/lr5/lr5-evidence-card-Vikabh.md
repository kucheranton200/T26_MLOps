# Карточка доказательств ЛР5 — @Vikabh

## 1. Общая информация
- **Лабораторная работа:** ЛР5 — Тестирование данных, модели и pipeline (вариант 10 — «Отчисление студентов»)
- **Участник:** Бахарева Виктория (`@Vikabh`)
- **Роль в ЛР5:** Evaluation test engineer
- **Рабочая ветка:** `lab5/Vikabh-work`
- **Issue:** `#87`
- **Pull Request:** `#92`
- **Тег:** [`lr5-v1`](https://github.com/kucheranton200/T26_MLOps/releases/tag/lr5-v1)

## 2. Выполненные задачи и артефакты
- Разработан модуль unit-тестов оценки качества `tests/test_students_evaluation.py`:
  - `test_compute_metrics_expected_values` — проверка расчёта основной метрики `macro_f1`, поклассовых метрик (`f1_dropout`, `f1_enrolled`, `f1_graduate`), справочной `weighted_f1`, количества тестовых примеров `n_test` и попадания значений в отрезок `[0.0, 1.0]`.
  - `test_evaluation_rejects_mismatched_lengths` — проверка отказа (`ValueError: Length mismatch`) при несовпадении длин `y_true` и `y_pred` или пустых входах.
  - `test_evaluation_validates_probability_range` — проверка валидации вероятностей предсказаний на принадлежность диапазону `[0.0, 1.0]`.
  - `test_evaluation_raises_on_single_class` — проверка отказа (`ValueError` с диагностическим сообщением `at least two classes`) при подаче вырожденной целевой переменной с одним классом.
- Обеспечена изоляция тестов без зависимости от сетевых сервисов, MLflow-сервера и модификации эталонных файлов `data/students_sample.csv` и `data/students_contract.json`.
- После объединения всех PR итоговый набор тестов в `main` прошёл: `62 passed`; JUnit-отчёт сохранён в `reports/tests/lr5-pass.xml`.

## 3. Практика Defect Injection
- **Сценарий по матрице дефектов:** подача выборки с единственным классом целевой переменной (`y_true = [2, 2, 2]`, `y_pred = [2, 2, 2]`) при вызове проверки/оценки предсказаний.
- **Целевой тест (Node ID):** `tests/test_students_evaluation.py::test_evaluation_raises_on_single_class`
- **Ожидаемый сигнал об ошибке:** исключение `ValueError` с диагностическим сообщением, содержащим `at least two classes` (`pytest.raises(ValueError, match="at least two classes")`).
- **Наблюдаемый результат:** при отключении проверки вырождения классов (`len(unique_classes) < 2`) функция расчёта метрик `compute_metrics` молча возвращала нулевые значения F1 по отсутствующим классам (`zero_division=0`), из-за чего тест `tests/test_students_evaluation.py::test_evaluation_raises_on_single_class` падал с `Failed: DID NOT RAISE <class 'ValueError'>`. После восстановления проверки вырождения классов тест успешно перехватывает `ValueError` и проходит.
- **Статус восстановления:** контрольный дефект устранён, в рабочую ветку `lab5/Vikabh-work` и `main` зафиксирован только исправный код.

## 4. Команды проверки и ревью
- Запуск тестов оценки качества: `python -m pytest tests/test_students_evaluation.py -q`
- Проверка линтера: `python -m ruff check .`
- **Взаимное ревью в команде:** проведено ревью pull request `#99` (`@Z0rko32`) — https://github.com/kucheranton200/T26_MLOps/pull/99#pullrequestreview-6198071007
