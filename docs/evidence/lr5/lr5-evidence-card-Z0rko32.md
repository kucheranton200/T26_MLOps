# Evidence Card ЛР5 — Кныш Радион (@Z0rko32)

**Роль в ЛР5:** Model test engineer  
**Команда:** team-2  
**Репозиторий:** https://github.com/kucheranton200/T26_MLOps  
**Ветка:** `lab5/zorko32-work`  
**Базовый коммит main:** `8735ae2`
**Issue:** [#97](https://github.com/kucheranton200/T26_MLOps/issues/97)  
**Тег:** [`lr5-v1`](https://github.com/kucheranton200/T26_MLOps/releases/tag/lr5-v1)

---

## 1. Выполненные задачи (роль Model test engineer)

| Задача | Файл | Назначение |
|---|---|---|
| Тесты инвариантов модели `skops` | `tests/test_students_model_invariants.py` | Изолированный прогон `preprocess -> split_data -> train` в `tmp_path` на `data/students_sample.csv`: проверка `skops.io.get_untrusted_types == []`, наличия `predict_proba`, формы `(N, 3)`, диапазона `[0, 1]`, суммы вероятностей `1.0 ± 1e-5`, порядка и числа признаков (`early` — 6, `late` — 12), классов `[0, 1, 2]` и детерминированности обучения (`pytest.approx`) |
| Таблица ролей | `docs/team-roles.md` | Добавлена строка роли `@Z0rko32` для ЛР5 |

---

## 2. Локальная проверка

```powershell
python -m ruff check .
python -m pytest tests/test_students_model_invariants.py -v
python -m pytest -q
```

- `ruff check .` — `All checks passed!`
- `pytest tests/test_students_model_invariants.py -v` — `5 passed`
- `pytest -q` — `55 passed` на момент выполнения личной задачи (тесты изолированы через `tmp_path`, `data/students_sample.csv` используется только на чтение).
- После объединения LR5 в `main` общий прогон составил `62 passed`; JUnit: `reports/tests/lr5-pass.xml`.

---

## 3. Практика Defect Injection

В соответствии с матрицей контролируемых дефектов из плана ЛР5:

- **Вносимый дефект:** нарушение порядка признаков при передаче в обучение/проверку (`header` признаков не совпадает с `DEFAULT_EARLY_FEATURES` / `DEFAULT_LATE_FEATURES`).
- **Целевой тест (Node ID):** `tests/test_students_model_invariants.py::test_model_features_order`
- **Ожидаемый и воспроизведённый сигнал об ошибке:**
  ```text
  FAILED tests/test_students_model_invariants.py::test_model_features_order[early_features]
  AssertionError: feature names mismatch: expected ['Age', 'Gender', 'DaytimeAttendance', 'Scholarship', 'PrevGrade', 'AdmissionGrade'], got [...]
  ```
- **Восстановление:** дефект не попадает в коммиты; после возврата исходного порядка признаков личный набор проходил (`55 passed`), затем общий интегрированный набор — `62 passed`.
