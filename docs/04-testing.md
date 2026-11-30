# Автоматические проверки — лабораторная № 4

**Проект:** «Последний рубеж», версия игры 0.6.0.  
**Объект проверки:** контракт голосования [`POST /api/rooms/{room_id}/vote`](interface-contract.md), требования **FR-5**, сценарий **US-5**.

## 1. Тест-кейсы

Тесты реализованы в [`backend/tests/test_api.py`](../backend/tests/test_api.py) с использованием `FastAPI TestClient`. Для каждого теста поднимается изолированная тестовая SQLite-БД, создаются новая комната и участники: живой сервер, PostgreSQL и внешние сервисы **не требуются**.

| Тест | Подготовка / вход | Проверяемый результат |
|---|---|---|
| `test_contract_vote_skip_updates_only_voters_private_state` | Три активных игрока, ведущий запускает партию и открывает голосование; игрок отправляет `{"target":"skip"}`, после чего меняет голос на `host.player_id`. | HTTP 200 `{"ok":true}`; личный `state.my_vote`; `vote_count=1`, не увеличивается при замене; другой участник не получает чужой выбор или сырые `votes`. |
| `test_contract_vote_before_voting_is_http_400_without_recording` | Два игрока; ведущий запустил партию, но не открыл голосование (фаза `round`); игрок отправляет `{"target":"skip"}`. | HTTP 400 `{"detail":"Голосовать сейчас нельзя"}`; фаза остаётся `round`; `vote_count=0`, `my_vote=null`. |

Оба теста сопоставимы с успешным и ошибочным примерами в лабораторной № 3. Дополнительно уже существующий `test_skip_and_tie_runoff` проверяет пропуск и второй тур голосования.

## 2. Локальная проверка

Требуется Python 3.12 (как в CI). Команды запуска уже приведены в [README → «Тесты и проверки»](../README.md#тесты-и-проверки).

```bash
cd backend
python -m pip install -r requirements-dev.txt
PYTHONPATH=. python -m pytest -q
```

Для запуска только новых тестов: `PYTHONPATH=. python -m pytest -q -k contract_vote`.  
В Windows PowerShell: `$env:PYTHONPATH='.'; python -m pytest -q`.  
Проверить сборку фронтенда: `cd frontend && npm install && npm run build`.

**Локальная проверка корректной версии тестов:** Linux, Python 3.13.5, 10.11.2026: `28 passed` (26 исходных + 2 новых). CI использует Python 3.12. Сборка фронтенда локально в этой проверке не подтверждена.

## 3. GitHub Actions

Workflow: [`.github/workflows/ci.yml`](../.github/workflows/ci.yml).

- Триггеры: `pull_request` с целью `main` при открытии/новом коммите/повторном открытии; также `push`.
- Job `backend`: checkout, Python 3.12, установка `backend/requirements-dev.txt`, **`python -m compileall -q backend/app`** и `PYTHONPATH=. pytest -q`.
- Job `frontend`: checkout, Node.js 22, `npm install`, `npm run build` (TypeScript + Vite).
- В CI тесты локальные; реальный PostgreSQL или внешние API не нужны.

## 4. Доказательство отрицательного и положительного прогона

Согласно заданию, в **первом коммите** ветки `lab-4` в новом тесте намеренно ожидается HTTP **201** вместо реального **200**. Это *временный дефект теста*, а не ошибка API: проверка должна упасть на сравнении `200 != 201`. Во **втором отдельном коммите** ожидание восстанавливается на `200`; после него тесты должны пройти.

**Подтверждённые запуски GitHub Actions для коммитов PR #8:**

- 🔴 **[Failed — run 42851272229](https://github.com/Ferraronp/bunker-online/actions/runs/42851272229)** на коммите `69d9692`. Job `backend`: `1 failed, 27 passed`, причина — `assert 200 == 201` в `test_contract_vote_skip_updates_only_voters_private_state`; job `frontend` прошёл.
- 🟢 **[Passed — run 42851472623](https://github.com/Ferraronp/bunker-online/actions/runs/42851472623)** на отдельном исправляющем коммите `c3d99a6`. Job `backend`: `28 passed`, job `frontend`: успешно (`npm run build`). Компиляция Python прошла.

Оба приведённых прогона вызваны событием `push` в ветке `lab-4` (открытого PR #8); workflow также настроен на `pull_request` в `main`. Ссылки продублированы в описании PR.

## 5. Ревью и завершение

Другой участник команды (либо другой студент при индивидуальной работе) просматривает тесты и CI, оставляет содержательный комментарий. После исправлений и успешного CI PR сливается в `main`, тег `lab-4` ставится на итоговый коммит. До реального ревью, merge и тега работа остаётся на проверке.


## ЛР5 — проверка текущего свойства CR-1

**Исходное требование:** [FR-5 / US-5](01-requirements.md#us-5--голосование-fr-5) и [контракт POST /vote](interface-contract.md); [CR-1 #9](https://github.com/Ferraronp/bunker-online/issues/9). Проверяем действующую версию, а не будущий DELETE.  
**Коммит проверяемой версии:** [`cf3157e65f547a1e15524fdf9654ed34bc69685e`](https://github.com/Ferraronp/bunker-online/commit/cf3157e65f547a1e15524fdf9654ed34bc69685e).  
**Код:** [схема CR-1](03-architecture.md#cr-1-путь-голоса); `cast_vote` присваивает `state.votes[actor.id]=target`, `public_state` удаляет `votes` из ответа и вычисляет персональные поля. `vote` в API сохраняет результат.

| Исходное состояние и действие | Ожидание | Наблюдение по тесту |
|---|---|---|
| Ведущий, Алиса и другой игрок; старт и open_vote; Алиса голосует skip | 200, ok=true, my_vote=skip, vote_count=1; у другого my_vote=null, votes отсутствует | Все утверждения выполнены |
| Алиса заменяет skip на ID ведущего | 200, ok=true, новый my_vote, vote_count всё ещё 1 | Все утверждения выполнены |
| Два игрока, фаза round, отправка skip до open_vote | 400, «Голосовать сейчас нельзя», count=0, my_vote=null, round | Все утверждения выполнены |

**Повторение:** `cd backend`, `python -m pip install -r requirements-dev.txt`, `PYTHONPATH=. python -m pytest -q -k contract_vote` (PowerShell: `$env:PYTHONPATH='.'; python -m pytest -q -k contract_vote`). Тесты `test_contract_vote_skip_updates_only_voters_private_state` и `test_contract_vote_before_voting_is_http_400_without_recording`.

**Факт 30.11.2026:** локально на Python 3.13.5 воспроизведены исходники приложения и тестовый файл из lab-4 (Git blob тестов `f86f8b9d554c19949406b3628a414bf2e48899d9`; исходные main.py/game.py/db.py совпадают с репозиторием). Команда `PYTHONPATH=. python -m pytest -q` → **28 passed in 2.73s**. Дополнительно [реальный CI базового коммита](https://github.com/Ferraronp/bunker-online/actions/runs/42851937069) от 10.11.2026: **28 passed, 1 warning in 3.86s**, frontend success. Это проверка через HTTP API/FastAPI TestClient с SQLite, не браузерный или PostgreSQL-прогон.

**Вывод:** выбранное свойство текущей реализации подтверждено. Дефект данного свойства не обнаружен; отдельный bug issue не требуется. Будущий CR остаётся открытым.
