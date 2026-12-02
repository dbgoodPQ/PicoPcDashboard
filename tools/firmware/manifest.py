# MicroPython freeze manifest: the standard rp2 modules plus the dashboard
# packages. Frozen code runs from flash, so it uses almost no RAM.
# main.py and config.py are NOT frozen: they stay editable files on the Pico.
# /fw is the repo's firmware/ folder, mounted by tools/build_firmware.ps1.

include("$(PORT_DIR)/boards/manifest.py")

package("core", base_path="/fw")
package("drivers", base_path="/fw")
package("apps", base_path="/fw")
