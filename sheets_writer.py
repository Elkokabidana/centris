from __future__ import annotations

import csv
import logging
from pathlib import Path

logger = logging.getLogger(__name__)

SHEET_HEADERS = [
    "mls_id",
    "property_type",
    "address",
    "price",
    "bedrooms",
    "bathrooms",
    "living_area",
    "detail_url",
    "assessment_lot",
    "assessment_building",
    "assessment_total",
    "tax_municipal_yearly",
    "tax_school_yearly",
    "tax_total_yearly",
    "broker_name",
    "broker_title",
    "broker_office",
    "broker_slug_id",
    "broker_centris_id",
    "broker_profile_id",
    "broker_profile_url",
    "scraped_at",
]


def normalize_row(raw: dict) -> dict[str, str]:
    row = {h: "" for h in SHEET_HEADERS}
    for key, value in raw.items():
        if key in row and value is not None:
            row[key] = str(value)
    return row


class SheetSink:
    """نوشتن ردیف‌ها در Google Sheet یا فایل CSV."""

    def __init__(
        self,
        *,
        spreadsheet_id: str | None = None,
        worksheet_name: str = "Listings",
        credentials_path: str | None = None,
        csv_fallback: str = "centris_export.csv",
    ) -> None:
        self.spreadsheet_id = spreadsheet_id
        self.worksheet_name = worksheet_name
        self.credentials_path = credentials_path
        self.csv_fallback = Path(csv_fallback)
        self._worksheet = None
        self._existing_mls: set[str] = set()
        self._use_csv = not (spreadsheet_id and credentials_path)

    def connect(self) -> None:
        if self._use_csv:
            self._init_csv()
            return

        try:
            import gspread
            from google.oauth2.service_account import Credentials
        except ImportError as exc:
            raise RuntimeError(
                "برای Google Sheet پکیج gspread و google-auth را نصب کنید: "
                "pip install gspread google-auth"
            ) from exc

        scopes = [
            "https://www.googleapis.com/auth/spreadsheets",
            "https://www.googleapis.com/auth/drive",
        ]
        creds = Credentials.from_service_account_file(self.credentials_path, scopes=scopes)
        client = gspread.authorize(creds)
        spreadsheet = client.open_by_key(self.spreadsheet_id)
        try:
            self._worksheet = spreadsheet.worksheet(self.worksheet_name)
        except Exception:
            self._worksheet = spreadsheet.add_worksheet(
                title=self.worksheet_name, rows=1000, cols=len(SHEET_HEADERS)
            )

        first_row = self._worksheet.row_values(1)
        if not first_row:
            self._worksheet.append_row(SHEET_HEADERS, value_input_option="USER_ENTERED")
        elif first_row != SHEET_HEADERS:
            logger.warning("سطر اول شیت با header پیش‌فرض یکی نیست؛ همان سطر استفاده می‌شود.")

        mls_col = self._column_index("mls_id")
        if mls_col:
            values = self._worksheet.col_values(mls_col)
            self._existing_mls = {v.strip() for v in values[1:] if v.strip()}

    def _column_index(self, header: str) -> int | None:
        if not self._worksheet:
            return None
        headers = self._worksheet.row_values(1)
        try:
            return headers.index(header) + 1
        except ValueError:
            return None

    def _init_csv(self) -> None:
        if not self.csv_fallback.exists():
            with self.csv_fallback.open("w", newline="", encoding="utf-8-sig") as f:
                csv.DictWriter(f, fieldnames=SHEET_HEADERS).writeheader()
            return
        with self.csv_fallback.open("r", newline="", encoding="utf-8-sig") as f:
            reader = csv.DictReader(f)
            for row in reader:
                mls = (row.get("mls_id") or "").strip()
                if mls:
                    self._existing_mls.add(mls)

    def append_row(self, raw: dict) -> bool:
        row = normalize_row(raw)
        mls = row.get("mls_id", "").strip()
        if mls and mls in self._existing_mls:
            logger.info("ردیف MLS %s قبلاً ذخیره شده؛ رد شد.", mls)
            return False

        if self._use_csv:
            with self.csv_fallback.open("a", newline="", encoding="utf-8-sig") as f:
                csv.DictWriter(f, fieldnames=SHEET_HEADERS).writerow(row)
        else:
            self._worksheet.append_row(
                [row[h] for h in SHEET_HEADERS],
                value_input_option="USER_ENTERED",
            )

        if mls:
            self._existing_mls.add(mls)
        return True
