# 0002. Load games and tools only when opened, unload them afterwards

Status: accepted (phase 9b)

## Context

Even frozen, each app instance holds state on the heap (game objects,
tracks, caches), and a module's globals live on the heap. With seven games
and several tools, keeping everything created at boot wastes RAM that only
one app at a time can use.

## Decision

Menus hold `LazyApp` placeholders (`core/lazy.py`) built from a catalogue
entry (`Entry` in `apps/catalogue.py`): module, class name, name, colour
and icon. The menu
draws them like apps. On click, `LazyApp.load()` runs
`__import__(module)` and creates the app.

When the clock or the root menu is entered again, `unload_all()` walks the
menu tree and calls `unload()` on each loaded `LazyApp`. That drops the app
and removes its module (or its whole package, for `apps.offroad.*`) from
`sys.modules` and from the parent package's attributes, then
`gc.collect()` frees the memory.

The catalogue is the single source of each entry's name, colour and icon,
so the menu (before loading) and the app (after loading) never disagree.

## Alternatives considered

_Draft, taken from the context above: to be confirmed._

- **Create every app at boot** (frozen code only): simplest, but every
  app's state and module globals stay on the heap while only one is used.

## Consequences

- Games and tools cost no RAM until they are opened.
- A paused game resumes only while you stay inside its sub menu; going back
  to the main menu or the clock frees it, and its state is lost (records
  are saved in the settings).
- Opening an app costs an import (fast from frozen flash).
- Apps that must run in the background cannot be lazy (see
  [0007](0007-timers-always-loaded.md)).
