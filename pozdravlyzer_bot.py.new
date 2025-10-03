
#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Pozdravlyzer — Telegram broadcast bot restricted by Google Sheet.

Requirements:
  - python-telegram-bot>=21.0
  - gspread==6.1.4
  - google-auth==2.34.0

Behavior:
  - Only users whose Telegram user_id is listed in Sheet1 column A of the given
    Google Sheet can interact and receive messages.
  - When an allowed user sends /start, their username is recorded/updated in column B.
  - Users can set their birthday via /birthday YYYY-MM-DD; date is stored in column C.
  - Admins (ADMIN_IDS) can /broadcast <text> to all IDs listed in column A.
  - Admins can /list to see the table snapshot and /remove or /add rows if needed.

Environment variables:
  TELEGRAM_BOT_TOKEN          — Telegram bot token (required)
  ADMIN_IDS                   — Comma-separated admin IDs, e.g. "123,456" (required)
  LOG_FILE                    — Optional path to a log file (default: pozdravlyzer.log)

  GOOGLE_SHEETS_URL           — Full URL of the spreadsheet (required)
  GOOGLE_SHEETS_SHEET         — Worksheet name (default: Sheet1)
  GSPREAD_SERVICE_ACCOUNT_JSON — Path to service account JSON key (preferred)
  GOOGLE_SERVICE_ACCOUNT_JSON  — (Alternative) Raw JSON content for the service account

Deployment notes (Render/Docker):
  - Prefer mounting the service account JSON and point GSPREAD_SERVICE_ACCOUNT_JSON to it.
  - Alternatively, put the JSON content into GOOGLE_SERVICE_ACCOUNT_JSON env var.

Sheet layout (Sheet1):
  Column A — user_id (integer)
  Column B — username (@handle without @, or empty)
  Column C — birthday (YYYY-MM-DD)

"""

import asyncio
import logging
import os
import re
from datetime import datetime
from typing import List, Optional, Tuple, Dict

import gspread
from google.oauth2.service_account import Credentials
from telegram import Update
from telegram.constants import ParseMode
from telegram.ext import (
    Application,
    ApplicationBuilder,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)

# -------------------------- Logging -----------------------------------------
LOG_FILE = os.getenv("LOG_FILE", "pozdravlyzer.log")
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[logging.StreamHandler(), logging.FileHandler(LOG_FILE, encoding="utf-8")],
)
logger = logging.getLogger("pozdravlyzer")

# -------------------------- Config ------------------------------------------
TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
if not TOKEN:
    raise RuntimeError("TELEGRAM_BOT_TOKEN is required")

ADMIN_IDS = {int(x.strip()) for x in os.getenv("ADMIN_IDS", "").split(",") if x.strip().isdigit()}
if not ADMIN_IDS:
    raise RuntimeError("ADMIN_IDS is required, e.g. '111,222'")

SHEET_URL = os.getenv("GOOGLE_SHEETS_URL")
if not SHEET_URL:
    raise RuntimeError("GOOGLE_SHEETS_URL is required")

SHEET_NAME = os.getenv("GOOGLE_SHEETS_SHEET", "Sheet1")

SERVICE_ACCOUNT_PATH = os.getenv("GSPREAD_SERVICE_ACCOUNT_JSON")
SERVICE_ACCOUNT_JSON = os.getenv("GOOGLE_SERVICE_ACCOUNT_JSON")

SCOPES = [
    "https://www.googleapis.com/auth/spreadsheets",
    "https://www.googleapis.com/auth/drive.readonly",
]

# ------------------------ Google Sheets Helper ------------------------------
class SheetClient:
    def __init__(self, sheet_url: str, sheet_name: str):
        self.sheet_url = sheet_url
        self.sheet_name = sheet_name
        self.client = self._auth_client()
        self.sheet = self.client.open_by_url(sheet_url).worksheet(sheet_name)

    def _auth_client(self):
        if SERVICE_ACCOUNT_PATH and os.path.exists(SERVICE_ACCOUNT_PATH):
            creds = Credentials.from_service_account_file(SERVICE_ACCOUNT_PATH, scopes=SCOPES)
        elif SERVICE_ACCOUNT_JSON:
            import json, tempfile
            data = json.loads(SERVICE_ACCOUNT_JSON)
            # create a temp file for gspread convenience
            tmp = tempfile.NamedTemporaryFile("w+", delete=False, suffix=".json")
            tmp.write(json.dumps(data))
            tmp.flush()
            creds = Credentials.from_service_account_file(tmp.name, scopes=SCOPES)
        else:
            raise RuntimeError("Service account JSON is required. Provide GSPREAD_SERVICE_ACCOUNT_JSON path "
                               "or GOOGLE_SERVICE_ACCOUNT_JSON content.")
        return gspread.authorize(creds)

    # Returns mapping user_id -> (row_index, username, birthday)
    def read_registry(self) -> Dict[int, Tuple[int, Optional[str], Optional[str]]]:
        values = self.sheet.get_all_values()  # 2D list
        registry = {}
        for idx, row in enumerate(values, start=1):
            if idx == 1 and self._looks_like_header(row):
                # treat as header; skip
                continue
            user_id = self._safe_int(self._get_cell(row, 1))
            if user_id is None:
                continue
            username = self._norm_username(self._get_cell(row, 2))
            birthday = self._norm_date(self._get_cell(row, 3))
            registry[user_id] = (idx, username, birthday)
        return registry

    def ensure_header(self):
        # If first row is empty, set a header
        values = self.sheet.get_all_values()
        if not values or not any(values[0]):
            self.sheet.update("A1:C1", [["user_id", "username", "birthday"]])

    def upsert_user(self, user_id: int, username: Optional[str] = None, birthday: Optional[str] = None):
        self.ensure_header()
        registry = self.read_registry()
        if user_id in registry:
            row, cur_username, cur_bday = registry[user_id]
            write_username = username if username is not None else cur_username
            write_bday = birthday if birthday is not None else cur_bday
            self.sheet.update(f"A{row}:C{row}", [[user_id, write_username or "", write_bday or ""]])
            return row
        else:
            # append new row
            self.sheet.append_row([user_id, username or "", birthday or ""], value_input_option="USER_ENTERED")
            # get last row index
            last_row = len(self.sheet.get_all_values())
            return last_row

    def remove_user(self, user_id: int) -> bool:
        registry = self.read_registry()
        if user_id in registry:
            row = registry[user_id][0]
            self.sheet.delete_rows(row)
            return True
        return False

    def list_rows(self) -> List[List[str]]:
        return self.sheet.get_all_values()

    @staticmethod
    def _get_cell(row: List[str], idx: int) -> Optional[str]:
        return row[idx - 1].strip() if len(row) >= idx and row[idx - 1] is not None else None

    @staticmethod
    def _safe_int(s: Optional[str]) -> Optional[int]:
        if s is None:
            return None
        s = s.strip()
        return int(s) if re.fullmatch(r"-?\d+", s) else None

    @staticmethod
    def _norm_username(u: Optional[str]) -> Optional[str]:
        if not u:
            return None
        u = u.strip()
        if u.startswith("@"):
            u = u[1:]
        return u or None

    @staticmethod
    def _norm_date(d: Optional[str]) -> Optional[str]:
        if not d:
            return None
        d = d.strip()
        # Accept YYYY-MM-DD or DD.MM.YYYY, normalize to YYYY-MM-DD
        for fmt in ("%Y-%m-%d", "%d.%m.%Y"):
            try:
                return datetime.strptime(d, fmt).strftime("%Y-%m-%d")
            except ValueError:
                continue
        return None

# Instantiate sheet client (global, reused)
SHEET = SheetClient(SHEET_URL, SHEET_NAME)

# -------------------------- Helpers -----------------------------------------
def is_admin(user_id: int) -> bool:
    return user_id in ADMIN_IDS

def allowed_user_ids() -> Dict[int, Tuple[int, Optional[str], Optional[str]]]:
    return SHEET.read_registry()

def user_is_allowed(user_id: int) -> bool:
    return user_id in allowed_user_ids()

def format_table_preview(rows: List[List[str]], max_rows: int = 15) -> str:
    if not rows:
        return "_Пустая таблица_"
    # build a code block preview
    head = rows[0] if any(rows[0]) else ["user_id", "username", "birthday"]
    body = rows[1:] if any(rows[0]) else rows
    out = ["`" + " | ".join(head) + "`"]
    for r in body[:max_rows]:
        out.append("`" + " | ".join((r + ["", "", ""])[:3]) + "`")
    if len(body) > max_rows:
        out.append(f"_... ещё {len(body) - max_rows} строк_")
    return "\n".join(out)

# -------------------------- Handlers ----------------------------------------
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user = update.effective_user
    user_id = user.id
    username = user.username or ""

    # Only allowed if user_id is in column A
    if not user_is_allowed(user_id):
        await update.message.reply_text(
            "Привет! 👋 Доступ ограничен. Попросите администратора добавить ваш ID в Google-таблицу (Sheet1, столбец A)."
        )
        return

    # Update username in column B for this user
    SHEET.upsert_user(user_id=user_id, username=username)

    await update.message.reply_text(
        "Готово! Вы в списке получателей. "
        "Можете указать дату рождения командой: /birthday YYYY-MM-DD (или DD.MM.YYYY)."
    )

async def help_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    text = (
        "Доступные команды:\n"
        "/start — регистрация (обновляет логин в таблице, если ваш ID есть в столбце A)\n"
        "/birthday <YYYY-MM-DD> — записать/обновить дату рождения (в столбце C)\n\n"
        "Команды админа:\n"
        "/list — показать превью таблицы\n"
        "/broadcast <текст> — разослать всем ID из столбца A\n"
        "/add <user_id> — добавить пустую строку с этим ID (столбец A)\n"
        "/remove <user_id> — удалить ID из таблицы\n"
    )
    await update.message.reply_text(text)

async def birthday_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user = update.effective_user
    user_id = user.id
    if not user_is_allowed(user_id):
        await update.message.reply_text("Сначала попросите админа добавить ваш ID в таблицу (столбец A).")
        return
    if not context.args:
        await update.message.reply_text("Формат: /birthday YYYY-MM-DD (или DD.MM.YYYY)")
        return
    date_str = " ".join(context.args).strip()
    norm = SheetClient._norm_date(date_str)
    if not norm:
        await update.message.reply_text("Некорректная дата. Используйте YYYY-MM-DD или DD.MM.YYYY")
        return
    SHEET.upsert_user(user_id=user_id, birthday=norm)
    await update.message.reply_text(f"Дата рождения обновлена: {norm}")

async def ensure_admin(update: Update) -> bool:
    user = update.effective_user
    if not is_admin(user.id):
        await update.message.reply_text("Команда только для администраторов.")
        return False
    return True

async def list_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await ensure_admin(update):
        return
    rows = SHEET.list_rows()
    await update.message.reply_text(format_table_preview(rows), parse_mode=ParseMode.MARKDOWN)

async def add_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await ensure_admin(update):
        return
    if not context.args:
        await update.message.reply_text("Использование: /add <user_id>")
        return
    try:
        uid = int(context.args[0])
    except ValueError:
        await update.message.reply_text("user_id должен быть числом")
        return
    SHEET.upsert_user(uid)
    await update.message.reply_text(f"Добавлено/обновлено: {uid}")

async def remove_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await ensure_admin(update):
        return
    if not context.args:
        await update.message.reply_text("Использование: /remove <user_id>")
        return
    try:
        uid = int(context.args[0])
    except ValueError:
        await update.message.reply_text("user_id должен быть числом")
        return
    ok = SHEET.remove_user(uid)
    await update.message.reply_text("Удалено" if ok else "Такого ID нет в таблице")

async def broadcast_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await ensure_admin(update):
        return
    text = " ".join(context.args).strip() if context.args else None
    if not text:
        await update.message.reply_text("Использование: /broadcast <текст>")
        return

    # Send ONLY to IDs listed in column A (and who have interacted with the bot)
    registry = allowed_user_ids()  # dict user_id -> (row, username, birthday)
    sent, failed = 0, 0
    for uid in registry.keys():
        try:
            await context.bot.send_message(chat_id=uid, text=text)
            sent += 1
        except Exception as e:
            logger.warning(f"Failed to send to {uid}: {e}")
            failed += 1
    await update.message.reply_text(f"Готово. Отправлено: {sent}. Ошибок: {failed}.")

async def fallback_text(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text("Неизвестная команда. Напишите /help.")

# -------------------------- Application -------------------------------------
def build_app() -> Application:
    return (
        ApplicationBuilder()
        .token(TOKEN)
        .build()
    )

async def main():
    app = build_app()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_cmd))
    app.add_handler(CommandHandler("birthday", birthday_cmd))

    app.add_handler(CommandHandler("list", list_cmd))
    app.add_handler(CommandHandler("broadcast", broadcast_cmd))
    app.add_handler(CommandHandler("add", add_cmd))
    app.add_handler(CommandHandler("remove", remove_cmd))

    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, fallback_text))

    # Run until interrupted
    logger.info("Pozdravlyzer started")
    await app.initialize()
    await app.start()
    await app.updater.start_polling()
    try:
        await asyncio.Event().wait()
    finally:
        await app.updater.stop()
        await app.stop()
        await app.shutdown()
        logger.info("Pozdravlyzer stopped")

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("Stopped by KeyboardInterrupt")
