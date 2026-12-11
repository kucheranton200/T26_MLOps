# Evidence Card ЛР9 — Release lead & Orchestration tests owner

**Владелец:** `@GlooshSl`  
**Проект:** `kucheranton200/T26_MLOps`  
**Лаборатория:** ЛР9, вариант 10  
**Статус:** draft, не является доказательством завершения лабораторной

## Моя зона ответственности

- тесты stage-контрактов, retry policy и quality gate;
- проверка повторяемости и структуры run-артефактов;
- release note и итоговая трассируемость.

## Проверяемый протокол

```powershell
python -m ruff check .
python -m pytest -q tests/test_students_orchestration.py
python -m mlops_project.students.orchestration `
  --data data/students_sample.csv `
  --contract data/students_contract.json `
  --run-dir reports/prefect/lr9-success `
  --model students/models/lr9-model.skops `
  --feature-config early `
  --random-state 42 `
  --minimum-macro-f1 0.40
```

## Что будет зафиксировано после интеграции

- commit SHA и версии Python/Prefect;
- список stage-файлов и SHA-256;
- успешный повторный запуск и сравнение хэшей;
- controlled quality failure с `04-evaluation.json` до исключения;
- transient retry с первой ошибкой и успешным повтором;
- CI run, review и ссылки на итоговые PR.

## Открытые пункты

Публичный API `orchestration.py`, stage-функции и командные run-артефакты ещё должны прийти из соответствующих ролей. До этого карточка намеренно не содержит выдуманных результатов.
