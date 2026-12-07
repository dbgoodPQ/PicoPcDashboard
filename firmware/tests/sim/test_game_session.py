"""Game session contract (core.game), for every game on the simulated
device: open it from the Games menu, start it, cover it with another screen
and come back: PAUSED; turning does nothing; click: back in the same state;
long press on PAUSED: leave (OffRoad: back to the planet list).
Run: python firmware/tests/sim/test_game_session.py
"""

import sys

from _stubs import check
from device import Device

device = Device()
from apps import catalogue                   # noqa: E402  (after the device)
from core.app import App                     # noqa: E402
from core.game import PAUSED                 # noqa: E402

START_CLICKS = {catalogue.OFFROAD: 2}        # planet, then difficulty


class Screen(App):
    """Another screen covering the game (e.g. a timer alert)."""


def cover_and_back():
    device.start(Screen)
    device.apps.pop()


for entry in catalogue.GAMES:
    print(entry.class_name)
    if device.top.name != "Games":
        device.open("Games")
    device.open(entry.name)
    game = device.top
    for _ in range(START_CLICKS.get(entry, 1)):
        device.click()
    live = game.state
    check(live in game.LIVE_STATES, "a click starts the game")

    cover_and_back()
    check(game.state == PAUSED, "covered and back: PAUSED")
    device.turn(3)
    device.turn(-5)
    check(game.state == PAUSED, "turning the knob does nothing")
    device.click()
    check(game.state == live, "click: back in the same state")

    cover_and_back()
    device.hold()
    if entry is catalogue.OFFROAD:
        module = sys.modules[entry.module]
        check(device.top is game and game.state == module.TITLE,
              "long press on PAUSED: back to the planet list")
        device.hold()
    else:
        check(device.top is not game, "long press on PAUSED: leave")

print("all games follow the game session contract")
