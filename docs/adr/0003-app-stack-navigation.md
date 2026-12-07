# 0003. Navigate with a stack of apps

Status: accepted (phase 0)

## Context

The only input is one knob: rotate, click and long press. Users go deeper
(clock, main menu, sub menu, app, its settings) and need one consistent way
back. Some screens can appear from anywhere (a timer alert).

## Decision

`AppManager` (`core/app.py`) keeps a list of `App`s. Only the top app gets
events, `update()` and `render()`. `push`, `pop`, `replace` and
`bring_to_front` call `exit()` on the app being covered and `enter()` on the
app becoming visible (`bring_to_front` on the app already on top only
counts the alert). A long press means "back" (`App.on_event` default:
`pop()`). The last app (the clock) is never popped.

The root menu opens apps with `replace()` so that back from them returns to
the clock, not to the menu. Sub menus use `push()`, so back returns to the
sub menu.

## Consequences

- Every app has the same lifecycle (`enter`, `exit`, `on_event`, `update`,
  `draw`/`render`) and knows nothing about who opened it.
- `enter()` is the hook for "shown again": games pause there, the clock and
  root menu free lazy apps there.
- Apps under the top are frozen: anything that must run in the background
  has to be ticked from outside the stack (see
  [0007](0007-timers-always-loaded.md)).
- `bring_to_front` moves an app already on the stack to the top, so the
  stack never holds the same app twice.
