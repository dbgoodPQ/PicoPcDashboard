"""Score book: every game's best score or best time, kept in the settings.

Games call submit() when a game ends and best() to show the record; the
Settings "Scores" row shows summary() and resets with reset_all(). The
settings keys and their saved shapes are the ones settings.json already
holds, so old saves keep loading.

Orbit OffRoad keeps its own records (unlocks, best places and times in
the "offroad" setting); reset_all() clears only its places and times, so
the planets stay unlocked.
"""

# game: (settings key, label, lower is better). A game with levels keeps
# a dict {level name: record} under its key.
GAMES = {
    "snake": ("snake_best", "Snake", False),
    "defender": ("defender_best", "Defender", False),
    "asteroids": ("asteroid_best", "Asteroids", False),
    "skyshield": ("skyshield_best", "Sky Shield", False),
    "mines": ("mines_best", "Mines", True),
}
ORDER = ("snake", "defender", "asteroids", "skyshield", "mines")
LEVELS = {"mines": ("EASY", "NORMAL", "HARD")}    # summary order
OFFROAD_KEY = "offroad"


def format_time(ms):
    """A best time as text: 1:05."""
    secs = ms // 1000
    return "%d:%02d" % (secs // 60, secs % 60)


def best(settings, game, level=None):
    """The record for `game` (at `level`, for games with levels); 0 before
    the first one."""
    saved = settings.get(GAMES[game][0])
    if level is not None:
        saved = (saved or {}).get(level, 0)
    return saved or 0


def submit(settings, game, value, level=None):
    """A game ended with `value` (score, or time in ms): store and save it
    when it beats the record. Returns True for a new record."""
    key, _, lower_is_better = GAMES[game]
    old = best(settings, game, level)
    if lower_is_better:
        is_new = not old or value < old
    else:
        is_new = value > old
    if not is_new:
        return False
    if level is None:
        settings.set(key, value)
    else:
        records = dict(settings.get(key) or {})
        records[level] = value
        settings.set(key, records)
    settings.save()
    return True


def reset_all(settings):
    """Forget every record (OffRoad: places and times, not the unlocks)."""
    for game in ORDER:
        key = GAMES[game][0]
        settings.set(key, {} if isinstance(settings.get(key), dict) else 0)
    offroad = settings.get(OFFROAD_KEY)
    if offroad and "races" in offroad:
        offroad = dict(offroad)
        del offroad["races"]
        settings.set(OFFROAD_KEY, offroad)
    settings.save()


def summary(settings):
    """One short line per record held, e.g. "Snake 42", "Mines EASY 1:05",
    "OffRoad wins 3"; empty when there are none."""
    lines = []
    for game in ORDER:
        key, label, _ = GAMES[game]
        saved = settings.get(key)
        if isinstance(saved, dict):
            for level in LEVELS.get(game, ()):
                value = saved.get(level)
                if value:
                    lines.append("%s %s %s" % (label, level,
                                               format_time(value)))
        elif saved:
            lines.append("%s %d" % (label, saved))
    races = (settings.get(OFFROAD_KEY) or {}).get("races", {})
    if races:
        wins = sum(1 for place, _ in races.values() if place == 1)
        lines.append("OffRoad wins %d" % wins)
    return lines
