# Доска задач команды

API канбан-доски с тремя колонками — «Запланировано», «В работе» и «Готово».

## Запуск

Нужны Docker с Compose v2 и OpenSSL. Распакуйте проект и перейдите в папку с `compose.yaml`.

```sh
test -f .env || printf 'POSTGRES_PASSWORD=%s\nJWT_SECRET=%s\n' \
  "$(openssl rand -hex 24)" "$(openssl rand -hex 32)" > .env
docker compose up --build -d --wait
```

Откройте [Swagger UI](http://127.0.0.1:8000/docs). Если в `.env` задан `API_PORT`, замените `8000` на этот порт.

## Тесты

```sh
docker compose exec api pytest -q
docker compose exec api python examples/e2e.py
```

После запуска `e2e.py` в базе останутся три учетные записи и уведомления.

## Дополнительные возможности

- Рекомендации по истории выполненных задач.
- Комментарии к задачам.
- Уведомления о назначениях, изменениях, удалении задач и новых комментариях.

## Проверка с одним пользователем

1. Зарегистрируйтесь через `POST /auth/register` и сохраните свой `id`.
2. Войдите через `POST /auth/login`. В **Authorize** вставьте `access_token` без `Bearer`.
3. Создайте две задачи типа `bug` через `POST /tasks`. В `member_ids` укажите свой `id`, например `[1]`.
4. Добавьте комментарий к первой задаче через `POST /tasks/{task_id}/comments` с `{"text":"Поиск работает"}`.
5. Закройте ее через `PATCH /tasks/{task_id}` с `{"status":"done"}`.

| Запрос | Результат |
| --- | --- |
| `GET /tasks/{task_id}/comments` | «Поиск работает» |
| `GET /board` | Первая задача в `done`, вторая в `planned` |
| `GET /stats` | `"done": 1` |
| `GET /me/recommendations` | Вторая задача |
| `GET /notifications` | Список пуст. Уведомления о своих действиях не приходят. |

## Схема базы данных

[Открыть схему отдельно](schema.svg)

```mermaid
erDiagram
    users ||..o{ tasks : "создает"
    users ||--o{ task_members : "исполняет"
    tasks ||--o{ task_members : "назначения"
    users ||--o{ task_completions : "выполнил"
    tasks ||--o{ task_completions : "исполнители при закрытии"
    users ||..o{ comments : "пишет"
    tasks ||..o{ comments : "обсуждение"
    users ||..o{ notifications : "получает"
    tasks |o..o{ notifications : "события"

    users {
        int id PK
        varchar(80) first_name
        varchar(80) last_name
        varchar(40) login UK
        varchar password_hash
        int token_version
    }
    tasks {
        int id PK
        varchar(200) title
        varchar(2000) description
        timestamptz created_at
        varchar(20) type
        varchar(20) status
        int author_id FK
    }
    task_members {
        int task_id PK, FK
        int user_id PK, FK
    }
    task_completions {
        int task_id PK, FK
        int user_id PK, FK
    }
    comments {
        int id PK
        int task_id FK
        int author_id FK
        varchar(2000) text
        timestamptz created_at
        timestamptz updated_at "NULL до правки"
    }
    notifications {
        int id PK
        int user_id FK
        int task_id FK "NULL после удаления задачи"
        varchar message
        timestamptz created_at
        timestamptz read_at "NULL до прочтения"
    }
```
