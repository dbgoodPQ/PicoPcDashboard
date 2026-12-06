# Glossary

Domain terms used in the firmware code, commits and design discussions.

**Score book**: the one module (`core/scores.py`) that owns every game's
record: the best score (higher is better: Snake, Defender, Asteroids, Sky
Shield) or the best time per level (lower is better: Mines). Games call
`submit()` when a game ends and `best()` to show the record. Orbit OffRoad
keeps its own records (unlocks, best places and times); the score book only
clears its places and times on "reset all". _Avoid_: high score table, best
keys.

**Record**: a game's best score or best time, as kept by the score book.
