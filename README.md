# Pico PC Dashboard

A Raspberry Pi Pico with a round 1.28" GC9A01 screen and a rotary encoder that sits next to your PC.
It shows PC stats, plays small games and runs small tools. Everything is controlled with the knob.

- **Firmware:** MicroPython on the Pico (`firmware/`)
- **PC agent:** Python script that streams stats over USB serial (`host/`)

## Roadmap

| Phase | Content | Status |
|---|---|---|
| 0 | Skeleton, display driver, encoder, USB link, menu, settings | ✅ tested on hardware |
| 1 | PC stats: CPU + RAM gauges | ✅ tested on hardware |
| 2 | Ring Pong vs computer (Easy/Normal/Hard), partial screen updates | ✅ tested on hardware |
| 3 | Pomodoro timer (background timer, alert, mini countdown on stats) | ✅ tested on hardware |
| 4 | More PC stats: GPU load, temperature, disk + network graphs, battery | ✅ tested on hardware |
| 5 | Stopwatch + countdown timer (background, alert at zero) | ✅ tested on hardware |
| 6 | Tools sub menu: dice, coin flip, random number picker | ✅ tested on hardware |
| 7 | Games sub menu (Pong moved in) + Ring Snake with bonus food and best score | ✅ tested on hardware |
| 8 | Core Defender: Breakout-style game around the centre | ✅ tested on hardware |
| later | more games / tools, ... | |

## Controls

Rotate = move / change · Click = select · Long press = back

## Hardware

- Raspberry Pi Pico (RP2040)
- GC9A01 1.28" 240x240 round SPI display
- KY-040 style rotary encoder module with push button

See [docs/wiring.md](docs/wiring.md).

## 1. Flash MicroPython (one time)

1. Download the latest **Raspberry Pi Pico** (RPI_PICO) `.uf2` from https://micropython.org/download/RPI_PICO/ (v1.22 or newer).
2. Hold the **BOOTSEL** button on the Pico while plugging it into USB.
3. A drive called `RPI-RP2` appears. Copy the `.uf2` file onto it.
4. The Pico reboots into MicroPython and shows up as a COM port.

## 2. Install the PC tools

```powershell
cd host
python -m pip install -r requirements.txt
```

## 3. Test the hardware (recommended first time)

```powershell
cd firmware
mpremote cp -r core drivers : + cp config.py :
mpremote run tests/test_display.py   # colours + orientation + frame time
mpremote run tests/test_encoder.py   # one click = one step? (Ctrl-C to stop)
```

Fix any issues in `firmware/config.py` (`DISPLAY_BGR`, `DISPLAY_ROTATION`, `ENC_STEPS_PER_DETENT`).

## 4. Deploy the firmware

```powershell
.\tools\deploy.ps1          # or: .\tools\deploy.ps1 -Port COM5
```

The Pico restarts into the menu. It also works without a PC (any USB power):
PC Stats is greyed out ("no PC") until the agent is sending data, and if the
agent stops while you are on Stats it returns to the menu.

## 5. Run the PC agent

```powershell
python host\agent.py        # -v to see the data, --port COMx to force a port
```

> Only one program can use the Pico's COM port at a time. Stop the agent (Ctrl-C) before deploying or using Thonny/mpremote.

## 6. Autostart the agent with Windows (optional)

```powershell
.\tools\autostart-install.ps1     # creates a Task Scheduler task, runs at sign-in, no console window
.\tools\autostart-uninstall.ps1   # removes it
```

- Log file: `%LOCALAPPDATA%\PicoPcDashboard\agent.log`
- Only one agent runs at a time; a second copy exits immediately.
- `tools\deploy.ps1` stops the task before copying firmware and restarts it afterwards.
- To use mpremote/Thonny manually: `Stop-ScheduledTask "PicoPcDashboard Agent"`, then `Start-ScheduledTask "PicoPcDashboard Agent"` when done.

## Project layout

```
firmware/
  main.py            entry point / main loop
  config.py          pins + defaults
  drivers/           gc9a01.py (display), encoder.py
  core/              app framework, ui helpers, serial link, settings, icons
  apps/              menu, stats, settings, placeholders
  tests/             hardware test scripts
host/agent.py        PC stats sender
docs/                wiring + protocol
tools/deploy.ps1     copy firmware to the Pico
```

## Adding an app

Subclass `core.app.App` (`on_event`, `update`, `draw`), give it a `name`, `color` and `icon`,
and add it to the `items` list in `firmware/main.py`.
