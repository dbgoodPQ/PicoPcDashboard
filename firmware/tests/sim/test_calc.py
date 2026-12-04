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


def keys(c, seq):
    """Press keys given as a space separated string."""
    for k in seq.split():
        c.press(k)
    return c.display()


def run(seq):
    return keys(calc.CalcTool(ctx), seq)


print("typing")
c = calc.CalcTool(ctx)
check(c.display() == "0", "starts at 0")
check(keys(c, "1 2 . 5") == "12.5", "digits and the decimal point")
check(keys(c, ". 3") == "12.53", "a second point is ignored")
check(run("0 0 7") == "7", "leading zeros dropped")
check(run(". 5") == "0.5", "a point first means 0.")
check(run("1 2 3 4 5 6 7 8 9 0 1") == "1234567890",
      "at most %d digits" % calc.DIGITS)

c = calc.CalcTool(ctx)
check([keys(c, k) for k in "1 2 . 5 < < < <".split()][-4:] ==
      ["12.", "12", "1", "0"], "< deletes the last digit: 12. 12 1 0")
check(keys(c, "<") == "0", "...and stays at 0")
check(keys(c, "7 . 5 < 2") == "7.2", "typing goes on after a <")
check(run("7 + 5 = <") == "12", "< does nothing on a result")
check(run("7 + <") == "7", "...or right after an operator")
check(run("7 + 5 < 3 =") == "10", "a corrected number is used (7 + 3)")

print("operators")
check(run("7 + 5 =") == "12", "7 + 5 = 12")
check(run("7 - 9 =") == "-2", "7 - 9 = -2")
check(run("6 x 7 =") == "42", "6 x 7 = 42")
check(run("8 / 2 =") == "4", "8 / 2 = 4")
check(run("2 + 3 x 4 =") == "20", "left to right: 2 + 3 x 4 = 20")
c = calc.CalcTool(ctx)
check(keys(c, "2 + 3 x") == "5", "another operator shows the result so "
      "far")
check(run("9 + - 4 =") == "5", "two operators in a row: the last one counts")
c = calc.CalcTool(ctx)
check([keys(c, s) for s in ("5 + 2 =", "=", "=")] == ["7", "9", "11"],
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
c = calc.CalcTool(ctx)
check(keys(c, "5 / 0 =") == "Error", "divide by zero: Error")
check(keys(c, "3 + 4 =") == "Error", "...keys do nothing")
check(keys(c, "C") == "0" and keys(c, "2 + 2 =") == "4", "...until C")
check(run("9 9 9 9 9 9 9 9 9 9 x 1 0 =") == "Error", "too big: Error")
check(run("9 9 9 9 9 9 9 9 9 9 + 1 =") == "Error", "...also at 10 000 000 000")
check(run("9 9 9 9 9 9 9 9 9 . 9 + . 0 5 =") == "1000000000",
      "a result that rounds to fit (999999999.95 -> 1000000000)")

print("memory")
c = calc.CalcTool(ctx)
keys(c, "5 M+")
check(c.mem == (5, 0), "M+ adds the display to the memory")
keys(c, "3 M+")
check(c.mem == (8, 0), "...and again (8)")
check(keys(c, "C MR") == "8", "C keeps it, MR recalls it")
check(keys(c, "x 2 =") == "16", "a recalled number is used in a sum")
check(keys(c, "2 + MR =") == "10", "...also as the second number")
keys(c, "MC")
check(c.mem == calc.ZERO, "MC clears it")
c = calc.CalcTool(ctx)
keys(c, "4 + 6 = M+")
check(c.mem == (10, 0), "M+ on a result")

print("keypad")
c = calc.CalcTool(ctx)
check(calc.KEYS[c.sel] == "7", "the cursor starts on 7")
c.on_event(ROTATE, 1)
check(calc.KEYS[c.sel] == "8", "clockwise: to the right")
c.on_event(ROTATE, 3)
check(calc.KEYS[c.sel] == "4", "...past the row end: the next row")
c.on_event(ROTATE, -1)
check(calc.KEYS[c.sel] == "/", "counter-clockwise: back")
c.sel = calc.KEYS.index("+")
c.on_event(ROTATE, 1)
check(calc.KEYS[c.sel] == "=", "after +: the = key at the bottom")
c.on_event(ROTATE, 1)
check(c.sel == 0, "past it: back to the first key")
c.on_event(ROTATE, -1)
c.on_event(CLICK, 0)
check(calc.KEYS[c.sel] == "=" and c.display() == "0", "= can be pressed")
c.sel = calc.KEYS.index("9")
c.on_event(CLICK, 0)
check(c.display() == "9", "click presses the key")
c.on_event(LONG, 0)
check(Apps.popped == 1, "long press: back to Tools")
out, gaps, labels = 0.0, [], True
for r in range(calc.ROW_N):
    y0 = calc.row_y(r)
    for y in range(y0, y0 + calc.KEY_H):
        for c in range(calc.COLS):
            x0, x1 = calc.span(c, y)
            for x in (x0, x1 - 1):
                d = ((x + 0.5 - 120) ** 2 + (y + 0.5 - 120) ** 2) ** 0.5
                out = max(out, d)
        xa = calc.span(0, y)[0]
        xb = calc.span(3, y)[1]
        gaps.append(max(120 - calc.edge(y) - xa, xb - (120 + calc.edge(y))))
        gaps.append(120 - calc.EDGE_R)
    for c in range(calc.COLS):
        lx = calc.label_x(c, r)
        x0, x1 = calc.span(c, y0 + calc.KEY_H // 2)
        labels = labels and x0 <= lx - 8 and lx + 8 <= x1
for y in list(range(120 - calc.EDGE_R, calc.TOP_Y)) + list(
        range(calc.BOTTOM_Y, 120 + calc.EDGE_R)):
    h = calc.edge(y)
    for x in (int(-(-(120 - h) // 1)), int(120 + h) - 1):
        d = ((x + 0.5 - 120) ** 2 + (y + 0.5 - 120) ** 2) ** 0.5
        out = max(out, d)
check(calc.EQ_Y - 8 >= calc.BOTTOM_Y and
      2 * calc.edge(calc.EQ_Y + 8) > 20, "the = label fits in the bottom")
check(calc.TOP_Y < calc.DISPLAY_Y - 8 and calc.MARK_Y < calc.TOP_Y - 4 and
      calc.BOTTOM_Y > calc.row_y(calc.ROW_N - 1) + calc.KEY_H,
      "the dark top sits above the result, the bottom under the keys")
check(out <= 119.5, "every key pixel is on the screen (farthest %.1f px "
      "from the centre)" % out)
check(max(gaps) <= 3, "the outer keys reach the round edge on every line")
mids = set((calc.span(1, calc.row_y(r)), calc.span(2, calc.row_y(r)))
           for r in range(calc.ROW_N))
check(len(mids) == 1, "the middle columns line up in every row")
check(labels, "every label fits inside its key")
fb = _stubs.FrameBuffer()
for s in ("", "5 M+", "5 +", "5 / 0 ="):
    c = calc.CalcTool(ctx)
    keys(c, s) if s else None
    c.draw(fb)
print("CALC OK")
