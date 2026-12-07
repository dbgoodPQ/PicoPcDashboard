"""Timers: Pomodoro, Timer and Stopwatch keep running in the background.

main.build puts the three timer apps in ctx.timers. Every loop the main
loop calls each one's tick() (a timer that reaches zero brings its screen
to the front). Each one's status_line() is (text, colour) while it runs
or is paused, else None; status_line(ctx) shows them on the menus and the
clock, each in turn.

Also here: Countdown (the clock behind Pomodoro's sessions and the Timer),
the time formats, the progress ring and the pause options picker the timer
screens share.
"""

import time

from core import ui

STATUS_CYCLE_MS = 2000     # several timers running: each shows this long

IDLE, RUNNING, PAUSED, DONE = range(4)

RING_R, RING_W = 118, 10


def status_line(ctx):
    """(text, colour) of a timer running in the background, or None; with
    several, each in turn."""
    lines = []
    for timer_app in ctx.timers:
        line = timer_app.status_line()
        if line:
            lines.append(line)
    if not lines:
        return None
    return lines[(time.ticks_ms() // STATUS_CYCLE_MS) % len(lines)]


def format_duration(secs):
    """Short time for the status line: 05:00, or 1h05 from an hour on."""
    if secs >= 3600:
        return "%dh%02d" % (secs // 3600, secs // 60 % 60)
    return format_minutes(secs)


def format_minutes(secs):
    """Minutes and seconds: 05:00 (90 minutes is 90:00)."""
    return "%02d:%02d" % (secs // 60, secs % 60)


def seconds_left(ms):
    """Whole seconds to show for `ms` left (rounded up: 0 only at zero)."""
    return (ms + 999) // 1000


def draw_progress_ring(fb, fraction, color, paused=False):
    """The dark track around the edge, then `fraction` of it (from the top,
    clockwise) in `color` (grey while paused)."""
    ui.arc(fb, ui.CX, ui.CY, RING_R, RING_W, 0, 360, ui.DARK, 6)
    if fraction > 0:
        ui.arc(fb, ui.CX, ui.CY, RING_R, RING_W, -90, -90 + 360 * fraction,
               ui.GREY if paused else color)


class PauseMenu:
    """The options of a paused timer: turn to choose, click does
    chosen()."""

    def __init__(self, options):
        self.options = options
        self.index = 0

    def turn(self, val):
        self.index = (self.index + val) % len(self.options)

    def chosen(self):
        return self.options[self.index]

    def reset(self):
        self.index = 0


class Countdown:
    """Counts a length of time down to zero, on the Pico's ms clock, so it
    keeps going while its screen is closed. Subclasses give total_ms()."""

    def __init__(self):
        self.state = IDLE
        self._end = 0
        self._remaining = 0

    def total_ms(self):
        """The full length, ms."""
        return 0

    def remaining_ms(self):
        """Time left, ms."""
        if self.state == RUNNING:
            return max(0, time.ticks_diff(self._end, time.ticks_ms()))
        if self.state == PAUSED:
            return self._remaining
        if self.state == DONE:
            return 0
        return self.total_ms()

    def active(self):
        """Running or paused."""
        return self.state == RUNNING or self.state == PAUSED

    def running(self):
        return self.state == RUNNING

    def start(self):
        """Start from the full length, or resume when paused."""
        if self.state == PAUSED:
            duration_ms = self._remaining
        else:
            duration_ms = self.total_ms()
            if duration_ms <= 0:
                return
        self._end = time.ticks_add(time.ticks_ms(), duration_ms)
        self.state = RUNNING

    def pause(self):
        self._remaining = self.remaining_ms()
        self.state = PAUSED

    def reset(self):
        self.state = IDLE

    def tick(self):
        """Call every loop. Returns True when it has just reached zero (it
        is then DONE)."""
        if (self.state == RUNNING and
                time.ticks_diff(self._end, time.ticks_ms()) <= 0):
            self.state = DONE
            return True
        return False
