#!/usr/bin/env python3
"""gpu_log.py OUT.csv [HOURS]: twice a second, the card's clocks, power, temperatures and load (sysfs reads only)."""
import glob
import sys
import time

H = next(h for h in glob.glob("/sys/class/drm/card*/device/hwmon/hwmon*") if glob.glob(h + "/freq2_input"))
D = H.split("/hwmon/")[0]
F = {"sclk": H + "/freq1_input", "mclk": H + "/freq2_input", "power": H + "/power1_average", "edge": H + "/temp1_input",
     "hot": H + "/temp2_input", "mem": H + "/temp3_input", "busy": D + "/gpu_busy_percent", "vram": D + "/mem_info_vram_used",
     "gtt": D + "/mem_info_gtt_used"}


def rd(p):
    try:
        return int(open(p).read())
    except (OSError, ValueError):
        return -1


end = time.time() + 3600 * float(sys.argv[2] if len(sys.argv) > 2 else 11)
with open(sys.argv[1], "a", buffering=1) as f:
    f.write("time," + ",".join(F) + "\n")
    while time.time() < end:
        f.write(f"{time.time():.1f}," + ",".join(str(rd(p)) for p in F.values()) + "\n")
        time.sleep(0.5)
