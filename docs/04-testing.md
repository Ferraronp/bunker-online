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

## ЛР6 — матрица обязательных требований

**Спецификация:** [FR-1…FR-9 и US-1…US-9](01-requirements.md). Все FR обязательны. CR-1 — предложение следующей версии, не включён в обязательный выпуск.  
**Проверки:** [backend/tests/test_release.py](../backend/tests/test_release.py), по одному именованному тесту на FR; полный набор включает 28 ранее существовавших тестов и 9 новых. Начальные данные создаются каждым тестом, комнаты и пользовательские паки в live-режиме удаляются после проверки. Запуск тестов: `docker compose run --build --rm -T tests`. Для конкретного FR: `docker compose run --rm -T tests python -m pytest -v tests/test_release.py -k fr5` (заменить номер).

| FR / US, роль | Исходные данные и действие | Ожидаемый результат по спецификации | Фактический результат (локально и в контейнерах CI) / тест |
|---|---|---|---|
| FR-1 / US-1, ведущий | Пак basic; POST /rooms с названием и ником; повтор с missing | Код из 6 hex-символов, токен, lobby, ведущий; missing → 404 без комнаты | Код, токен, lobby и 404 подтверждены; `test_release_fr1_create_room` |
| FR-2 / US-2, игрок | Вход Алисы по коду; повтор ника; после старта новый вход | Игрок и токен; дубликат 400, количество не растёт; поздний — зритель | Все утверждения выполнены; `test_release_fr2_join_and_duplicate` |
| FR-3 / US-3, ведущий | Старт с одним игроком; затем с двумя | 400 и lobby; затем round, личные руки | Оба исхода подтверждены; `test_release_fr3_start_with_minimum_players` |
| FR-4 / US-4, игрок | Два игрока, старт; закрытая профессия Алисы; попытка чужого card_id, затем раскрытие своей | Своя рука приватна, чужой ID отклонён, публикуется только выбранная карта | 400 и опубликованы только ID/значение выбранной карты; `test_release_fr4_private_cards_and_reveal` |
| FR-5 / US-5, игрок | Три игрока, попытка до voting; затем skip, замена на ID ведущего | 400 до voting; 200 в voting, один голос, приватный выбор | 400, 200, count=1, свой my_vote, чужой null, votes отсутствует; `test_release_fr5_vote_replace_and_privacy` |
| FR-6 / US-6, ведущий | Четыре игрока; подсчёт до голосования; следующий раунд; все skip; ничья 2:2; второй тур за одного | 400; round=2; пропуск без исключений; второй тур; исключение одного | Все исходы подтверждены, осталось три активных; `test_release_fr6_round_skip_tie_and_elimination` |
| FR-7 / US-7, зритель | Два игрока и зритель; старт; команда start и голос зрителя | own_hand=[], закрытых карт нет; 403 для команды, голос 400 | Публичное состояние и оба отказа подтверждены; `test_release_fr7_spectator_permissions` |
| FR-8 / US-8, администратор | Копия basic, неверный пароль; затем создать, изменить название, удалить с правильным паролем | 403 без записи; revision=1, затем 2, обновлённое название, после удаления 404 | CRUD, 403, 404 подтверждены; `test_release_fr8_pack_crud_and_password` |
| FR-9 / US-9, ведущий | Старт, следующий раунд, undo/finish от обычного игрока; undo и finish от ведущего | 403, раунд 2 не меняется; undo → round=1; finish → finished | Все утверждения выполнены; `test_release_fr9_undo_and_finish` |

### Фактические прогоны и ограничения

30.11.2026, Linux/Python 3.13.5, исходники игры из исходной копии и тесты ЛР4 с совпадающим Git blob, новые тесты ЛР6: `PYTHONPATH=. python -m pytest -q` → **37 passed in 3.82s**. Это проверка API с временной SQLite, не утверждение о запуске Docker на компьютере автора.

**Фактическая проверка контейнеров 30.11.2026, коммит `1233955f09571e64db7f430d7d15ac04159cc8ae`:**

| Прогон GitHub Actions | Автотесты в SQLite | Штатный запуск и проверки через PostgreSQL | Дополнительные проверки |
|---|---|---|---|
| [Push #46454167028](https://github.com/Ferraronp/bunker-online/actions/runs/46454167028) | 37 passed, 1 warning in 3.03s | db, api, app Healthy; /api/health: `{"ok":true}`; 9 passed in 0.72s | compileall, Compose config, frontend build — success |
| [PR #46454223565](https://github.com/Ferraronp/bunker-online/actions/runs/46454223565) | 37 passed, 1 warning in 4.88s | db, api, app Healthy; /api/health: `{"ok":true}`; 9 passed in 1.01s | compileall, Compose config, frontend build — success |

Все девять строк FR в матрице подтверждены также live HTTP-тестами на PostgreSQL: каждый `test_release_frN_…` завершился PASSED. Оба прогона используют чистый checkout GitHub Actions и одноразовые контейнеры, а тестовый SQLite не связан с игровой БД. Ручной браузерный прогон чистого клона на итоговом коммите main остаётся после merge; автоматические API-проверки не подменяют его.

### Ручная демонстрация

Откройте http://localhost:8080 после штатного запуска. Для FR-1 создайте комнату; FR-2 — второй профиль браузера/инкогнито и код; FR-3 — старт при двух участниках; FR-4 — раскройте профессию и сверяйте общую таблицу; FR-5 — откройте голосование, выберите skip и замените выбор, проверьте счётчик; FR-6 — подсчитайте, повторите при ничьей и переключите раунд; FR-7 — войдите зрителем; FR-8 — редактор паков, неверный и верный пароль, CRUD тестовой копии; FR-9 — следующий раунд, откат, завершение. Для развилок используйте 4 участника и отдельные профили. Сверяйте с таблицей. Подробности: [развёртывание](05-deployment.md).

**Финальная проверка (задача 4):** после реального merge зафиксировать SHA итогового коммита main, выполнить обе команды в отдельном чистом клоне, пройти сценарий, записать фактический результат, затем поставить тег lab-6. Текущий stacked PR не является завершённым выпуском.
