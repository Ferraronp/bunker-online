# Архитектура

## CR-1. Путь голоса

Исходная архитектура (ЛР5, вариант 1Б). Сплошные связи — текущий код; пунктир — предполагаемое изменение CR-1. Схема относится к [FR-5 / US-5](01-requirements.md#us-5--голосование-fr-5) и [разбору CR-1](02-validation.md#cr-1-отзыв-голоса).

```mermaid
flowchart TD
  U["Игрок"] --> UI["React: кнопки голосования / vote(target)"]
  UI -->|"POST /api/rooms/{id}/vote"| API["FastAPI: vote()"]
  API --> AUTH["load_room(lock=True), authorized()"]
  AUTH --> GAME["game.cast_vote(): фаза, права, цель"]
  GAME -->|"checkpoint + копия state"| DB["SQLAlchemy Room.state.votes / PostgreSQL"]
  DB -->|"commit"| HUB["Hub.notify(): sync"]
  HUB -->|"WebSocket sync"| UI
  UI -->|"GET /api/rooms/{id}"| GET["get_room() + public_state()"]
  GET --> DB
  GET -->|"my_vote, vote_count, voted"| UI
  UI -.->|"будущий DELETE /vote"| DEL["будущий withdraw_vote()"]
  DEL -.-> AUTH
  DEL -.->|"удаление своего ключа"| DB
  DEL -.-> HUB
```

| Компонент | Реальный файл / функция | Влияние CR-1 (будущее) |
|---|---|---|
| Браузер React | [frontend/src/main.tsx](../frontend/src/main.tsx), `vote(target)`, панель голосования, `request`, обработчик `ws.onmessage` | Кнопка отзыва при наличии my_vote, DELETE, обновление состояния; не показывать чужой выбор. |
| HTTP API | [backend/app/main.py](../backend/app/main.py), `VoteRequest`, `vote`, `load_room`, `authorized`, `get_room` | Новый DELETE-обработчик с той же авторизацией/блокировкой; commit и sync после изменения. POST без изменений. |
| Правила игры | [backend/app/game.py](../backend/app/game.py), `cast_vote`, `checkpoint`, `public_state`, `action` (resolve_vote) | Добавить withdraw_vote, удалить ключ собственного голоса, не раскрывать словарь; подсчёт работает с оставшимися голосами. |
| Хранение | [backend/app/db.py](../backend/app/db.py), `Room.state` JSON, `undo_stack` | Структура данных та же, миграция не нужна; изменить состояние копированием, учесть откат. |
| Синхронизация | [backend/app/main.py](../backend/app/main.py), `Hub.notify`, WebSocket | Общий sync, затем персональный GET. Формат события не меняется. |
| Автопроверки | [backend/tests/test_api.py](../backend/tests/test_api.py) | Повторить контрактные и регрессионные тесты; для будущего DELETE добавить проверки из CR. |

Ведущий участвует в голосовании как игрок, поэтому отзыв не должен позволять ему удалять чужие голоса. База хранит словарь `voter_id -> target`, где target — идентификатор или skip. `public_state` удаляет словарь из публичной копии, вычисляет счётчик и выбор текущего зрителя. Технические границы: PostgreSQL + FastAPI + React, одна доверенная локальная/VPN-сеть, Discord — внешний голосовой канал без API-интеграции.

[Проверка свойства текущей реализации](04-testing.md#лр5--проверка-текущего-свойства-cr-1).
