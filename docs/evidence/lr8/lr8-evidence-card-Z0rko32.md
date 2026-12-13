# Evidence Card ЛР8 — Кныш Радион (@Z0rko32)

**Роль в ЛР8:** CI/security contract reviewer  
**Отличие от роли в ЛР7:** в ЛР7 отвечал за API-контракт (`X-Request-ID`, ревью #101/#141), в ЛР8 перешёл на проверку безопасности и контракта CI-workflow (`.github/workflows/ci.yml`).  
**Команда:** team-2  
**Репозиторий:** https://github.com/kucheranton200/T26_MLOps  
**Ветка:** `lab8/zorko32-work`  
**Базовый коммит main:** `7ef9c4d` (`lr7-v1`)  
**Тег:** `lr8-v1` _(ставится координатором @GlooshSl после слияния всех PR ЛР8)_

---

## 1. Выполненные задачи

| Задача | Файл | Назначение |
|---|---|---|
| Тест CI-контракта и безопасности | `tests/test_ci_contract.py` | Проверяет `.github/workflows/ci.yml`: минимальные права `permissions: contents: read`, запрет `pull_request_target`, запрет `:latest` в Docker-тегах, обязательные шаги `quality` (`ruff check`, `validate_data`, `pytest`), а также при наличии блоков ЛР8 (и в 7 unit-тестах полного контракта) — `concurrency` (`cancel-in-progress: true`), `container.needs: quality`, `persist-credentials: false`, immutable tag `${{ github.sha }}` и `actions/upload-artifact` с `if: always()` и `retention-days` |
| Ревью PR коллег ЛР8 | PR #103 (`@kucheranton200`), PR #153 (`@Vikabh`) | Одобрены без мерджа (`APPROVED`, CI зелёный) |

---

## 2. Инженерное решение и альтернатива

- **Решение:** реализовать единую функцию `validate_ci_workflow(..., require_lr8_full=...)`, которая на текущем `main` (`lr7-v1`) строго проверяет базовые инварианты и автоматически активирует проверки `container`/`concurrency`/`upload-artifact` по мере слияния PR #168 и PR #76, а также покрыть все 6 нарушений безопасности параметризованными негативными тестами.
- **Отвергнутая альтернатива:** жёстко требовать секцию `container` в `.github/workflows/ci.yml` до слияния PR #168 (`@kerty0`), что сломало бы CI на ветке `lab8/zorko32-work` и заблокировало независимое ревью.

---

## 3. Локальная проверка

```powershell
python -m ruff check .
python -m pytest tests/test_ci_contract.py -v
```

- `ruff check .` — `All checks passed!`
- `pytest tests/test_ci_contract.py -v` — `8 passed`
- Окончания строк — строго LF, секреты отсутствуют.

---

## 4. Ожидающие интеграционные проверки

- Controlled failure по роли `@Z0rko32` (синтаксическая ошибка в `Dockerfile` → падение стадии `Build immutable image tag` в job `container`) выполняется на интегрированном `ci.yml` после слияния PR #168 (`@kerty0`) и PR #76 (`@GlooshSl`).
