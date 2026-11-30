"""What-if: cost of ignoring the cover glass, and whether a taller pin ("effective height") compensates.

Dial drawn for glass 0 (pin height h); real device has glass g. Uses the project's own sundial package.
Usage: .venv/Scripts/python tools/glass_effect.py
"""
from __future__ import annotations

import datetime as dt
import json
import os
import sys

import numpy as np

_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)
from zoneinfo import ZoneInfo  # noqa: E402

from sundial.geometry import Display, shadow_tip_px  # noqa: E402
from sundial.solar import refraction_deg, sun_position  # noqa: E402

LAT, LON, TZ = 50.0755, 14.4378, ZoneInfo("Europe/Prague")
DATES = [dt.date(2026, 3, 20), dt.date(2026, 6, 21), dt.date(2026, 12, 21)]
HEIGHTS = [10.0, 15.0, 20.0]
GLASSES = [0.5, 1.0, 2.0]
N = 1.5
PX, PY, PITCH = 400.0, 360.0, 0.204
W, PLOT_H = 800, 446
STEP_MM = 0.01


def sun_day(date):
    """Per-minute (az, apparent alt) over the local day (stepping in UTC)."""
    start = dt.datetime(date.year, date.month, date.day, tzinfo=TZ).astimezone(dt.timezone.utc)
    out = []
    k = 0
    while True:
        t = (start + dt.timedelta(minutes=k)).astimezone(TZ)
        if t.date() != date:
            break
        az, alt = sun_position(t, LAT, LON)
        out.append((az, alt + refraction_deg(alt)))
        k += 1
    return out


def disp(h, g=0.0):
    return Display(pin_x=PX, pin_y=PY, pin_h_mm=h, glass_mm=g, glass_n=N)


def tips(sun, d):
    return [shadow_tip_px(d, az, alt) if alt > 0 else None for az, alt in sun]


def nearest_time(curve, q):
    """Time (minutes) of the point on the polyline (consecutive valid samples) nearest to q."""
    best, best_t = 1e300, None
    for i in range(len(curve) - 1):
        a, b = curve[i], curve[i + 1]
        if a is None or b is None:
            continue
        ab = (b[0] - a[0], b[1] - a[1])
        L2 = ab[0] ** 2 + ab[1] ** 2
        u = 0.0 if L2 < 1e-18 else max(0.0, min(1.0, ((q[0] - a[0]) * ab[0] + (q[1] - a[1]) * ab[1]) / L2))
        dx, dy = a[0] + u * ab[0] - q[0], a[1] + u * ab[1] - q[1]
        dd = dx * dx + dy * dy
        if dd < best:
            best, best_t = dd, i + u
    return best_t


def nearest_time_np(arr, idx, q):
    """Vectorised version. arr: (M,2) valid consecutive-run points, idx: their minute indices."""
    a, b = arr[:-1], arr[1:]
    ok = (idx[1:] - idx[:-1]) == 1
    ab = b - a
    L2 = (ab ** 2).sum(1)
    qa = q[None, :] - a
    u = np.where(L2 < 1e-18, 0.0, np.clip((qa * ab).sum(1) / np.where(L2 < 1e-18, 1, L2), 0, 1))
    p = a + u[:, None] * ab
    dd = ((p - q[None, :]) ** 2).sum(1)
    dd = np.where(ok, dd, np.inf)
    j = int(np.argmin(dd))
    return idx[j] + u[j]


def errors(day, h, g, curve_h=None):
    """Return list of (err_seconds, offset_mm) for 10-min samples. Dial drawn glass 0, pin curve_h (default h)."""
    sun = day["sun"]
    drawn = day["drawn"].get(curve_h if curve_h is not None else h)
    if drawn is None:
        drawn = tips(sun, disp(curve_h if curve_h is not None else h))
        day["drawn"][curve_h if curve_h is not None else h] = drawn
    idx = np.array([i for i, t in enumerate(drawn) if t is not None])
    arr = np.array([drawn[i] for i in idx])
    d_true = disp(h, g)
    d_nog = disp(h, 0.0)
    res = []
    for k in range(0, len(sun), 10):
        az, alt = sun[k]
        if alt <= 10.0:
            continue
        tp = shadow_tip_px(d_true, az, alt)
        if tp is None or not (0 <= tp[0] < W and 0 <= tp[1] < PLOT_H):
            continue
        t_est = nearest_time_np(arr, idx, np.array(tp))
        t0 = shadow_tip_px(d_nog, az, alt)
        off = ((tp[0] - t0[0]) ** 2 + (tp[1] - t0[1]) ** 2) ** 0.5 * PITCH
        res.append(((t_est - k) * 60.0, off))
    return res


def main():
    days = {d: {"sun": sun_day(d), "drawn": {}} for d in DATES}
    out = {"setup": {"lat": LAT, "lon": LON, "tz": "Europe/Prague", "pin": [PX, PY], "pitch_mm": PITCH,
                     "glass_n": N, "panel": [W, PLOT_H], "tilt": 0, "facing_az": 180,
                     "sampling": "true tip every 10 min, alt>10 deg and on panel; drawn curve 1-min, polyline nearest point"},
           "table": [], "effective_height": []}
    print(f"{'date':10} {'h':>4} {'g':>4} {'n':>3} {'max|e|s':>8} {'mean|e|s':>9} {'maxoff mm':>9}")
    for date in DATES:
        for h in HEIGHTS:
            for g in GLASSES:
                r = errors(days[date], h, g)
                if not r:
                    continue
                e = [abs(x[0]) for x in r]
                row = {"date": date.isoformat(), "h_mm": h, "glass_mm": g, "n": len(r),
                       "max_abs_err_s": round(max(e), 1), "mean_abs_err_s": round(sum(e) / len(e), 1),
                       "max_offset_mm": round(max(x[1] for x in r), 3)}
                out["table"].append(row)
                print(f"{row['date']:10} {h:4.0f} {g:4.1f} {row['n']:3d} {row['max_abs_err_s']:8.1f} "
                      f"{row['mean_abs_err_s']:9.1f} {row['max_offset_mm']:9.3f}")
    print()
    print(f"{'h':>4} {'g':>4} {'h_eff':>6} {'dh':>5} {'mean s (g, no fix)':>19} {'resid max s':>11} {'resid mean s':>12}")
    for h in HEIGHTS:
        for g in GLASSES:
            def pooled(ch):
                e = []
                for date in DATES:
                    e += [abs(x[0]) for x in errors(days[date], h, g, curve_h=ch)]
                return e
            base = pooled(h)
            best = (1e300, None, None)
            m = int(round(g / STEP_MM))
            for i in range(m + 1):
                ch = round(h + i * STEP_MM, 4)
                e = pooled(ch)
                mean = sum(e) / len(e)
                if mean < best[0]:
                    best = (mean, ch, e)
            mean, ch, e = best
            row = {"h_mm": h, "glass_mm": g, "h_eff_mm": ch, "delta_h_mm": round(ch - h, 3),
                   "delta_over_g": round((ch - h) / g, 3),
                   "mean_abs_err_no_fix_s": round(sum(base) / len(base), 1), "n": len(e),
                   "resid_max_abs_err_s": round(max(e), 1), "resid_mean_abs_err_s": round(mean, 1)}
            out["effective_height"].append(row)
            print(f"{h:4.0f} {g:4.1f} {ch:6.2f} {ch - h:5.2f} {row['mean_abs_err_no_fix_s']:19.1f} "
                  f"{row['resid_max_abs_err_s']:11.1f} {row['resid_mean_abs_err_s']:12.1f}")
    os.makedirs(os.path.join(_ROOT, "out", "experiments"), exist_ok=True)
    with open(os.path.join(_ROOT, "out", "experiments", "glass_effect.json"), "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
