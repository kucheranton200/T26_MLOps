# Evidence Card ЛР6 — Кучер Антон (@kucheranton200)

**Роль в ЛР6:** Quality reviewer  
**Команда:** team-2  
**Репозиторий:** https://github.com/kucheranton200/T26_MLOps  
**Ветка:** `lab6/kucheranton200-work`  
**Issue:** [#96](https://github.com/kucheranton200/T26_MLOps/issues/96)  
**Тег:** `lr6-v1` _(ставится координатором @GlooshSl после слияния всех PR ЛР6)_

---

## 1. Выполненные задачи (роль Quality reviewer)

| Задача | Файл | Назначение |
|---|---|---|
| Настройка `.dockerignore` | `.dockerignore` | Исключение из build context: `.git/`, `.github/`, `.venv/`, кэшей (`__pycache__/`, `.pytest_cache/`, `.ruff_cache/`), `docs/`, `reports/`, `.dvc/`, `mlflow.db`, `mlruns/`, `mlartifacts/`, `.env`, `.env.*`, `students/models/`, `students/reports/`, `students/data/` при сохранении `src/`, `tests/`, `data/`, `pyproject.toml`, `README.md` |
| Таблица рисков контейнеризации | `docs/reports/lr6-risks-table.md` | 6 рисков («риск — ограничение — команда проверки — ожидаемый сигнал — ответственный») |

---

## 2. Проверка build context и предусловий

```bash
docker version
docker compose version
git ls-files --eol | grep -i crlf
```

- `Docker Engine`: `29.6.1`, `Docker Compose`: `v5.3.1`.
- Проверка build context на изолированной копии с мок-`Dockerfile`:
  - В контексте присутствуют только: `src/`, `tests/`, `data/`, `scripts/`, `pyproject.toml`, `README.md`, `params.yaml`, `dvc.yaml`, `dvc.lock`.
  - В контексте отсутствуют: `.env`, `.git`, `.venv`, `docs/`, `reports/`, `mlflow.db`, `mlruns/`, `mlartifacts/`, `students/models/`, `students/reports/`, `students/data/`.
- `git ls-files --eol` — CRLF в отслеживаемых файлах отсутствует.

---

## 3. Практика Defect Injection

В соответствии с матрицей дефектов `docs/plans/lr6-plan.md`:

- **Дефект:** из `.dockerignore` во временной копии удалено правило `.env`, в корне создан фиктивный файл `.env` (`DUMMY_TOKEN=mock_secret_123`).
- **Команда проверки:** `docker build --no-cache --progress=plain -f Dockerfile.mock -t lr6-ctx-check:defect .`
- **Зафиксированный сигнал:**
  ```text
  #8 ... test ! -e /ctx/.env ...
  ERROR: failed to build: failed to solve: process "/bin/sh -c ls -la /ctx && test ! -e /ctx/.env ..." did not complete successfully: exit code: 1
  ```
- **Диагностика и восстановление:** при отсутствии `.env` в `.dockerignore` файл с секретами попадает в Docker build context и слои образа. Правило `.env` и `.env.*` возвращено в `.dockerignore`. При реальной утечке секрета в слой образа требуется немедленная ротация скомпрометированного токена, так как удаление файла в последующем слое не удаляет его из истории слоёв.
