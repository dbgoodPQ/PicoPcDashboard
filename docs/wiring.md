# Wiring

All pins are defined in `firmware/config.py`.

## GC9A01 1.28" round display (SPI1)

| Display pin | Pico pin | GPIO |
|---|---|---|
| VCC | 3V3(OUT) (pin 36) | – |
| GND | GND | – |
| SCL / SCK | pin 14 | GP10 (SPI1 SCK) |
| SDA / MOSI | pin 15 | GP11 (SPI1 TX) |
| CS | pin 12 | GP9 |
| DC | pin 11 | GP8 |
| RST | pin 16 | GP12 |
| BL / BLK | pin 10 | GP7 (PWM brightness) |

**GP28 is reserved** (not wired): the SPI peripheral needs a MISO pin and its default (GP8) is our DC pin.

If BL is left unconnected the backlight is usually always on; then set `DISPLAY_BL = None`.

## Rotary encoder module (CLK, DT, SW, +, GND)

| Encoder pin | Pico pin | GPIO |
|---|---|---|
| CLK | pin 19 | GP14 |
| DT | pin 20 | GP15 |
| SW | pin 17 | GP13 |
| + | 3V3(OUT) (pin 36) | – |
| GND | GND | – |

Power the encoder from **3V3, not VBUS/5V**: the Pico's GPIOs are not 5V-tolerant.

## Controls

| Action | Meaning |
|---|---|
| Rotate | move selection / change value / change page |
| Click | open / select / confirm |
| Long press (0.6 s) | back |
