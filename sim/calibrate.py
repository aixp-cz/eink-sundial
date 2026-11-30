"""H3: recover panel orientation (facing_az, tilt, roll) from shadow-tip observations.
CLI: python sim/calibrate.py --obs "2026-06-21T10:00:00+02:00,412,201" --obs "..." --pin-x 400 --pin-y 120 --pin-h 20
"""
import sys, os, argparse, datetime as dt
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from geom import *
from scipy.optimize import least_squares

def _resid(p, S, A, X, Y, pin):
    x, y, v = shadow_px(S, A, p[0], p[1], p[2], pin[0], pin[1], pin[2])
    r = np.concatenate([x - X, y - Y])
    # shadow invalid (sun behind panel) -> large penalty rather than nan
    r = np.where(np.isfinite(r), r, 1e4)
    return np.where(np.concatenate([v, v]), r, 1e4 + np.abs(np.nan_to_num(r)))

_grid = [(f, t, 0.0) for f in range(0, 360, 30) for t in range(0, 91, 15)]

def solve(S, A, X, Y, pin, nbest=6, return_all=False):
    """Multi-start LSQ. Cost is evaluated at all grid starts (f 0..330/30, tilt 0..90/15, roll 0), the nbest are refined with least_squares."""
    costs = [(np.sum(_resid(g, S, A, X, Y, pin)**2), g) for g in _grid]
    costs.sort(key=lambda c: c[0])
    sols = []
    for c, g in costs[:nbest]:
        r = least_squares(_resid, g, args=(S, A, X, Y, pin), bounds=([-720, 0, -180], [720, 90, 180]), x_scale=[10, 10, 10], method='trf')
        sols.append((float(np.sum(r.fun**2)), r.x))
    sols.sort(key=lambda s_: s_[0])
    best = sols[0]
    f, t, ro = best[1]
    out = dict(facing_az=float(f % 360), tilt=float(t), roll=float(ro), rms_px=float(np.sqrt(best[0]/len(X)/2)))
    if return_all: out['all'] = [(float(np.sqrt(c/len(X)/2)), list(map(float, p))) for c, p in sols]
    return out

def calibrate(obs, pin):
    """obs: list of (aware datetime, x, y)"""
    ts = np.array([to_ts(o[0]) for o in obs]); X = np.array([o[1] for o in obs], float); Y = np.array([o[2] for o in obs], float)
    S, A = sun_vec(ts)
    return solve(S, A, X, Y, pin, return_all=True)

def montecarlo(ntr=200, seed=1):
    rng = np.random.default_rng(seed)
    pin = (400, 120, 20)
    d = dt.date(2026, 6, 21)
    # fast sun for the day
    mins = np.arange(0, 1440)
    day_ts = local_ts(d, mins)
    DS, DA = sun_vec_fast(day_ts)
    eval_ok = (DA > 10)
    eval_min = mins[eval_ok & (mins >= 10*60) & (mins % 10 == 0)]       # evaluate 10:00 .. sunset in 10-min steps
    cases = {"K=2 spacing 1h": (2, [10, 11]), "K=3 spacing 1h (span 2h)": (3, [10, 11, 12]), "K=5 spacing 1h (span 4h)": (5, [10, 11, 12, 13, 14]),
             "K=3 spacing 15min (span 30min)": (3, [10, 10.25, 10.5]), "K=3 spacing 3h (span 6h)": (3, [10, 13, 16])}
    res = {}
    for name, (K, hrs) in cases.items():
        tt = np.array([h*60 for h in hrs])
        t_true = local_ts(d, tt)
        S_true, A_true = sun_vec_fast(t_true)
        errs = []; rms = []; sols = []; nnan = 0
        for _ in range(ntr):
            f = rng.uniform(0, 360); t = rng.uniform(0, 30); ro = rng.uniform(-10, 10)
            x, y, v = shadow_px(S_true, A_true, f, t, ro, *pin)
            if not v.all():
                continue
            Xo = x + rng.normal(0, 5, K); Yo = y + rng.normal(0, 5, K)
            t_rec = t_true + rng.normal(0, 20, K)          # recorded time = true + noise
            S_rec, A_rec = sun_vec_fast(t_rec)
            sol = solve(S_rec, A_rec, Xo, Yo, pin)
            rms.append(sol['rms_px'])
            # truth for evaluation times
            Se, Ae = DS[eval_min], DA[eval_min]
            xt, yt, vt = shadow_px(Se, Ae, f, t, ro, *pin)
            on = vt & (xt >= 0) & (xt <= 800) & (yt >= 0) & (yt <= 446)
            # calibrated dial polyline on 1-min grid
            xc, yc, vc = shadow_px(DS[eval_ok], DA[eval_ok], sol['facing_az'], sol['tilt'], sol['roll'], *pin)
            um = mins[eval_ok].astype(float)
            Q = np.stack([xc, yc], 1); segv = vc[:-1] & vc[1:] & (np.diff(um) == 1)
            if on.sum() == 0: nnan += 1; continue
            P = np.stack([xt[on], yt[on]], 1)
            par, dist = nearest_on_polyline(P, Q, um, segv)
            te = np.abs(par - eval_min[on])*60
            if np.isnan(te).all(): nnan += 1; continue
            errs.append(float(np.nanmax(te))); errs.append  # per-trial worst-case
            sols.append((f, t, ro, sol, float(np.nanmean(te))))
        mx = np.array([e for e in errs if np.isfinite(e)]) if errs else np.array([np.nan])
        # errs list holds per-trial max; also keep per-trial mean
        means = np.array([s_[4] for s_ in sols])
        res[name] = dict(n_trials=len(sols), n_nan=nnan,
                         median_s=float(np.median(means)), p95_s=float(np.percentile(means, 95)),
                         median_trialmax_s=float(np.median(mx)), p95_trialmax_s=float(np.percentile(mx, 95)),
                         frac_gt_60s=float((means > 60).mean()),
                         median_fit_rms_px=float(np.median(rms)), p95_fit_rms_px=float(np.percentile(rms, 95)),
                         median_abs_err_facing_deg=float(np.median([abs((s_[3]['facing_az']-s_[0]+180) % 360-180) for s_ in sols])),
                         median_abs_err_tilt_deg=float(np.median([abs(s_[3]['tilt']-s_[1]) for s_ in sols])))
    return dict(cases=res, note=("metric median_s/p95_s: per-trial MEAN |time-reading error| over 10:00..sunset (alt>10, true tip on panel) on 21 Jun, taken across trials; "
                "*_trialmax: per-trial worst error. Obs: 5 px (x,y) noise, 20 s time noise, pin (400,120) h=20 mm, true tilt 0-30, facing 0-360, roll +-10. "
                "Multi-start: cost evaluated on the 12x7 grid, best 6 starts refined. "
                "Degeneracy: for tilt near 0, facing_az and roll are not separately identifiable (both rotate the panel in-plane), so individual angles can be wrong while the dial is right."))

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--obs", action="append", required=True, help='"ISO-datetime,x,y"')
    ap.add_argument("--pin-x", type=float, required=True); ap.add_argument("--pin-y", type=float, required=True); ap.add_argument("--pin-h", type=float, required=True)
    a = ap.parse_args()
    obs = []
    for o in a.obs:
        t, x, y = o.rsplit(",", 2); obs.append((dt.datetime.fromisoformat(t), float(x), float(y)))
    r = calibrate(obs, (a.pin_x, a.pin_y, a.pin_h))
    print(f"best: facing_az={r['facing_az']:.2f} tilt={r['tilt']:.2f} roll={r['roll']:.2f} rms={r['rms_px']:.2f}px")
    print("refined starts (rms px, [f,t,roll]) - ambiguity shows as several near-equal rms with different params:")
    for rms, p in r['all']: print(f"  {rms:7.2f}  f={p[0]%360:7.2f} t={p[1]:6.2f} roll={p[2]:7.2f}")
    if len(obs) < 2: print("WARNING: under-determined")

if __name__ == "__main__":
    main()
