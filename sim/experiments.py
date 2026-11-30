"""Experiments H1/H2/H4/sensitivity/H3 for the e-ink sundial. Run: python sim/experiments.py [h2 h1 sens h4 h3]"""
import sys, os, json, time, datetime as dt
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from geom import *
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "out", "experiments")
R = {}
D0 = dt.date(2026, 1, 1)
def day(i): return D0 + dt.timedelta(days=int(i))
DST0, DST1 = dt.date(2026, 3, 29), dt.date(2026, 10, 25)   # DST for DST0 <= d < DST1
def in_dst(d): return DST0 <= d < DST1


# ---------------- H2 ----------------
def h2():
    days = [day(i) for i in range(365)]
    mins = np.arange(0, 481)           # 1-min grid from 10:00 UTC for 8 h
    TS = np.array([[to_ts(dt.datetime(d.year, d.month, d.day, 10, tzinfo=dt.timezone.utc)) + 60*m for m in mins] for d in days])
    alt, az = sun_altaz(TS.ravel())
    az = az.reshape(TS.shape)
    noon = []
    for i in range(365):
        a = az[i]; k = np.where((a[:-1] < 180) & (a[1:] >= 180))[0][0]
        f = (180 - a[k])/(a[k+1]-a[k])
        noon.append(600 + mins[k] + f)       # minutes since 00:00 UTC of solar noon
    noon = np.array(noon)
    err_std = noon + 60 - 720                       # civil CET - apparent (min) (apparent = 12:00 at solar noon)
    dst = np.array([in_dst(d) for d in days])
    err_civil = err_std + 60*dst
    err_eot = err_std + 4*(LON-15)                  # longitude corrected: only EoT left
    def stats(e):
        i1, i2 = int(np.argmin(e)), int(np.argmax(e))
        return dict(min=float(e.min()), min_date=str(days[i1]), max=float(e.max()), max_date=str(days[i2]),
                    mean_abs=float(np.abs(e).mean()), max_abs=float(np.abs(e).max()))
    R['H2'] = dict(
        civil_with_DST_min=stats(err_civil), civil_without_DST_min=stats(err_std),
        eot_only_longitude_corrected_min=stats(err_eot),
        days_eot_only_within_1min=int((np.abs(err_eot) <= 1).sum()), days_eot_only_within_5min=int((np.abs(err_eot) <= 5).sum()),
        days_uncorrected_noDST_within_1min=int((np.abs(err_std) <= 1).sum()),
        days_uncorrected_noDST_within_5min=int((np.abs(err_std) <= 5).sum()),
        days_uncorrected_withDST_within_5min=int((np.abs(err_civil) <= 5).sum()),
        note="error = civil - apparent solar time at solar noon (az crossing 180 from astropy), minutes")


# ---------------- per-day flat-panel curves ----------------
MIN = np.arange(0, 1440)
def day_tips(d, orient=(180, 0, 0), pin=(400, 120, 20), minutes=MIN):
    ts = local_ts(d, minutes)
    s, alt = sun_vec_fast(ts)
    x, y, v = shadow_px(s, alt, *orient, pin[0], pin[1], pin[2])
    return ts, x, y, v, alt

def curve_for(d, thr=10.0, orient=(180, 0, 0), pin=(400, 120, 20)):
    ts, x, y, v, alt = day_tips(d, orient, pin)
    ok = v & (alt > thr)
    return np.stack([x, y], 1), MIN.astype(float), ok[:-1] & ok[1:]

def h1():
    OBS_MIN = np.arange(0, 1440, 10)
    recs = []
    for i in range(0, 365, 5):
        D = day(i)
        Q, u, segv = curve_for(D)
        for k in range(30):
            d2 = day(i+k)
            ts, x, y, v, alt = day_tips(d2, minutes=OBS_MIN)
            ok = v & (alt > 10)
            if not ok.any(): continue
            P = np.stack([x[ok], y[ok]], 1)
            par, dist = nearest_on_polyline(P, Q, u, segv)
            terr = (par - OBS_MIN[ok])*60.0
            recs.append((i, k, np.nanmax(np.abs(terr)), np.nanmean(np.abs(terr)), np.nanmax(dist*PITCH), np.nanmean(dist*PITCH), in_dst(D) != in_dst(d2)))
    table = {}
    for N in (1, 2, 3, 7, 14, 30):
        for label, filt in (("all", lambda r: True), ("excl_DST_switch", lambda r: not r[6])):
            sel = [r for r in recs if r[1] < N and filt(r)]
            table[f"N={N},{label}"] = dict(
                max_time_err_s=float(max(r[2] for r in sel)), mean_time_err_s=float(np.mean([r[3] for r in sel])),
                max_offset_mm=float(max(r[4] for r in sel)), mean_offset_mm=float(np.mean([r[5] for r in sel])), n_pairs=len(sel))
    R['H1'] = dict(table=table, note="flat f=180,h=20, alt>10; stale curve = day D (1-min polyline) vs true tips on day D+k (10-min samples), D every 5th day; "
                   "excl_DST_switch drops pairs straddling the DST change (those add 3600 s by construction); k=0 gives ~0")


# ---------------- sensitivity ----------------
def rot(axis, deg):
    a = np.radians(deg); c, s_ = np.cos(a), np.sin(a)
    if axis == 'x': return np.array([[1, 0, 0], [0, c, -s_], [0, s_, c]])
    if axis == 'y': return np.array([[c, 0, s_], [0, 1, 0], [-s_, 0, c]])
    return np.array([[c, -s_, 0], [s_, c, 0], [0, 0, 1]])

def sens():
    n0, r0, u0 = basis(180, 0, 0)
    P0 = (400, 120, 20)
    cases = {
        "facing_az +1deg (rot about vertical)": dict(R=rot('z', 1)),
        "tilt 1deg toward south": dict(R=rot('x', 1)),
        "tilt 1deg toward east": dict(R=rot('y', 1)),
        "pin height +1 mm": dict(h=21),
        "pin base +1 mm in x (4.9 px)": dict(dx=1/PITCH),
        "pin base +1 mm in y (4.9 px)": dict(dy=1/PITCH),
    }
    out = {}
    for dname, d in (("2026-03-20", dt.date(2026, 3, 20)), ("2026-06-21", dt.date(2026, 6, 21)), ("2026-12-21", dt.date(2026, 12, 21))):
        Q, u, segv = curve_for(d)
        obsm = np.arange(0, 1440, 5)
        s, alt = sun_vec_fast(local_ts(d, obsm))
        sel = alt > 10
        s = s[sel]; alt_s = alt[sel]; om = obsm[sel]
        for name, c in cases.items():
            Rm = c.get('R', np.eye(3))
            x, y, v = shadow_basis(s, alt_s, Rm @ n0, Rm @ r0, Rm @ u0, P0[0], P0[1], c.get('h', 20), pin_dx=c.get('dx', 0), pin_dy=c.get('dy', 0))
            par, dist = nearest_on_polyline(np.stack([x, y], 1), Q, u, segv)
            te = np.abs(par - om)*60
            out.setdefault(name, {})[dname] = dict(max_s=float(np.nanmax(te)), mean_s=float(np.nanmean(te)),
                                                   max_offset_mm=float(np.nanmax(dist)*PITCH))
    R['sensitivity'] = out


# ---------------- H4 ----------------
def h4():
    days = np.arange(0, 365, 3)
    mins = np.arange(0, 1440, 10)
    TS = np.concatenate([local_ts(day(i), mins) for i in days])
    mon = np.concatenate([[day(i).month]*len(mins) for i in days])
    s, alt = sun_vec_fast(TS)
    up = alt > 5
    s, alt, mon = s[up], alt[up], mon[up]
    def run(orient, hs, pys):
        rows = []; monthly = {}
        for h in hs:
            for py in pys:
                x, y, v = shadow_px(s, alt, *orient, 400, py, h)
                ins = v & (x >= 0) & (x <= 800) & (y >= 0) & (y <= 446)
                rows.append((float(ins.mean()), h, py)); monthly[(h, py)] = [float(ins[mon == m].mean()) for m in range(1, 13)]
        rows.sort(reverse=True)
        best = rows[0]
        d = dict(top5=[dict(frac=r[0], h_mm=r[1], pin_y=r[2]) for r in rows[:5]],
                 all=[dict(frac=r[0], h_mm=r[1], pin_y=r[2]) for r in rows],
                 monthly_best=dict(h_mm=best[1], pin_y=best[2], by_month=monthly[(best[1], best[2])]))
        h20 = [r for r in rows if r[1] == 20][0]
        d['monthly_h20'] = dict(h_mm=20, pin_y=h20[2], frac=h20[0], by_month=monthly[(20, h20[2])])
        return d
    hs = [5, 8, 10, 15, 20, 30, 40]
    R['H4_flat_south'] = run((180, 0, 0), hs, [40, 120, 240, 360, 440])
    R['H4_vertical_south'] = run((180, 90, 0), hs, [20, 60, 120, 240])
    R['H4_note'] = ("fraction of samples with alt>5deg (every 10 min, every 3rd day of 2026, civil clock; denominator = ALL such samples incl. sun behind a vertical panel) "
                    "whose shadow tip is valid (s.n>0.035) and inside x 0..800, y 0..446")


def show():
    r = R
    if 'H2' in r:
        h = r['H2']; print("\n== H2 static dial error (civil - apparent), minutes ==")
        for k in ('civil_with_DST_min', 'civil_without_DST_min', 'eot_only_longitude_corrected_min'):
            v = h[k]; print(f"  {k:36s} min {v['min']:+7.2f} ({v['min_date']})  max {v['max']:+7.2f} ({v['max_date']})  mean|e| {v['mean_abs']:.2f}")
        print("  days within 1 min / 5 min (EoT-only):", h['days_eot_only_within_1min'], h['days_eot_only_within_5min'],
              "| uncorrected noDST 1/5:", h['days_uncorrected_noDST_within_1min'], h['days_uncorrected_noDST_within_5min'], "| with DST 5:", h['days_uncorrected_withDST_within_5min'])
    if 'H1' in r:
        print("\n== H1 stale dial ==")
        for k, v in r['H1']['table'].items():
            print(f"  {k:28s} maxT {v['max_time_err_s']:8.1f}s meanT {v['mean_time_err_s']:7.1f}s maxOff {v['max_offset_mm']:6.2f}mm meanOff {v['mean_offset_mm']:5.2f}mm n={v['n_pairs']}")
    if 'sensitivity' in r:
        print("\n== Sensitivity (max/mean time err s ; max offset mm) ==")
        for k, v in r['sensitivity'].items():
            print("  " + k.ljust(40) + " | ".join(f"{d[5:]}: {x['max_s']:.0f}/{x['mean_s']:.0f}s {x['max_offset_mm']:.2f}mm" for d, x in v.items()))
    for key in ('H4_flat_south', 'H4_vertical_south'):
        if key in r:
            print(f"\n== {key} top5 ==")
            for x in r[key]['top5']: print(f"  h={x['h_mm']:>2} pin_y={x['pin_y']:>3} frac={x['frac']:.3f}")
            for nm in ('monthly_best', 'monthly_h20'):
                m = r[key][nm]; print(f"  {nm} h={m['h_mm']} pin_y={m['pin_y']}: " + " ".join(f"{v:.2f}" for v in m['by_month']))
    if 'H3' in r:
        print("\n== H3 calibration MC (time-reading error s over rest of day, on-panel true tips) ==")
        for k, v in r['H3']['cases'].items():
            print(f"  {k:34s} median {v['median_s']:7.1f}  p95 {v['p95_s']:8.1f}  (trials {v['n_trials']}, fail/offpanel {v['n_nan']}, "
                  f"median fit resid px {v['median_fit_rms_px']:.1f}, frac >60s {v['frac_gt_60s']:.2f})")


if __name__ == "__main__":
    which = sys.argv[1:] or ["h2", "h1", "sens", "h4", "h3"]
    rf = os.path.join(OUT, "results.json")
    if os.path.exists(rf): R.update(json.load(open(rf)))
    for w in which:
        t = time.time()
        if w == "h3":
            import calibrate; R['H3'] = calibrate.montecarlo()
        else:
            {"h2": h2, "h1": h1, "sens": sens, "h4": h4}[w]()
        print(f"[{w}] {time.time()-t:.1f}s")
        json.dump(R, open(rf, "w"), indent=1)
    show()
