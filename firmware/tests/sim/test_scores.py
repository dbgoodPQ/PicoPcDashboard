"""Score book (core.scores): higher-is-better scores, lower-is-better
times per level, an old settings.json still loads, reset clears every
record but keeps the OffRoad unlocks, the Settings Scores row shows each
record in turn.
Run: python firmware/tests/sim/test_scores.py
"""

import json

import _stubs
from _stubs import check

path = _stubs.temp_settings_file()
import config                                # noqa: E402  (after the stubs)
from core.settings import Settings           # noqa: E402
from core import scores                      # noqa: E402

print("an old settings.json loads as it is")
with open(path, "w") as f:
    json.dump({"snake_best": 42, "mines_best": {"EASY": 65000},
               "offroad": {"open": ["DESERT/EASY", "ICE/EASY"],
                           "races": {"DESERT/EASY": [1, 25000],
                                     "ICE/EASY": [3, 41000]}}}, f)
settings = Settings(config.DEFAULT_SETTINGS)
check(scores.best(settings, "snake") == 42, "Snake best read")
check(scores.best(settings, "mines", "EASY") == 65000, "Mines EASY time read")
check(scores.best(settings, "mines", "HARD") == 0, "no HARD time yet: 0")
check(scores.best(settings, "defender") == 0, "no Defender score yet: 0")

print("higher is better")
check(not scores.submit(settings, "snake", 30), "30 does not beat 42")
check(scores.best(settings, "snake") == 42, "the record stays 42")
check(scores.submit(settings, "snake", 50), "50 is a new record")
check(Settings(config.DEFAULT_SETTINGS).get("snake_best") == 50,
      "and it is saved")
check(not scores.submit(settings, "defender", 0),
      "a first game of 0 is no record")

print("lower is better, per level")
check(not scores.submit(settings, "mines", 70000, "EASY"),
      "a slower EASY time is no record")
check(scores.submit(settings, "mines", 60000, "EASY"),
      "a faster EASY time is")
check(scores.submit(settings, "mines", 200000, "HARD"),
      "the first HARD time is a record")
check(settings.get("mines_best") == {"EASY": 60000, "HARD": 200000},
      "both kept in the mines_best dict")

print("summary")
lines = scores.summary(settings)
print("      ", lines)
check(lines == ["Snake 50", "Mines EASY 1:00", "Mines HARD 3:20",
                "OffRoad wins 1"], "one line per record, in menu order")

print("reset all")
scores.reset_all(settings)
saved = Settings(config.DEFAULT_SETTINGS)
check(all(scores.best(saved, game) == 0
          for game in ("snake", "defender", "asteroids", "skyshield")),
      "scores back to 0")
check(saved.get("mines_best") == {}, "Mines times cleared")
check("races" not in saved.get("offroad"),
      "OffRoad places and times cleared")
check(saved.get("offroad")["open"] == ["DESERT/EASY", "ICE/EASY"],
      "OffRoad planets stay unlocked")
check(scores.summary(saved) == [], "no records left")
print("all score book checks passed")
