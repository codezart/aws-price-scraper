"""
ExcelWriter — writes pandas DataFrames to a local .xlsx file,
one worksheet per AWS service.

Each sheet gets a frozen header row and auto-sized columns.
"""

import logging
from pathlib import Path

import pandas as pd
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter

logger = logging.getLogger(__name__)

_HEADER_FILL = PatternFill(start_color="1F4E79", end_color="1F4E79", fill_type="solid")
_HEADER_FONT = Font(color="FFFFFF", bold=True)


class ExcelWriter:
    def __init__(self, output_path: str | Path = "aws_pricing.xlsx"):
        self.output_path = Path(output_path)
        self._sheets: dict[str, pd.DataFrame] = {}

    def write_service(self, sheet_name: str, df: pd.DataFrame) -> None:
        """Queues a DataFrame for writing under the given sheet name."""
        if df.empty:
            logger.warning(f"No data for '{sheet_name}', skipping sheet")
            return
        self._sheets[sheet_name[:31]] = df  # Excel tab name limit is 31 chars
        logger.info(f"Queued sheet '{sheet_name}': {len(df)} rows")

    def save(self) -> Path:
        """Writes all queued sheets to the Excel file and returns the path."""
        if not self._sheets:
            logger.warning("No sheets to write")
            return self.output_path

        with pd.ExcelWriter(self.output_path, engine="openpyxl") as writer:
            for sheet_name, df in self._sheets.items():
                df.to_excel(writer, sheet_name=sheet_name, index=False)
                _format_sheet(writer.sheets[sheet_name], df)

        size_kb = self.output_path.stat().st_size / 1024
        logger.info(
            f"Saved {len(self._sheets)} sheets to {self.output_path} ({size_kb:.0f} KB)"
        )
        return self.output_path


def _format_sheet(ws, df: pd.DataFrame) -> None:
    """Applies header styling and auto-column widths to an openpyxl worksheet."""
    # Style header row
    for cell in ws[1]:
        cell.font = _HEADER_FONT
        cell.fill = _HEADER_FILL
        cell.alignment = Alignment(horizontal="center")

    # Freeze header row
    ws.freeze_panes = "A2"

    # Auto-size columns (capped at 60 chars wide)
    for col_idx, col_name in enumerate(df.columns, start=1):
        col_letter = get_column_letter(col_idx)
        max_len = max(
            len(str(col_name)),
            df[col_name].dropna().astype(str).str.len().max() if not df.empty else 0,
        )
        ws.column_dimensions[col_letter].width = min(max_len + 2, 60)
