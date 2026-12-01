# Persistent user settings stored as JSON on the Pico's flash.

import json

FILE = "settings.json"


class Settings:
    def __init__(self, defaults):
        self.data = dict(defaults)
        try:
            with open(FILE) as f:
                saved = json.load(f)
            for k in self.data:
                if k in saved:
                    self.data[k] = saved[k]
        except (OSError, ValueError):
            pass

    def get(self, key):
        return self.data[key]

    def set(self, key, value):
        self.data[key] = value

    def save(self):
        try:
            with open(FILE, "w") as f:
                json.dump(self.data, f)
        except OSError:
            pass
