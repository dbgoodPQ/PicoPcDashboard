"""Persistent user settings stored as JSON on the Pico's flash."""

import json

FILE = "settings.json"


class Settings:
    """User settings: defaults, overridden by the values saved on flash."""

    def __init__(self, defaults):
        self.data = dict(defaults)
        try:
            with open(FILE) as f:
                saved = json.load(f)
            for key in self.data:
                if key in saved:
                    self.data[key] = saved[key]
        except (OSError, ValueError):
            pass

    def get(self, key):
        """The value of setting `key`."""
        return self.data[key]

    def set(self, key, value):
        """Change setting `key` (in RAM; save() writes it to flash)."""
        self.data[key] = value

    def save(self):
        """Write all settings to flash (errors are ignored)."""
        try:
            with open(FILE, "w") as f:
                json.dump(self.data, f)
        except OSError:
            pass
