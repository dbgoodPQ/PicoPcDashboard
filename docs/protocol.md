# PC ↔ Pico protocol (v1)

Transport: USB CDC serial (the Pico's MicroPython REPL port). Baud rate is irrelevant over USB.
Framing: one JSON object per line, terminated by `\n`.

## PC → Pico

Sent by `host/agent.py` once a second by default.

```json
{"v":1,"cpu":2.7,"cores":12,"ram":47.3,"ram_used":5.38,"ram_total":11.38,"gpu":1.4,"temp":43.9,"disk_r":189,"disk_w":484,"net_rx":2,"net_tx":0,"bat":100,"plug":true}
```

| Key | Type | Meaning |
|---|---|---|
| `v` | int | protocol version |
| `cpu` | float | total CPU usage % |
| `cores` | int | logical core count |
| `ram` | float | RAM usage % |
| `ram_used` | float | GB used |
| `ram_total` | float | GB total |
| `gpu` | float | GPU 3D engine load % (Windows "GPU Engine" counter, needs pywin32) |
| `temp` | float | °C, hottest ACPI thermal zone (not the exact CPU core temperature) |
| `disk_r`, `disk_w` | int | disk read / write, KB/s, all disks |
| `net_rx`, `net_tx` | int | network download / upload, KB/s, all adapters |
| `bat` | int | battery % |
| `plug` | bool | on AC power |
| `cl5`, `cl7` | int | Claude plan usage: % of the 5-hour / 7-day limit used (0 once the window has reset) |
| `cl5r`, `cl7r` | int | seconds until that window resets, -1 = unknown / already reset |

The `cl*` keys come from `host/claude_statusline.py` (Claude Code's status
line), only when its file exists.

Optional keys (`gpu` and after) are left out when the PC can't provide them;
the Pico then hides the matching Stats page.

Keys are merged into the Pico's state, so a message may contain only some keys.
Unknown keys are ignored, which means new stats can be added without breaking older firmware.
If no line arrives for `LINK_TIMEOUT_MS` (3 s), the Pico treats the PC as gone: PC Stats is greyed out in the menu and an open Stats screen returns to the menu.

## Pico → PC (reserved)

Lines starting with `{` are events from the Pico, e.g. `{"evt":"pomodoro_done"}` (future).
Anything else is debug output or a traceback and can be logged and ignored.

## Notes

- Avoid sending byte `0x03` (Ctrl-C) or `0x04`: MicroPython treats them as REPL control characters.
  JSON text never contains them.
- Only one program can hold the COM port. Stop the agent before running `mpremote` or Thonny.
