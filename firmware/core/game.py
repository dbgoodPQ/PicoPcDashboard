"""Game session: what every game does the same way around its own play.

A game subclasses GameApp, lists its LIVE_STATES (the states that pause)
and handles its own input in on_game_event(). GameApp then:
- pauses when another screen covers the game or the screen wakes
  (enter()), remembering the state to resume;
- on the PAUSED screen: click resumes, long press leaves (a game can
  change that with on_paused_long()), turning the knob does nothing;
- draws the shared screens: the dark band, the PAUSED overlay and the
  GAME OVER band.
Games draw full screens from _needs_full_redraw (set here when needed).
"""

from core.app import App
from core.events import CLICK, LONG
from core import ui

PAUSED = -1            # every game's paused state (its own states are 0..)

BAND_X, BAND_W = 20, 200


def draw_band(fb, height):
    """Clear a band across the middle of the screen for a message."""
    fb.fill_rect(BAND_X, ui.CY - height // 2, BAND_W, height, 0)


class GameApp(App):
    """Base class for the games (see the module docstring)."""

    LIVE_STATES = ()   # states that pause when the game is covered

    def __init__(self, ctx):
        super().__init__(ctx)
        self.state = None
        self.new_best = False
        self._resume_state = None
        self._needs_full_redraw = True

    def enter(self):
        if self.state in self.LIVE_STATES:
            self.pause()
        self._needs_full_redraw = True

    def pause(self):
        """Pause now (the game resumes in the state it is in)."""
        self._resume_state = self.state
        self.state = PAUSED
        self._needs_full_redraw = True

    def redraw(self):
        """Draw the whole screen again on the next frame (without pausing,
        unlike enter())."""
        self._needs_full_redraw = True

    def resume(self):
        """Back to the state the game was paused in."""
        self.state = self._resume_state
        self._needs_full_redraw = True

    def on_event(self, evt, val):
        if self.state != PAUSED:
            self.on_game_event(evt, val)
        elif evt == CLICK:
            self.resume()
        elif evt == LONG:
            self.on_paused_long()

    def on_game_event(self, evt, val):
        """The game's own input (never called while paused). Default: long
        press leaves."""
        if evt == LONG:
            self.ctx.apps.pop()

    def on_paused_long(self):
        """Long press on the PAUSED screen. Default: leave the game."""
        self.ctx.apps.pop()

    def draw_paused(self, fb, hint=None):
        """The PAUSED overlay, with an optional extra hint line."""
        if hint is None:
            draw_band(fb, 40)
            ui.text(fb, "PAUSED", ui.CX, ui.CY - 6, ui.WHITE, 2)
            ui.text(fb, "click: resume", ui.CX, ui.CY + 12, ui.GREY)
            return
        draw_band(fb, 48)
        ui.text(fb, "PAUSED", ui.CX, ui.CY - 12, ui.WHITE, 2)
        ui.text(fb, "click: resume", ui.CX, ui.CY + 4, ui.GREY)
        ui.text(fb, hint, ui.CX, ui.CY + 16, ui.GREY)

    def draw_game_over(self, fb, result, best):
        """GAME OVER band: `result` (e.g. "score 120  wave 4"), then NEW
        BEST! or the record to beat."""
        draw_band(fb, 60)
        ui.text(fb, "GAME OVER", ui.CX, ui.CY - 18, ui.RED, 2)
        ui.text(fb, result, ui.CX, ui.CY + 2, ui.WHITE)
        if self.new_best:
            ui.text(fb, "NEW BEST!", ui.CX, ui.CY + 18, ui.YELLOW)
        else:
            ui.text(fb, "best %d   click: again" % best, ui.CX, ui.CY + 18,
                    ui.GREY)
