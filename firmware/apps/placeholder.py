# Temporary screen for apps planned in later phases.

from core.app import App
from core import ui


class ComingSoonApp(App):
    def __init__(self, ctx, name, color, icon, phase):
        super().__init__(ctx)
        self.name = name
        self.color = color
        self.icon = icon
        self.phase = phase

    def draw(self, fb):
        ui.arc(fb, ui.CX, ui.CY, 118, 6, 0, 360, self.color, 6)
        if self.icon:
            self.icon(fb, ui.CX, ui.CY - 50, self.color)
        ui.text(fb, self.name, ui.CX, ui.CY - 10, ui.WHITE, 2)
        ui.text(fb, "Coming in", ui.CX, ui.CY + 16, ui.GREY)
        ui.text(fb, "phase %d" % self.phase, ui.CX, ui.CY + 30, ui.GREY)
        ui.text(fb, "hold to go back", ui.CX, ui.CY + 60, ui.GREY)
