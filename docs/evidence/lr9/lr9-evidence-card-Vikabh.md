# Evidence Card ЛР9 — Бахарева Виктория (@Vikabh)

Роль в ЛР9: Validate & Data contract owner  
Вариант: 10 («Отчисление студентов»)  
Команда: team-2  
Ветка: lab9/Vikabh-work  
Issue: #154  
PR: #<впишешь_после_создания_PR>  
Контрольная точка: lr9-v1

## 1. Выполненные задачи
- Реализована чистая функция validate_stage и Prefect @task validate без retries в src/mlops_project/students/orchestration.py.
- Настроено формирование отчёта 01-validation.json в --run-dir с диагностикой ошибок контракта данных (passed: true на эталонном датасете data/students_sample.csv, 1200 строк и 13 столбцов, contract_version: 2.0.0).
- Выполнено ревью PR коллеги по ЛР9 (#105): https://github.com/kucheranton200/T26_MLOps/pull/105#pullrequestreview-6269566605

## 2. Controlled failure (роль Validate & Data contract owner)
- Сценарий: запуск на временном CSV без обязательного столбца Target (1200 строк, 12 столбцов; временный файл удалён и в репозиторий не добавлялся).
- Упавшая task: validate (без retries).
- Run ID / время запуска: 2026-12-09T21:19:44.927987+00:00 (прогон в Google Colab по ветке lab9/Vikabh-work).
- Тип ошибки / диагностика: ValueError: Data contract validation failed: Missing required columns: ['Target'], зафиксировано в 01-validation.json ("passed": false, "code": "missing_columns", "columns": ["Target"]).
- Восстановление: повторный прогон на эталонном data/students_sample.csv проходит без ошибок ("passed": true, "errors": []).
