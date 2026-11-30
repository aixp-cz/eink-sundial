"""Coverage / resolution of single vs. two-height (tip + bead) gnomon, Prague 2026."""
import datetime as dt, json, math, os, statistics, sys
from dataclasses import replace
from zoneinfo import ZoneInfo
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from sundial.geometry import Display, shadow_tip_at
from sundial.solar import sun_position

LAT, LON = 50.0755, 14.4378
W, PH = 800, 446
BASE = Display(pin_x=400.0, pin_y=360.0)
SINGLES = [5, 8, 10, 15, 20, 30]
PAIRS = [(5, 15), (5, 20), (8, 20), (8, 30), (10, 30)]
MONTHLY = ["5", "20", "5+20", "8+30"]
tz = ZoneInfo("Europe/Prague")


def tip(h, t):
    return shadow_tip_at(replace(BASE, pin_h_mm=h), t, LAT, LON)


def on(p):
    return p is not None and 0 <= p[0] < W and 0 <= p[1] < PH


def speed_s(h, t):
    """seconds per px at time t (central difference over +-30 s)."""
    a = shadow_tip_at(replace(BASE, pin_h_mm=h), t - dt.timedelta(seconds=30), LAT, LON)
    b = shadow_tip_at(replace(BASE, pin_h_mm=h), t + dt.timedelta(seconds=30), LAT, LON)
    if a is None or b is None:
        return None
    v = math.hypot(b[0] - a[0], b[1] - a[1]) / 60.0
    return 1.0 / v if v > 1e-9 else None


def main():
    samples = []
    day = dt.date(2026, 1, 1)
    while day.year == 2026:
        t0 = dt.datetime(day.year, day.month, day.day, tzinfo=tz)
        for k in range(0, 24 * 6):
            t = t0 + dt.timedelta(minutes=10 * k)
            if sun_position(t, LAT, LON)[1] > 5.0:
                samples.append(t)
        day += dt.timedelta(days=3)
    keys = {f"{h}": [h] for h in SINGLES}
    keys.update({f"{a}+{b}": [a, b] for a, b in PAIRS})
    acc = {k: {"cov": {}, "res": {}} for k in keys}
    for t in samples:
        m = t.month
        tips = {h: shadow_tip_at(replace(BASE, pin_h_mm=h), t, LAT, LON) for h in set(sum(keys.values(), []))}
        for k, hs in keys.items():
            avail = [h for h in hs if on(tips[h])]
            acc[k]["cov"].setdefault(m, []).append(1 if avail else 0)
            if avail:
                s = speed_s(max(avail), t)
                if s is not None:
                    acc[k]["res"].setdefault(m, []).append(s)
    out = {"samples": len(samples), "overall": {}, "monthly": {}}
    for k in keys:
        cov = [x for v in acc[k]["cov"].values() for x in v]
        res = [x for v in acc[k]["res"].values() for x in v]
        out["overall"][k] = {"coverage": round(sum(cov) / len(cov), 4), "median_s_per_px": round(statistics.median(res), 1)}
        if k in MONTHLY:
            out["monthly"][k] = {str(m): {"coverage": round(sum(acc[k]["cov"][m]) / len(acc[k]["cov"][m]), 3),
                                          "median_s_per_px": round(statistics.median(acc[k]["res"][m]), 1) if acc[k]["res"].get(m) else None}
                                 for m in range(1, 13)}
    print(f"samples {len(samples)}\n{'config':8s} coverage  s/px")
    for k, v in out["overall"].items():
        print(f"{k:8s} {v['coverage']*100:6.1f}%  {v['median_s_per_px']:6.1f}")
    for k, mm in out["monthly"].items():
        print(f"monthly {k}: " + " ".join(f"{m}:{v['coverage']*100:.0f}%/{v['median_s_per_px'] if v['median_s_per_px'] is not None else '-'}" for m, v in mm.items()))
    os.makedirs("out/experiments", exist_ok=True)
    json.dump(out, open("out/experiments/two_heights.json", "w"), indent=1)


main()
