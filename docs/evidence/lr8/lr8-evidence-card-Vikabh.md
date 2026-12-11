# Evidence Card ЛР8 — Бахарева Виктория (@Vikabh)

**Роль в ЛР8:** Branch rules & PR process owner  
**Команда:** team-2  
**Ветка:** `lab8/Vikabh-work`  
**Issue:** `#142`  
**PR:** `#153`  
**Тег релиза:** `lr8-v1`

## 1. Выполненные задачи
- Оформлен ADR 0006 по порядку gates (`quality` -> `container`), правам `permissions: contents: read`, `persist-credentials: false`, `concurrency` и запрету `pull_request_target`.
- Подготовлен отчёт `docs/reports/lr8-ci-security.md` (required checks `quality` и `container` для `main` / ограничение тарифа, запрет слияния на красных проверках и supply-chain риски по actions, токенам, образу с `${{ github.sha }}` без `latest` и отсутствию секретов и ПДн в `reports/`).
- Обновлён `README.md` (добавлен раздел про CI gates и required checks).
- Проведено ревью PR коллеги (`#103`, `[ЛР8] Quality job owner: обновление quality job в CI, тесты и evidence card #103`): https://github.com/kucheranton200/T26_MLOps/pull/103#issuecomment-7564046640

## 2. Controlled failure и восстановление
- **Дефект:** неверный тип в данных (временный тест валидации контракта данных в ветке `lab8/Vikabh-work`).
- **Упавший step:** `quality` / валидация контракта данных.
- **Negative run ID / ссылка:** `48390305053` — https://github.com/kucheranton200/T26_MLOps/actions/runs/48390305053
- **Исправляющий commit:** `b1f0ddd` (удаление временного теста в ветке `lab8/Vikabh-work`)
- **Green run ID / ссылка:** `48391598030` — https://github.com/kucheranton200/T26_MLOps/actions/runs/48391598030
- **Проверенный artifact (`diagnostics-<run_id>`):** в запусках `48390305053` и `48391598030` артефакты не прикреплены (`Artifacts: -`); секреты и ПДн не выводились.
