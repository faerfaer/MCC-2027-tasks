# MCC-2027-tasks

Задачи Model Counting Competition, Track 1, для стенда репозитория
[MCC-2027](https://github.com/faerfaer/MCC-2027). Только задачи, без кода.

## Устройство

```
<год>/track1/<имя>.cnf.xz      например 2020/track1/mc2020_track1_017.cnf.xz
```

Ровно такую раскладку ждёт `stand/run.py` (`--root` = корень этого репозитория).
Годы: 2020, 2021, 2022, 2023, 2025, 2026.

**2024 год здесь не хранится ни в каком виде** — это отложенная выборка.
`.gitignore` не даёт добавить такие файлы, а проверка в Actions ловит их, если они всё же попали.

## Как получить задачи в чате

```sh
git clone --depth 1 https://github.com/faerfaer/MCC-2027-tasks /home/claude/MCC_TASKS
python3 stand/run.py --root /home/claude/MCC_TASKS ...
```

## Как добавлять

- Только `.cnf.xz`; один файл меньше 95 МБ (лимит GitHub — 100 МБ).
- Коммит по году: `git add 2022 && git commit -m "Track 1, 2022"` и пуш.
- Если пуш большой и обрывается — пушить по одному году.
- После заливки — список с контрольными суммами: `find . -name '*.cnf.xz' | sort | xargs sha256sum > SHA256SUMS`.

## Модели признаков (fm/)

`fm/configs/` — 127 промышленных моделей конфигураций из открытого набора
Sundermann et al., «Evaluating state-of-the-art #SAT solvers on industrial configuration spaces»
(EMSE 2023; репозиторий SoftVarE-Group/emse-evaluation-sharpsat, папка `cnf/`). Файлы — исходные
DIMACS без изменений, только сжаты в `.xz`. Automotive03–05 авторы не публикуют.

Список для стенда — `fm/FM_configs.csv` (те же колонки, что у разметки, плюс `source` и `mcc_dup`).
`mcc_dup` — задача Track 1 с тем же набором клауз: 20 из 127 моделей уже были в конкурсе.

```
python3 stand/run.py --cmd "..." --tasks путь/к/MCC_TASKS/fm/FM_configs.csv --root путь/к/MCC_TASKS ...
```

## Прогоны в Actions

`Stand` (Actions → Stand → Run workflow) — полный прогон стенда по всем уникальным задачам Track 1
нашими счётчиками (и при желании Ganak, d4); результаты — в ветку `results/stand-<label>`.

`QC` (Actions → QC → Run workflow) — квантовые схемы из `qc/` нашими счётчиками и Ganak.
Репозиторий публичный, поэтому минуты Actions здесь бесплатны. Код счётчиков берётся из приватного
MCC-2027 по токену только для чтения (секрет `MCC_READ`); наружу выкладываются только CSV с ответами,
в ветку `results/qc`.
