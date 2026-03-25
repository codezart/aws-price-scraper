"""
CacheManager — stores and retrieves raw AWS Pricing API responses on disk
as gzip-compressed JSON files to avoid repeated API calls.

Cache files are stored in cache/<ServiceCode>.json.gz and are considered
valid for CACHE_MAX_AGE_HOURS hours (default 24). Delete a file manually
to force a refresh for a specific service.
"""

import gzip
import json
import logging
import os
import time
from datetime import datetime, timezone
from pathlib import Path

logger = logging.getLogger(__name__)


class CacheManager:
    def __init__(self, cache_dir: Path | str = "cache", max_age_hours: int | None = None):
        self.cache_dir = Path(cache_dir)
        self.cache_dir.mkdir(exist_ok=True)

        if max_age_hours is None:
            max_age_hours = int(os.getenv("CACHE_MAX_AGE_HOURS", 24))
        self.max_age_hours = max_age_hours

    def _path(self, service_code: str) -> Path:
        return self.cache_dir / f"{service_code}.json.gz"

    def get(self, service_code: str) -> list[str] | None:
        """
        Returns cached raw items for the service, or None if the cache is
        missing, expired, or corrupted.
        """
        path = self._path(service_code)
        if not path.exists():
            return None

        age_hours = (time.time() - path.stat().st_mtime) / 3600
        if age_hours > self.max_age_hours:
            logger.info(
                f"Cache expired for {service_code} "
                f"({age_hours:.1f}h old, max {self.max_age_hours}h)"
            )
            return None

        try:
            with gzip.open(path, "rt", encoding="utf-8") as f:
                data = json.load(f)
            items = data["items"]
            logger.info(
                f"Cache hit for {service_code}: {len(items)} items "
                f"({age_hours:.1f}h old)"
            )
            return items
        except Exception as exc:
            logger.warning(f"Cache read failed for {service_code}: {exc} — will re-fetch")
            return None

    def set(self, service_code: str, items: list[str]) -> None:
        """
        Writes raw items to a gzip-compressed cache file.
        """
        payload = {
            "service_code": service_code,
            "fetched_at": datetime.now(timezone.utc).isoformat(),
            "item_count": len(items),
            "items": items,
        }
        path = self._path(service_code)
        with gzip.open(path, "wt", encoding="utf-8") as f:
            json.dump(payload, f)
        size_kb = path.stat().st_size / 1024
        logger.info(f"Cached {len(items)} items for {service_code} ({size_kb:.1f} KB compressed)")

    def invalidate(self, service_code: str) -> bool:
        """Deletes the cache file for a service. Returns True if a file was deleted."""
        path = self._path(service_code)
        if path.exists():
            path.unlink()
            logger.info(f"Invalidated cache for {service_code}")
            return True
        return False
