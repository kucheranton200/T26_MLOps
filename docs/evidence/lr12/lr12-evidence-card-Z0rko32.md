# Evidence Card ЛР12 — Кныш Радион (@Z0rko32)

**Роль в ЛР12:** Drift metric (PSI) owner  
**Команда:** team-2  
**Репозиторий:** https://github.com/kucheranton200/T26_MLOps  
**Ветка:** `lab12/zorko32-work`  
**Тег:** `lr12-v1` _(ставится координатором @GlooshSl после слияния всех PR ЛР12)_

---

## 1. Выполненные задачи

| Задача | Файл | Назначение |
|---|---|---|
| Числовой и категориальный PSI | `src/mlops_project/students/monitoring.py` | `compute_numeric_psi` (квантильные бины строятся строго на `reference`, для `Age`, `PrevGrade`, `AdmissionGrade`), `compute_categorical_psi` (учитывает новые категории в `current` со сглаживанием нулей, для `Gender`, `DaytimeAttendance`, `Scholarship`), агрегатор `compute_feature_drift` по всем 6 ранним признакам |
| Unit-тесты PSI | `tests/test_students_psi.py` | 5 тестов: нулевой PSI на идентичных окнах, детекция сдвига распределения, обработка новой категории без `nan`/`inf`, агрегация по 6 признакам, валидация пустых окон |

---

## 2. Локальная проверка

```powershell
python -m ruff check .
python -m pytest tests/test_students_psi.py -v
```

- `ruff check .` — `All checks passed!`
- `pytest tests/test_students_psi.py -v` — `5 passed`
- Сценарий drift-only (сдвиг только `Age` в `current` при неизменных остальных признаках): `Age` попадает в `drifted_features` (`PSI > 0.2`), что по политике даёт сигнал `investigate` без автоматического переобучения.
