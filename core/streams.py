import csv
from pathlib import Path
from core.constants import DEFAULT_META_DEBOUNCE_SEC
from core.paths import resource_path

class StreamRepository:
    def __init__(self, csv_file):
        self.streams = self._load(csv_file)

    def _load(self, filename):
        streams = []
        with Path(resource_path(filename)).open(encoding="utf-8") as f:
            for row in csv.DictReader(f):
                if not row.get("url"):
                    continue
                streams.append({
                    "name": row.get("name", row["url"]),
                    "url": row["url"],
                    "debounce": float(row.get("debounce", DEFAULT_META_DEBOUNCE_SEC)),
                })
        return streams
