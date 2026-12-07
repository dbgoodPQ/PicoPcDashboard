# 0010. Settings as one JSON file merged over defaults

Status: accepted (phase 0)

## Context

User choices (knob direction, screen saver, Pomodoro lengths, last timer
length) and game records must survive a reboot. Flash has limited write
cycles and file writes are slow.

## Decision

`core/settings.py` keeps one dict. At boot it starts from
`config.DEFAULT_SETTINGS` and overrides the keys found in `settings.json`
(unknown keys in the file are ignored; a missing or broken file means
defaults). `set()` changes RAM only; apps call `save()` when a value really
changed, which rewrites the whole file. Game records go through the score
book (`core/scores.py`), which stores them in the same settings.

## Consequences

- Adding a setting only needs a default in `config.py`; old files keep
  loading.
- Writes are rare and explicit.
- Write errors are ignored: a full or failing flash loses the change, not
  the app.
