# 0007. Timer apps always loaded and ticked by the main loop

Status: accepted (phases 3 and 5)

## Context

Pomodoro, Timer (countdown) and Stopwatch must keep running when their
screen is closed, show a status line on the clock and menus, and pop up
when they reach zero, from any screen and even with the screen off. The app
stack only runs the top app ([0003](0003-app-stack-navigation.md)), and
lazy apps are freed when you leave them
([0002](0002-lazy-loading-apps.md)).

## Decision

`main.build()` creates the three timer apps once and keeps them in
`ctx.timers`. They are also the items of the Time sub menu (not
`LazyApp`s). Every frame, before input, `step()` calls each one's `tick()`.
A timer that reaches zero calls `ctx.apps.bring_to_front(self)`.
`core.timers.status_line(ctx)` collects their `status_line()` and shows them
in turn on the menus and the clock.

Timing uses `ticks_ms()` end times (`core.timers.Countdown`), not
accumulated `dt`.

## Consequences

- The timers always cost their RAM (small).
- They keep running while the screen saver has the screen off; an alert
  wakes it (`ScreenSaver` watches `apps.alerts`).
- A game covered by an alert comes back paused (`GameApp.enter()`).
- A new background feature follows the same pattern: create it in
  `build()`, add it to `ctx.timers`, give it `tick()` and `status_line()`.
