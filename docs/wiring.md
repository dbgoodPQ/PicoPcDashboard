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
| BL / BLK | not connected | this module has no BL pin; backlight is always on |

**GP28 is reserved** (not wired): the SPI peripheral needs a MISO pin and its default (GP8) is our DC pin.

For a module that does have a BL pin, wire it to a free GPIO (e.g. GP7) and set `DISPLAY_BL` to that number to get PWM brightness.

## Rotary encoder module (CLK, DT, SW, +, GND)

| Encoder pin | Pico pin | GPIO |
|---|---|---|
| CLK | pin 19 | GP14 |
| DT | pin 20 | GP15 |
| SW | pin 17 | GP13 |
| + | 3V3(OUT) (pin 36) | – |
| GND | GND | – |

Power the encoder from **3V3, not VBUS/5V**: the Pico's GPIOs are not 5V-tolerant.

## ZS-042 real-time clock module (DS3231, I2C0)

| Module pin | Pico pin | GPIO |
|---|---|---|
| VCC | 3V3(OUT) (pin 36) | – |
| GND | GND | – |
| SDA | pin 6 | GP4 (I2C0 SDA) |
| SCL | pin 7 | GP5 (I2C0 SCL) |
| 32K, SQW | not connected | – |

The module has its own pull-up resistors. Keep VCC on **3V3**: the ZS-042
tries to recharge its coin cell, which barely happens at 3.3 V (fine with a
normal CR2032) but would at 5 V. Without the module the clock runs from the
Pico's own RTC and shows "no clock module"; it then forgets the time when
unplugged.

## Controls

| Action | Meaning |
|---|---|
| Rotate | move selection / change value / change page |
| Click | open / select / confirm |
| Long press (0.6 s) | back |
