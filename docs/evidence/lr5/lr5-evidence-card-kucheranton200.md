# Evidence Card ЛР5 — Кучер Антон (@kucheranton200)

**Роль в ЛР5:** Integration engineer  
**Команда:** team-2  
**Репозиторий:** https://github.com/kucheranton200/T26_MLOps  
**Ветка:** `lab5/kucheranton200-work`  
**Issue:** [#94](https://github.com/kucheranton200/T26_MLOps/issues/94)  
**Тег:** [`lr5-v1`](https://github.com/kucheranton200/T26_MLOps/releases/tag/lr5-v1)

---

## 1. Выполненные задачи (роль Integration engineer)

| Задача | Файл | Назначение |
|---|---|---|
| Сквозной интеграционный smoke-тест | `tests/test_students_integration_smoke.py` | Полный изолированный прогон `validate -> preprocess -> split -> train -> load -> predict -> evaluate` в `tmp_path` для обеих конфигураций (`early`, `late`), проверка формы `predict_proba` `(N, 3)` и суммы вероятностей `1.0 ± 1e-5`, а также негативный тест `test_pipeline_load_model_corrupted` |
| Генерация JUnit XML в CI | `.github/workflows/ci.yml` | Добавлен флаг `--junitxml=reports/tests/lr5-ci.xml` в шаг запуска `pytest` для машинной отчётности по пирамиде тестов |

---

## 2. Локальная проверка и JUnit XML

```bash
.venv/bin/ruff check .
.venv/bin/pytest -q --junitxml=/tmp/lr5-ci.xml
```

- `ruff check .` — `All checks passed!`
- `pytest -q --junitxml=/tmp/lr5-ci.xml` — личный прогон на момент выполнения PR: `53 passed` (включая 3 новых integration smoke-теста).
- После объединения всех LR5 PR итоговый прогон составил `62 passed`; JUnit: `reports/tests/lr5-pass.xml`.
- Все тесты изолированы через `tmp_path`, эталонные файлы `data/students_sample.csv` и `data/students_contract.json` используются только для чтения.

---

## 3. Практика Defect Injection

В соответствии с матрицей дефектов `docs/plans/lr5-plan.md`:

- **Вносимый дефект:** запись повреждённых байтов (`b"CORRUPTED_NON_SKOPS_BYTES"`) вместо валидного skops-архива модели.
- **Целевой тест (Node ID):** `tests/test_students_integration_smoke.py::test_pipeline_load_model_corrupted`
- **Зафиксированный сигнал об ошибке:**
  ```text
  FAILED tests/test_students_integration_smoke.py::test_pipeline_load_model_corrupted
  ...
  src/mlops_project/students/evaluate.py:69: in _load_skops
      unknown_types = sio.get_untrusted_types(file=model_path)
  ...
  E   zipfile.BadZipFile: File is not a zip file
  ```
- **Восстановление:** контроль загрузки повреждённого файла подтверждён перехватом контролируемого исключения `zipfile.BadZipFile` через `pytest.raises`, после чего все 53 теста перешли в статус `PASSED`.
