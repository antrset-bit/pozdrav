# Pozdravlyzer (Render/Docker) — Google Sheets gated broadcast bot

Поздравлятор-бот, который:
- читает **список разрешённых пользователей** из Google-таблицы (лист **Sheet1**, столбец **A**),
- при `/start` обновляет в таблице **логин** в столбце **B**,
- принимает дату рождения через `/birthday` и сохраняет её в столбец **C**,
- рассылает сообщения **только** пользователям, чьи ID указаны в столбце A.

## Команды
- `/start` — если ID есть в A, бот обновит username в столбце B
- `/birthday YYYY-MM-DD` *(или `DD.MM.YYYY`)* — сохранить дату рождения (столбец C)
- `/help` — краткая справка

**Админ-команды** (ID администратора задаются в `ADMIN_IDS`):
- `/list` — превью таблицы (первые строки)
- `/broadcast <текст>` — разослать всем, кто в столбце A
- `/add <user_id>` — добавить ID в таблицу
- `/remove <user_id>` — удалить ID из таблицы

## Требования
- Python 3.11+
- Telegram Bot API токен
- Google Service Account с доступом **Editor** к вашей таблице

## Переменные окружения
Смотри `.env.example`. Обязательные:
- `TELEGRAM_BOT_TOKEN`
- `ADMIN_IDS` (через запятую)
- `GOOGLE_SHEETS_URL` (ссылка на таблицу)
- Авторизация к Google: **либо** `GSPREAD_SERVICE_ACCOUNT_JSON` (путь к файлу JSON),
  **либо** `GOOGLE_SERVICE_ACCOUNT_JSON` (сырое содержимое JSON).

## Формат таблицы (Sheet1)
- **A** — `user_id` (целое число; список, кому можно писать)
- **B** — `username` (без `@`; обновляется при `/start`)
- **C** — `birthday` (`YYYY-MM-DD`)

> Первая строка может быть заголовком: `user_id | username | birthday`.
> Если таблица пустая — заголовок проставится автоматически.

## Локальный запуск (Docker)
```bash
docker build -t pozdravlyzer .

# Вариант 1: ключ сервис-аккаунта через файл
docker run --rm   -e TELEGRAM_BOT_TOKEN=XXX   -e ADMIN_IDS=12345,67890   -e GOOGLE_SHEETS_URL="https://docs.google.com/spreadsheets/d/1_5p8HQyi9fbFwQmje72QIZzZs22dtRg_J1CygpZm7qc/edit"   -e GOOGLE_SHEETS_SHEET=Sheet1   -e GSPREAD_SERVICE_ACCOUNT_JSON=/app/sa.json   -v /абсолютный/путь/к/sa.json:/app/sa.json:ro   pozdravlyzer

# Вариант 2: ключ в переменной окружения
docker run --rm   -e TELEGRAM_BOT_TOKEN=XXX   -e ADMIN_IDS=12345,67890   -e GOOGLE_SHEETS_URL="https://docs.google.com/spreadsheets/d/1_5p8HQyi9fbFwQmje72QIZzZs22dtRg_J1CygpZm7qc/edit"   -e GOOGLE_SHEETS_SHEET=Sheet1   -e GOOGLE_SERVICE_ACCOUNT_JSON="$(cat /абсолютный/путь/к/sa.json)"   pozdravlyzer
```

## Render.com
- Тип сервиса: **Background Worker**
- Команда запуска: `python pozdravlyzer_bot.py`
- Переменные окружения — как в `.env.example`
- Для `GOOGLE_SERVICE_ACCOUNT_JSON` вставьте всё содержимое JSON-ключа как значение env-переменной.
- Обязательно дайте сервис-аккаунту доступ **Editor** к таблице.

## Файлы
- `pozdravlyzer_bot.py` — основной код бота
- `requirements.txt` — зависимости
- `Dockerfile` — сборка контейнера
- `Procfile` — для Heroku/совместимых платформ (`worker: python pozdravlyzer_bot.py`)
- `.env.example` — образец переменных окружения
- `.dockerignore` — игнор в сборке Docker

## Примечания
- Рассылка возможна только тем, кто **присутствует в столбце A**.
- Telegram не позволяет писать тем, кто **никогда не взаимодействовал** с вашим ботом (ошибки будут в логах).
