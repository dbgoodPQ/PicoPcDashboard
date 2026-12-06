"""Calculator: typing, each operator, left to right, repeated =, operator
change, Error (divide by zero, too big), exact decimals, rounding, memory,
the keypad cursor and going back."""

import _stubs
from _stubs import check

_stubs.temp_settings_file()
import config                                # noqa: E402  (after the stubs)
from core.settings import Settings           # noqa: E402
from core.events import CLICK, ROTATE, LONG  # noqa: E402
import apps.calc as calc                     # noqa: E402


class Apps:
    popped = 0

    def pop(self):
        Apps.popped += 1


class Ctx:
    pass


ctx = Ctx()
ctx.settings = Settings(config.DEFAULT_SETTINGS)
ctx.apps = Apps()


def keys(tool, seq):
    """Press keys given as a space separated string."""
    for key in seq.split():
        tool.press(key)
    return tool.display()


def run(seq):
    return keys(calc.CalcTool(ctx), seq)


print("typing")
tool = calc.CalcTool(ctx)
check(tool.display() == "0", "starts at 0")
check(keys(tool, "1 2 . 5") == "12.5", "digits and the decimal point")
check(keys(tool, ". 3") == "12.53", "a second point is ignored")
check(run("0 0 7") == "7", "leading zeros dropped")
check(run(". 5") == "0.5", "a point first means 0.")
check(run("1 2 3 4 5 6 7 8 9 0 1") == "1234567890",
      "at most %d digits" % calc.DIGITS)

tool = calc.CalcTool(ctx)
check([keys(tool, k) for k in "1 2 . 5 < < < <".split()][-4:] ==
      ["12.", "12", "1", "0"], "< deletes the last digit: 12. 12 1 0")
check(keys(tool, "<") == "0", "...and stays at 0")
check(keys(tool, "7 . 5 < 2") == "7.2", "typing goes on after a <")
check(run("7 + 5 = <") == "12", "< does nothing on a result")
check(run("7 + <") == "7", "...or right after an operator")
check(run("7 + 5 < 3 =") == "10", "a corrected number is used (7 + 3)")

print("operators")
check(run("7 + 5 =") == "12", "7 + 5 = 12")
check(run("7 - 9 =") == "-2", "7 - 9 = -2")
check(run("6 x 7 =") == "42", "6 x 7 = 42")
check(run("8 / 2 =") == "4", "8 / 2 = 4")
check(run("2 + 3 x 4 =") == "20", "left to right: 2 + 3 x 4 = 20")
tool = calc.CalcTool(ctx)
check(keys(tool, "2 + 3 x") == "5", "another operator shows the result so "
      "far")
check(run("9 + - 4 =") == "5", "two operators in a row: the last one counts")
tool = calc.CalcTool(ctx)
check([keys(tool, s) for s in ("5 + 2 =", "=", "=")] == ["7", "9", "11"],
      "= again repeats the last operation (7, 9, 11)")
check(run("5 + =") == "10", "5 + = uses 5 again")
check(run("3 + 4 = x 2 =") == "14", "a result goes on into the next sum")
check(run("3 + 4 = 9") == "9", "...a digit after = starts a new number")

print("exact decimals")
check(run("1 2 3 4 5 6 7 8 + 1 =") == "12345679", "12345678 + 1 exact")
check(run(". 1 + . 2 =") == "0.3", "0.1 + 0.2 = 0.3")
check(run("1 / 3 =") == "0.333333333", "1 / 3 rounded to fit")
check(run("2 / 3 =") == "0.666666667", "2 / 3 rounds up")
check(run("1 0 / 4 =") == "2.5", "10 / 4 = 2.5")
check(run("1 . 5 x 1 . 5 =") == "2.25", "1.5 x 1.5 = 2.25")
check(run("0 - 1 / 3 =") == "-0.333333333", "negatives round too")

print("errors")
tool = calc.CalcTool(ctx)
check(keys(tool, "5 / 0 =") == "Error", "divide by zero: Error")
check(keys(tool, "3 + 4 =") == "Error", "...keys do nothing")
check(keys(tool, "C") == "0" and keys(tool, "2 + 2 =") == "4", "...until C")
check(run("9 9 9 9 9 9 9 9 9 9 x 1 0 =") == "Error", "too big: Error")
check(run("9 9 9 9 9 9 9 9 9 9 + 1 =") == "Error", "...also at 10 000 000 000")
check(run("9 9 9 9 9 9 9 9 9 . 9 + . 0 5 =") == "1000000000",
      "a result that rounds to fit (999999999.95 -> 1000000000)")

print("memory")
tool = calc.CalcTool(ctx)
keys(tool, "5 M+")
check(tool.memory == (5, 0), "M+ adds the display to the memory")
keys(tool, "3 M+")
check(tool.memory == (8, 0), "...and again (8)")
check(keys(tool, "C MR") == "8", "C keeps it, MR recalls it")
check(keys(tool, "x 2 =") == "16", "a recalled number is used in a sum")
check(keys(tool, "2 + MR =") == "10", "...also as the second number")
keys(tool, "MC")
check(tool.memory == calc.ZERO, "MC clears it")
tool = calc.CalcTool(ctx)
keys(tool, "4 + 6 = M+")
check(tool.memory == (10, 0), "M+ on a result")

print("keypad")
tool = calc.CalcTool(ctx)
check(calc.KEYS[tool.selected] == "7", "the cursor starts on 7")
tool.on_event(ROTATE, 1)
check(calc.KEYS[tool.selected] == "8", "clockwise: to the right")
tool.on_event(ROTATE, 3)
check(calc.KEYS[tool.selected] == "4", "...past the row end: the next row")
tool.on_event(ROTATE, -1)
check(calc.KEYS[tool.selected] == "/", "counter-clockwise: back")
tool.selected = calc.KEYS.index("+")
tool.on_event(ROTATE, 1)
check(calc.KEYS[tool.selected] == "=", "after +: the = key at the bottom")
tool.on_event(ROTATE, 1)
check(tool.selected == 0, "past it: back to the first key")
tool.on_event(ROTATE, -1)
tool.on_event(CLICK, 0)
check(calc.KEYS[tool.selected] == "=" and tool.display() == "0",
      "= can be pressed")
tool.selected = calc.KEYS.index("9")
tool.on_event(CLICK, 0)
check(tool.display() == "9", "click presses the key")
tool.on_event(LONG, 0)
check(Apps.popped == 1, "long press: back to Tools")
out, gaps, labels = 0.0, [], True
for row in range(calc.ROWS):
    y0 = calc.row_y(row)
    for y in range(y0, y0 + calc.KEY_H):
        for col in range(calc.COLS):
            x0, x1 = calc.column_span(col, y)
            for x in (x0, x1 - 1):
                dist = ((x + 0.5 - 120) ** 2 + (y + 0.5 - 120) ** 2) ** 0.5
                out = max(out, dist)
        left_x = calc.column_span(0, y)[0]
        right_x = calc.column_span(3, y)[1]
        half = calc.half_width(y)
        gaps.append(max(120 - half - left_x, right_x - (120 + half)))
        gaps.append(120 - calc.EDGE_R)
    for col in range(calc.COLS):
        label_centre = calc.label_x(col, row)
        x0, x1 = calc.column_span(col, y0 + calc.KEY_H // 2)
        labels = labels and x0 <= label_centre - 8 and label_centre + 8 <= x1
for y in list(range(120 - calc.EDGE_R, calc.TOP_Y)) + list(
        range(calc.BOTTOM_Y, 120 + calc.EDGE_R)):
    half = calc.half_width(y)
    for x in (int(-(-(120 - half) // 1)), int(120 + half) - 1):
        dist = ((x + 0.5 - 120) ** 2 + (y + 0.5 - 120) ** 2) ** 0.5
        out = max(out, dist)
check(calc.EQUALS_Y - 8 >= calc.BOTTOM_Y and
      2 * calc.half_width(calc.EQUALS_Y + 8) > 20,
      "the = label fits in the bottom")
check(calc.TOP_Y < calc.DISPLAY_Y - 8 and calc.MARK_Y < calc.TOP_Y - 4 and
      calc.BOTTOM_Y > calc.row_y(calc.ROWS - 1) + calc.KEY_H,
      "the dark top sits above the result, the bottom under the keys")
check(out <= 119.5, "every key pixel is on the screen (farthest %.1f px "
      "from the centre)" % out)
check(max(gaps) <= 3, "the outer keys reach the round edge on every line")
mids = set((calc.column_span(1, calc.row_y(row)),
            calc.column_span(2, calc.row_y(row)))
           for row in range(calc.ROWS))
check(len(mids) == 1, "the middle columns line up in every row")
check(labels, "every label fits inside its key")
fb = _stubs.FrameBuffer()
for seq in ("", "5 M+", "5 +", "5 / 0 ="):
    tool = calc.CalcTool(ctx)
    keys(tool, seq) if seq else None
    tool.draw(fb)
print("CALC OK")
