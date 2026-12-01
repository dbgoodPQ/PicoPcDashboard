# Hardware + behaviour configuration. Change pins here only.

# --- Display: GC9A01 1.28" 240x240 round, on SPI1 ---
DISPLAY_SPI_ID = 1
DISPLAY_SCK = 10
DISPLAY_MOSI = 11
DISPLAY_CS = 9
DISPLAY_DC = 8
DISPLAY_RST = 12
DISPLAY_MISO = 28          # unused by the display; reserved so SPI1 doesn't grab GP8 (DC)
DISPLAY_BL = 7            # PWM backlight; set to None if BL is not wired
DISPLAY_BAUD = 40_000_000  # try 62_500_000 if wiring is short and clean
DISPLAY_ROTATION = 0       # 0..3 (90 degree steps)
DISPLAY_BGR = True         # flip if red and blue are swapped

# --- Rotary encoder (KY-040 style module: CLK, DT, SW, +, GND) ---
ENC_CLK = 14
ENC_DT = 15
ENC_SW = 13
ENC_STEPS_PER_DETENT = 2   # this module rests at both 00 and 11 (verified on hardware)
LONG_PRESS_MS = 600
DEBOUNCE_MS = 20

# --- PC link ---
LINK_TIMEOUT_MS = 3000     # no data for this long => "Waiting for PC"

# --- Main loop ---
FPS = 30

# --- Defaults for user settings (saved in settings.json on the Pico) ---
DEFAULT_SETTINGS = {
    "brightness": 80,
    "enc_reverse": False,
}
