"""Hardware + behaviour configuration. Change pins here only."""

# --- Display: GC9A01 1.28" 240x240 round, on SPI1 ---
DISPLAY_SPI_ID = 1
DISPLAY_SCK = 10
DISPLAY_MOSI = 11
DISPLAY_CS = 9
DISPLAY_DC = 8
DISPLAY_RST = 12
# MISO is unused by the display; reserved so SPI1 doesn't grab GP8 (DC)
DISPLAY_MISO = 28
# this module has no BL pin (backlight always on); a GPIO number enables PWM
DISPLAY_BL = None
# requested; this MicroPython build caps SPI at 24 MHz (clk_peri 48 MHz)
DISPLAY_BAUD = 40_000_000
DISPLAY_ROTATION = 0       # 0..3 (90 degree steps)
DISPLAY_BGR = True         # flip if red and blue are swapped

# --- Rotary encoder (KY-040 style module: CLK, DT, SW, +, GND) ---
ENC_CLK = 14
ENC_DT = 15
ENC_SW = 13
ENC_STEPS_PER_DETENT = 2   # rests at both 00 and 11 (verified on hardware)
LONG_PRESS_MS = 600
DEBOUNCE_MS = 20

# --- Real-time clock: ZS-042 module (DS3231) on I2C0 ---
RTC_I2C_ID = 0
RTC_SDA = 4
RTC_SCL = 5

# --- Main loop ---
FPS = 30
DEBUG_PERF = False         # print frame time + free memory over USB every 2 s
CPU_FREQ = 250_000_000     # overclock (default 125 MHz); halves drawing time

# --- Defaults for user settings (saved in settings.json on the Pico) ---
DEFAULT_SETTINGS = {
    "enc_reverse": False,
    "saver_min": 0,        # screen off after this many idle minutes, 0 never
    "pong_level": 1,       # 0 Easy, 1 Normal, 2 Hard
    "pomo_focus": 25,      # minutes
    "pomo_short": 5,
    "pomo_long": 15,
    "pomo_rounds": 4,      # focus sessions before a long break
    "pomo_auto": False,    # start the next phase automatically
    "timer_s": 300,        # last countdown timer length, seconds
    "snake_best": 0,       # Snake high score
    "defender_best": 0,    # Core Defender high score
    "offroad": {},         # Orbit OffRoad: unlocks, best places and times
    "mines_best": {},      # Round Mines: best time (ms) per level
    "asteroid_best": 0,    # Asteroid Ring high score
    "skyshield_best": 0,   # Sky Shield high score
}

# Length of one Pomodoro "minute" in ms. Set to e.g. 5000 to test quickly.
POMO_MINUTE_MS = 60_000
