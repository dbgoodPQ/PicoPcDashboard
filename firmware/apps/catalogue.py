"""The menu entries whose code is loaded only when opened (core.lazy):
each one's module, app class, name, colour and icon, declared once here.

The menus show these before the app's code is loaded; the app classes take
their name, colour and icon from the same entry (and the games draw in
their entry's colour), so the two never drift apart.
"""

from core import ui, icons


class Entry:
    """One lazily loaded menu entry."""

    def __init__(self, module, class_name, name, color, icon):
        self.module = module            # e.g. "apps.pong"
        self.class_name = class_name    # e.g. "PongApp"
        self.name = name
        self.color = color
        self.icon = icon


# ---- Games sub menu
PONG = Entry("apps.pong", "PongApp", "Pong", ui.GREEN, icons.pong)
SNAKE = Entry("apps.snake", "SnakeApp", "Snake", ui.rgb(150, 230, 50),
              icons.snake)
DEFENDER = Entry("apps.defender", "DefenderApp", "Defender", ui.ORANGE,
                 icons.defender)
OFFROAD = Entry("apps.offroad.game", "OffRoadApp", "Orbit OffRoad",
                ui.rgb(255, 120, 40), icons.truck)
MINES = Entry("apps.mines", "MinesApp", "Round Mines", ui.rgb(230, 60, 60),
              icons.mine)
ASTEROIDS = Entry("apps.asteroids", "AsteroidsApp", "Asteroid Ring",
                  ui.rgb(170, 140, 255), icons.rock)
SKYSHIELD = Entry("apps.skyshield", "SkyShieldApp", "Sky Shield",
                  ui.rgb(80, 200, 255), icons.shield)
GAMES = (PONG, SNAKE, DEFENDER, OFFROAD, MINES, ASTEROIDS, SKYSHIELD)

# ---- main menu
TOOLS = Entry("apps.tools", "ToolsApp", "Tools", ui.PURPLE, icons.wrench)
SETTINGS = Entry("apps.settings_app", "SettingsApp", "Settings", ui.GREY,
                 icons.gear)

# ---- Tools sub menu
CALC = Entry("apps.calc", "CalcTool", "Calc", ui.CYAN, icons.calc)
