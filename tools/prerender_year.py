"""Pre-render one 1-bit sundial PNG per day of a year into a static folder.

Output layout (under --out):
    MM-DD.png              one dial per day (02-29 copied from 02-28 in non-leap years)
    marks/MM-DD.json       marks dict for selected dates only
    index.json             config, file count, size statistics

Usage:
    python tools/prerender_year.py --year 2026 --lat 50.0755 --lon 14.4378 --tz Europe/Prague \
        --facing-az 180 --tilt 0 --roll 0 --pin-x 400 --pin-y 360 --pin-h 15 \
        --width 800 --height 480 --pitch 0.204 --out out/year
"""
from __future__ import annotations

import argparse
import datetime as _dt
import json
import os
import shutil
import statistics
import sys
import time

_REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

from zoneinfo import ZoneInfo  # noqa: E402

from sundial.geometry import Display  # noqa: E402
from sundial.render import build_dial  # noqa: E402

MARK_DATES = ("03-20", "03-29", "06-21", "09-23", "10-25", "12-21")


def _is_leap(year: int) -> bool:
    return year % 4 == 0 and (year % 100 != 0 or year % 400 == 0)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Pre-render a year of sundial dials as 1-bit PNGs")
    ap.add_argument("--year", type=int, required=True)
    ap.add_argument("--lat", type=float, default=50.0755)
    ap.add_argument("--lon", type=float, default=14.4378)
    ap.add_argument("--tz", default="Europe/Prague")
    ap.add_argument("--width", type=int, default=800)
    ap.add_argument("--height", type=int, default=480)
    ap.add_argument("--pitch", type=float, default=0.204)
    ap.add_argument("--facing-az", type=float, default=180.0)
    ap.add_argument("--tilt", type=float, default=0.0)
    ap.add_argument("--roll", type=float, default=0.0)
    ap.add_argument("--pin-x", type=float, default=400.0)
    ap.add_argument("--pin-y", type=float, default=120.0)
    ap.add_argument("--pin-h", type=float, default=20.0)
    ap.add_argument("--glass-mm", type=float, default=0.0)
    ap.add_argument("--glass-n", type=float, default=1.5)
    ap.add_argument("--out", default="out/year")
    a = ap.parse_args(argv)

    ZoneInfo(a.tz)  # fail early on a bad zone name
    disp = Display(width=a.width, height=a.height, pitch_mm=a.pitch, facing_az=a.facing_az, tilt=a.tilt,
                   roll=a.roll, pin_x=a.pin_x, pin_y=a.pin_y, pin_h_mm=a.pin_h,
                   glass_mm=a.glass_mm, glass_n=a.glass_n)
    out_dir = a.out
    marks_dir = os.path.join(out_dir, "marks")
    os.makedirs(marks_dir, exist_ok=True)

    leap = _is_leap(a.year)
    t0 = time.perf_counter()
    sizes = []
    day = _dt.date(a.year, 1, 1)
    while day.year == a.year:
        mmdd = day.strftime("%m-%d")
        path = os.path.join(out_dir, f"{mmdd}.png")
        img, marks = build_dial(disp, day, a.lat, a.lon, a.tz)
        img.save(path, "PNG", optimize=True)
        sizes.append(os.path.getsize(path))
        if mmdd in MARK_DATES:
            with open(os.path.join(marks_dir, f"{mmdd}.json"), "w", encoding="utf-8") as f:
                json.dump(marks, f, ensure_ascii=False, indent=1)
        day += _dt.timedelta(days=1)

    if not leap:
        src = os.path.join(out_dir, "02-28.png")
        dst = os.path.join(out_dir, "02-29.png")
        shutil.copyfile(src, dst)
        sizes.append(os.path.getsize(dst))

    elapsed = time.perf_counter() - t0
    total = sum(sizes)
    stats = {
        "file_count": len(sizes),
        "total_bytes": total,
        "min_bytes": min(sizes),
        "max_bytes": max(sizes),
        "mean_bytes": round(statistics.fmean(sizes), 1),
    }
    config = {
        "year": a.year, "lat": a.lat, "lon": a.lon, "tz": a.tz, "width": a.width, "height": a.height,
        "pitch_mm": a.pitch, "facing_az": a.facing_az, "tilt": a.tilt, "roll": a.roll,
        "pin_x": a.pin_x, "pin_y": a.pin_y, "pin_h_mm": a.pin_h, "glass_mm": a.glass_mm, "glass_n": a.glass_n, "leap_year": leap,
        "mark_dates": list(MARK_DATES),
    }
    with open(os.path.join(out_dir, "index.json"), "w", encoding="utf-8") as f:
        json.dump({"config": config, **stats}, f, ensure_ascii=False, indent=1)

    print(f"files: {stats['file_count']}")
    print(f"total: {total / 1000:.1f} kB ({total} bytes)")
    print(f"min/mean/max: {stats['min_bytes']} / {stats['mean_bytes']:.1f} / {stats['max_bytes']} bytes")
    print(f"elapsed: {elapsed:.1f} s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
