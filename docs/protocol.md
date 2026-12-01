# PC ↔ Pico protocol (v1)

Transport: USB CDC serial (the Pico's MicroPython REPL port). Baud rate is irrelevant over USB.
Framing: one JSON object per line, terminated by `\n`.

## PC → Pico

Sent by `host/agent.py` once a second by default.

```json
{"v":1,"cpu":23.5,"cores":16,"ram":61.2,"ram_used":9.78,"ram_total":15.94}
```

| Key | Type | Meaning |
|---|---|---|
| `v` | int | protocol version |
| `cpu` | float | total CPU usage % |
| `cores` | int | logical core count |
| `ram` | float | RAM usage % |
| `ram_used` | float | GB used |
| `ram_total` | float | GB total |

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
