
import os
import gspread
from google.oauth2.service_account import Credentials
from typing import List, Optional, Tuple

# Ожидаем переменные окружения:
# GSPREAD_SERVICE_ACCOUNT_JSON — путь к JSON ключу сервисного аккаунта
# GOOGLE_SHEETS_URL — полная ссылка на таблицу (включая ID)
# GOOGLE_SHEETS_SHEET — имя листа (по умолчанию "Sheet1")

SCOPE = [
    "https://www.googleapis.com/auth/spreadsheets",
    "https://www.googleapis.com/auth/drive",
]

def _open_sheet():
    json_path = os.environ.get("GSPREAD_SERVICE_ACCOUNT_JSON")
    spreadsheet_url = os.environ.get("GOOGLE_SHEETS_URL")
    sheet_name = os.environ.get("GOOGLE_SHEETS_SHEET", "Sheet1")
    if not json_path or not spreadsheet_url:
        raise RuntimeError("Missing GSPREAD_SERVICE_ACCOUNT_JSON or GOOGLE_SHEETS_URL env vars")
    creds = Credentials.from_service_account_file(json_path, scopes=SCOPE)
    gc = gspread.authorize(creds)
    sh = gc.open_by_url(spreadsheet_url)
    ws = sh.worksheet(sheet_name)
    return ws

def get_all_users() -> List[Tuple[str, str, str]]:
    """
    Возвращает строки (user_id, username, birthday) из листа.
    Пропускает пустые строки. Не пытается валидировать заголовки.
    """
    ws = _open_sheet()
    values = ws.get_all_values()
    rows: List[Tuple[str, str, str]] = []
    for row in values:
        if not row:
            continue
        a = (row[0] or "").strip() if len(row) >= 1 else ""
        b = (row[1] or "").strip() if len(row) >= 2 else ""
        c = (row[2] or "").strip() if len(row) >= 3 else ""
        if a and a.isdigit():
            rows.append((a, b, c))
    return rows

def get_allowed_user_ids() -> List[int]:
    return [int(uid) for uid, _, _ in get_all_users()]

def find_row_index_by_user_id(user_id: int) -> Optional[int]:
    """
    Ищет индекс строки (1-based), где в колонке A указан user_id.
    Возвращает None, если не найдено.
    """
    ws = _open_sheet()
    try:
        cell = ws.find(str(user_id), in_column=1)
        return cell.row if cell else None
    except gspread.exceptions.CellNotFound:
        return None

def upsert_user(user_id: int, username: Optional[str]) -> int:
    """
    Обновляет или добавляет пользователя: A = user_id, B = username.
    Возвращает индекс строки.
    """
    ws = _open_sheet()
    row_idx = find_row_index_by_user_id(user_id)
    uname = (username or "").lstrip("@")
    if row_idx:
        ws.update_cell(row_idx, 2, uname)
        return row_idx
    # добавить в конец
    values = [str(user_id), uname, ""]
    ws.append_row(values, value_input_option="USER_ENTERED")
    # повторно найдём индекс
    return find_row_index_by_user_id(user_id) or 0

def set_birthday(user_id: int, birthday_str: str) -> None:
    """
    Устанавливает дату рождения (любой строкой, лучше YYYY-MM-DD) в колонку C.
    """
    ws = _open_sheet()
    row_idx = find_row_index_by_user_id(user_id)
    if not row_idx:
        # если строки нет - создадим
        upsert_user(user_id, None)
        row_idx = find_row_index_by_user_id(user_id)
    ws.update_cell(row_idx, 3, birthday_str)

def remove_user(user_id: int) -> bool:
    """
    Удаляет строку пользователя. Возвращает True если удалил.
    """
    ws = _open_sheet()
    row_idx = find_row_index_by_user_id(user_id)
    if not row_idx:
        return False
    ws.delete_rows(row_idx)
    return True
