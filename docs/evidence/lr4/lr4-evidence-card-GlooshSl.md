# Evidence card: ЛР4

## Идентификация
- ФИО: Глущенко Вячеслав
- Группа: Т26УПМО-Т.МО41
- Команда: 2
- GitHub: @GlooshSl
- Роль: Release lead (координатор). В ЛР4 отвечал за план, генератор и набор данных варианта 10, отчёт `dvc metrics diff`, ревью PR команды, релизную записку, актуализацию плана и контрольную точку `lr4-v1`

## Контрольная версия
- Тег: https://github.com/kucheranton200/T26_MLOps/releases/tag/lr4-v1
- SHA коммита: см. страницу тега и `git rev-parse "lr4-v1^{commit}"` после слияния PR

## Собственный вклад
1. План ЛР4: issue #58, PR #59, файл `docs/plans/lr4-plan.md` (роли, задачи, интерфейс стадий `students/`, порядок слияния, решения команды, риски).
2. Генератор, эталонный датасет и регламент сдачи: issue #65, PR #66, ветка `lab4/glooshsl-work`, файлы `scripts/generate_students.py` (детерминированный генератор, `seed=42`, LF), `data/students_sample.csv` (1200 строк, 39503 байт, SHA-256 `0c383e205124527cde0931896b8df7b67e8d33dbc799ea0b2b1d7cad2220c64c`), обновление `docs/plans/lr4-plan.md`.
3. Сравнение конфигураций, релизная записка и актуализация плана: файлы `docs/reports/feature-configs.md`, `docs/releases/lr4-v1.md`, `docs/evidence/lr4/lr4-evidence-card-GlooshSl.md`, `docs/plans/lr4-plan.md`.
4. Черновики планов следующих этапов (в отдельных ветках): `lab5/glooshsl-work` (Draft PR #67, issue #74), `lab6/glooshsl-work` (Draft PR #69, issue #68), `lab7`–`lab16` (Draft PR #75–#84).

## Проверка коллег
- Ревью PR #71 (@Vikabh — ADR 0002, ADR 0003, `docs/data-card.md`, `README.md`, evidence card): Approve.
- Ревью PR #73 (@Z0rko32 — модули `src/mlops_project/students/*`, тесты `test_students_pipeline.py` и `test_students_train.py`, evidence card): Approve.
- Ревью PR #91 (@kucheranton200 — `scripts/compare_runs.py` с бутстрепом, `tests/test_compare_runs.py`, evidence card): Approve.

## Воспроизведение
Команды (PowerShell, Python 3.12.10, `core.autocrlf=false`):

```powershell
python -m pip install -e ".[dev,data,tracking]"
python -m ruff check .
python -m pytest -q
dvc repro students/dvc.yaml
dvc repro students/dvc.yaml
dvc status students/dvc.yaml
```

- `ruff check .`: `All checks passed!`
- `pytest -q`: `50 passed`
- Первый `dvc repro students/dvc.yaml`: пройдены все 5 стадий, `macro_f1 = 0.738775` (`early`)
- Второй `dvc repro students/dvc.yaml`: все 5 стадий пропущены (`Data and pipelines are up to date.`)
- `dvc metrics diff` при переключении `features.config: late`: `macro_f1` `0.73877` → `0.98804` (`+0.24927`); стадия `validate` пропущена.

## Обоснование
- Вариант 10 построен в изолированном каталоге `students/` и `src/mlops_project/students/`, не затрагивая корневой конвейер ЛР3 и тег `lr3-v1`.
- Поздняя конфигурация (`after_sem2`) даёт более высокий `macro_f1` (`0.988` против `0.739`), но опирается на оценки 1–2 семестров. Для раннего сигнала при зачислении пригодна только конфигурация `early`, поэтому она закреплена по умолчанию в `main`.
- Преждевременное слияние отдельных файлов ЛР5 и ЛР6 (PR #98, #125, #130) зафиксировано в таблице отклонений от плана без переписывания истории `main`, так как на работоспособность конвейера `students/` не влияет.

## Использование ИИ
Инструмент: ИИ-ассистент в IDE Antigravity. Цель: проверка структуры репозитория и PR, прогон локальных проверок, подготовка черновиков `feature-configs.md`, `lr4-v1.md` и этой карточки. Проверка: все команды (`ruff`, `pytest`, `dvc repro`, `dvc metrics diff`) запущены в рабочем окружении, номера PR/issue и метрики сверены с выводом терминала и GitHub.
