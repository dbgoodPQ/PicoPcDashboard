# 0008. Copy the DS3231 time into the Pico's RTC at boot

Status: accepted (phase 15)

## Context

The Pico's own RTC forgets the time when unplugged. A ZS-042 (DS3231)
module on I2C keeps it on a coin cell. The clock face redraws every second
and its `frame_key()` reads the time every frame.

## Decision

`core.rtc.Clock()` scans I2C0 at boot. If the module answers and its time is
valid, the time is copied into `machine.RTC()`. From then on `now()` reads
only the Pico's RTC. `Clock.set()` (Settings > Set time, and every
`deploy.ps1`) writes both. Without the module, or with a lost time, the
clock still runs and `hint()` shows "no clock module" or "set the time".

## Consequences

- No I2C traffic per frame.
- The Pico's RTC may drift from the module over long uptimes; it is
  resynchronised at every boot.
- The firmware works without the module plugged in.
