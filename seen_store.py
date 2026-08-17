from __future__ import annotations

import csv
import json
import logging
from datetime import datetime, timezone
from pathlib import Path

logger = logging.getLogger(__name__)


class SeenStore:
    """MLS IDهایی که قبلاً دیده/نوتیف شده‌اند."""

    def __init__(self, path: str = "seen_mls.json", csv_bootstrap: str | None = "centris_export.csv") -> None:
        self.path = Path(path)
        self.csv_bootstrap = Path(csv_bootstrap) if csv_bootstrap else None
        self._seen: set[str] = set()
        self._seeded_at: str | None = None

    def load(self) -> None:
        if self.path.exists():
            data = json.loads(self.path.read_text(encoding="utf-8"))
            self._seen = set(data.get("mls_ids", []))
            self._seeded_at = data.get("seeded_at")
            logger.info("%s MLS در seen store بارگذاری شد.", len(self._seen))
            return

        if self.csv_bootstrap and self.csv_bootstrap.exists():
            self._bootstrap_from_csv()
            if self._seen:
                self.save()
                logger.info(
                    "%s MLS از %s به seen store منتقل شد (بدون نوتیف).",
                    len(self._seen),
                    self.csv_bootstrap,
                )

    def _bootstrap_from_csv(self) -> None:
        with self.csv_bootstrap.open("r", newline="", encoding="utf-8-sig") as f:
            for row in csv.DictReader(f):
                mls = (row.get("mls_id") or "").strip()
                if mls:
                    self._seen.add(mls)
        self._seeded_at = datetime.now(timezone.utc).isoformat()

    def save(self) -> None:
        payload = {
            "mls_ids": sorted(self._seen),
            "seeded_at": self._seeded_at,
            "updated_at": datetime.now(timezone.utc).isoformat(),
        }
        self.path.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    def contains(self, mls_id: str) -> bool:
        return mls_id in self._seen

    def is_empty(self) -> bool:
        return len(self._seen) == 0

    def add(self, mls_id: str) -> None:
        self._seen.add(mls_id)

    def add_many(self, mls_ids: list[str]) -> None:
        self._seen.update(mls for mls in mls_ids if mls)

    def count(self) -> int:
        return len(self._seen)

    def mark_seeded(self) -> None:
        self._seeded_at = datetime.now(timezone.utc).isoformat()
