"""
GoogleSheetsWriter — writes pandas DataFrames to a Google Spreadsheet,
one worksheet per AWS service.

Rate limiting:
  - Proactive: tracks requests per 60s window, sleeps before hitting the
    60 req/min user quota (threshold: 55 req/min).
  - Reactive: @retry_on_429 decorator with exponential back-off on HTTP 429.

Auth: gspread service account. The service account email (found inside the
JSON credentials file) must have at least Editor access on the spreadsheet.
"""

import functools
import logging
import time

import gspread
import pandas as pd

logger = logging.getLogger(__name__)

_RATE_LIMIT_PER_MIN = 55  # stay safely under the 60 req/min user quota


def retry_on_429(func):
    """Exponential back-off decorator for Google Sheets API rate limit errors."""
    @functools.wraps(func)
    def wrapper(*args, **kwargs):
        for attempt in range(6):
            try:
                return func(*args, **kwargs)
            except gspread.exceptions.APIError as exc:
                status = getattr(exc.response, "status_code", None)
                if status == 429:
                    wait = 10 * (2 ** attempt)  # 10, 20, 40, 80, 160, 320s
                    logger.warning(
                        f"Rate limited (429), waiting {wait}s (attempt {attempt + 1}/6)"
                    )
                    time.sleep(wait)
                else:
                    raise
        raise RuntimeError("Max retries exceeded on Google Sheets rate limit (429)")
    return wrapper


class GoogleSheetsWriter:
    def __init__(self, credentials_path: str, spreadsheet_id: str):
        self._client = gspread.service_account(filename=credentials_path)
        self._spreadsheet = self._client.open_by_key(spreadsheet_id)
        self._req_count = 0
        self._window_start = time.time()
        logger.info(f"Opened spreadsheet: '{self._spreadsheet.title}'")

    def _tick(self) -> None:
        """Count a request and sleep if we are approaching the rate limit."""
        self._req_count += 1
        elapsed = time.time() - self._window_start

        if elapsed >= 60:
            # Window expired — reset counter
            self._req_count = 1
            self._window_start = time.time()
        elif self._req_count >= _RATE_LIMIT_PER_MIN:
            sleep_for = 61 - elapsed
            logger.debug(f"Rate limit: sleeping {sleep_for:.1f}s")
            time.sleep(sleep_for)
            self._req_count = 0
            self._window_start = time.time()

    @retry_on_429
    def _get_or_create_worksheet(self, title: str) -> gspread.Worksheet:
        try:
            ws = self._spreadsheet.worksheet(title)
            self._tick()
            return ws
        except gspread.exceptions.WorksheetNotFound:
            ws = self._spreadsheet.add_worksheet(title=title, rows=1, cols=1)
            self._tick()
            return ws

    @retry_on_429
    def _write_rows(self, ws: gspread.Worksheet, rows: list[list]) -> None:
        # Single update call — avoids the clear() + update() 409 race condition
        ws.resize(rows=len(rows), cols=len(rows[0]) if rows else 1)
        self._tick()
        ws.update(rows, value_input_option="RAW")
        self._tick()

    @retry_on_429
    def _freeze_header(self, ws: gspread.Worksheet) -> None:
        ws.freeze(rows=1)
        self._tick()

    def write_service(self, sheet_name: str, df: pd.DataFrame) -> None:
        """
        Writes df to a worksheet named sheet_name.
        Creates the worksheet if it doesn't exist; overwrites if it does.
        Skips writing if df is empty.
        """
        if df.empty:
            logger.warning(f"No data for '{sheet_name}', skipping sheet write")
            return

        ws = self._get_or_create_worksheet(sheet_name[:100])  # tab name limit

        headers = df.columns.tolist()
        # Convert to strings; replace NaN (missing region prices) with ""
        data_rows = df.fillna("").astype(str).values.tolist()
        rows = [headers] + data_rows

        logger.info(
            f"Writing '{sheet_name}': {len(data_rows)} rows × {len(headers)} cols"
        )
        self._write_rows(ws, rows)
        self._freeze_header(ws)
        logger.info(f"Sheet '{sheet_name}' updated successfully")
