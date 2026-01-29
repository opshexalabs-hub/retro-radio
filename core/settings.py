import json
from pathlib import Path
from .constants import SETTINGS_FILE

class Settings:
    def __init__(self):
        self.data = self._load()

    def _load(self):
        try:
            return json.loads(Path(SETTINGS_FILE).read_text())
        except Exception:
            return {}

    def save(self, last_url, volume):
        Path(SETTINGS_FILE).write_text(json.dumps({
            "last_url": last_url,
            "volume": volume,
        }, indent=2))
