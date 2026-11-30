"""Independent verification of a dial marks JSON.  python sim/check_dial.py out/dial_xxx.json  |  --selftest"""
import sys, os, json, datetime as dt
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from geom import *

STEP = 30; HALF = 15*60 + 60   # search +-16 min on a 30 s grid, linear interpolation inside

def check(doc, verbose=True):
    c = doc["config"]; marks = doc["marks"]
    args = (c["facing_az"], c["tilt"], c.get("roll", 0), c["pin_x"], c["pin_y"], c["pin_h_mm"], c.get("pitch_mm", PITCH))
    mt = np.array([to_ts(dt.datetime.fromisoformat(m["time"])) for m in marks])
    offs = np.arange(-HALF, HALF+1, STEP)
    T = mt[:, None] + offs[None, :]
    s, alt = sun_vec(T.ravel())
    x, y, v = shadow_px(s, alt, *args)
    x = x.reshape(T.shape); y = y.reshape(T.shape); v = v.reshape(T.shape)
    k0 = len(offs)//2
    res = []
    for i, m in enumerate(marks):
        mx, my = m["x"], m["y"]
        ex, ey = x[i, k0], y[i, k0]
        perr = float(np.hypot(mx-ex, my-ey)) if v[i, k0] else float('nan')
        best = (1e18, None)
        for k in range(len(offs)-1):
            if not (v[i, k] and v[i, k+1]): continue
            p0 = np.array([x[i, k], y[i, k]]); d = np.array([x[i, k+1], y[i, k+1]]) - p0
            dd = d @ d
            u_ = 0.0 if dd == 0 else float(np.clip((np.array([mx, my]) - p0) @ d / dd, 0, 1))
            dist = float(np.linalg.norm(p0 + u_*d - [mx, my]))
            if dist < best[0]: best = (dist, offs[k] + u_*STEP)
        terr = best[1]
        res.append(dict(time=m["time"], kind=m.get("kind"), on_panel=bool(m.get("on_panel", True)),
                        px_err=perr, dist_to_path_px=best[0], time_err_s=terr))
    return res

def summarize(res):
    out = {}
    for name, sel in (("all", res), ("on_panel", [r for r in res if r["on_panel"]])):
        pe = np.array([r["px_err"] for r in sel if r["px_err"] == r["px_err"]])
        te = np.array([abs(r["time_err_s"]) for r in sel if r["time_err_s"] is not None])
        out[name] = dict(n=len(sel), n_valid_px=len(pe), n_valid_t=len(te),
                         max_px=float(pe.max()) if len(pe) else None, mean_px=float(pe.mean()) if len(pe) else None,
                         max_t=float(te.max()) if len(te) else None, mean_t=float(te.mean()) if len(te) else None,
                         n_unreachable=len(sel)-len(te))
    return out

def main(path):
    doc = json.load(open(path))
    res = check(doc); S = summarize(res)
    for k, v in S.items():
        print(f"{k:9s} n={v['n']} (no-path/unreachable={v['n_unreachable']})  px err max={v['max_px']} mean={v['mean_px']}  |time err| s max={v['max_t']} mean={v['mean_t']}")
    worst = sorted([r for r in res if r['on_panel'] and r['time_err_s'] is not None], key=lambda r: -abs(r['time_err_s']))[:5]
    for r in worst: print("  worst:", r['time'], r['kind'], f"t_err={r['time_err_s']:.1f}s px_err={r['px_err']:.2f} dist={r['dist_to_path_px']:.2f}")
    bad = [r for r in res if r['on_panel'] and r['time_err_s'] is None]
    ok = S['on_panel']['max_t'] is not None and S['on_panel']['max_t'] < 30 and not bad
    print("PASS" if ok else "FAIL (max on-panel |time error| >= 30 s or unreachable on-panel marks)")
    return 0 if ok else 1

def selftest():
    cfg = dict(lat=LAT, lon=LON, tz="Europe/Prague", date="2026-06-21", width=800, height=480, pitch_mm=0.204,
               facing_az=180, tilt=0, roll=0, pin_x=400, pin_y=120, pin_h_mm=20)
    base = dt.datetime(2026, 6, 21, 0, 0, tzinfo=TZ)
    times = [base + dt.timedelta(minutes=m) for m in range(0, 24*60, 10)]
    ts = np.array([to_ts(t) for t in times])
    s, alt = sun_vec(ts)
    x, y, v = shadow_px(s, alt, 180, 0, 0, 400, 120, 20)
    marks = []
    for t, xi, yi, vi in zip(times, x, y, v):
        if not vi: continue
        on = bool(0 <= xi <= 800 and 0 <= yi <= 446)
        marks.append(dict(time=t.isoformat(), x=float(xi), y=float(yi), kind="tick", on_panel=on))
    doc = dict(config=cfg, marks=marks)
    p = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "out", "experiments", "selftest_marks.json")
    json.dump(doc, open(p, "w"), indent=1)
    print("selftest marks:", len(marks), "->", p)
    return main(p)

if __name__ == "__main__":
    sys.exit(selftest() if len(sys.argv) < 2 or sys.argv[1] == "--selftest" else main(sys.argv[1]))
