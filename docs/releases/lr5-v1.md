# Релизная записка ЛР5: lr5-v1

Команда: 2  
Репозиторий: https://github.com/kucheranton200/T26_MLOps  
Контрольная точка: tag `lr5-v1`  
Ответственный за выпуск: @GlooshSl  
Основание: ЛР5 — тестирование данных, модели и pipeline, вариант 10 («Отчисление студентов»).

---

## Что выпущено

Объединена изолированная пирамида тестирования конвейера `students/`:

- contract-тесты схемы данных и негативных сценариев;
- evaluation-тесты macro-F1, границ вероятностей и вырожденных классов;
- model-invariant тесты skops bundle, формы `predict_proba`, порядка признаков и детерминированности;
- integration smoke-тест полного пути `validate → preprocess → split → train → load → predict` для `early` и `late`;
- проверка загрузки повреждённого skops-артефакта;
- генерация JUnit XML в CI и итогового отчёта.

Исходные данные и модели не изменяются тестами: временные выборки и артефакты создаются через `tmp_path`.

---

## Проверка воспроизводимости

Выполнено 09.12.2026 на Windows (PowerShell, Python 3.12):

```powershell
python -m pip install -e ".[dev,tracking]"
python -m ruff check .
python -m pytest -q --junitxml=reports/tests/lr5-pass.xml
```

Результат:

- `ruff check .` — `All checks passed!`;
- `pytest` — `62 passed`;
- два CI quality workflow — `success`;
- JUnit XML: `reports/tests/lr5-pass.xml`.

---

## Контролируемые дефекты

Для всех пяти ролей зафиксированы сценарии Defect Injection с Node ID, ожидаемым сигналом, логом отказа и восстановлением. Проверены нарушение порядка признаков, единственный класс, повреждённый skops-файл и вероятность вне диапазона `[0, 1]`. Дефекты не попали в принимаемый `main`.

Сводка: [docs/reports/lr5-risks-table.md](../reports/lr5-risks-table.md).  
Карточка Release lead: [docs/evidence/lr5/lr5-evidence-card-GlooshSl.md](../evidence/lr5/lr5-evidence-card-GlooshSl.md).

---

## Состав работы

| Часть | Issue / PR | Результат |
|---|---|---|
| Fixtures и contract | #124 / #125 | слито в `main` |
| Evaluation tests | #87 / #92 | слито коммитом `69cfc0c` |
| Model invariants | #97 / #99 | слито коммитом `d16f6c7` |
| Integration smoke и JUnit | #94 / #95 | слито коммитом `346386c` |
| Release lead и отчётность | #74 / #67 | слито коммитом `3fd82f4` |

Подробный план и отклонения: [docs/plans/lr5-plan.md](../plans/lr5-plan.md).

---

## Ограничения

- Тесты не требуют внешнего сервера или сети.
- JUnit-файл является машинным результатом запуска, а не ручной сводкой.
- Контролируемые дефекты применялись только временно и не входят в тег `lr5-v1`.
- Следующий этап — LR6: контейнеризация; Draft-план уже открыт в PR #69.
