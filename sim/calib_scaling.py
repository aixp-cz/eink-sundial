"""Can calibration absorb mounting errors?  python sim/calib_scaling.py"""
import sys, os, json, datetime as dt
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from geom import *
from scipy.optimize import least_squares
from scipy.spatial.transform import Rotation as Rot

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "out", "experiments", "calib_scaling.json")
n0, r0, u0 = basis(180, 0, 0)
PX, PY, H = 400, 360, 15.0
NT = 200
MINS = np.arange(1440)
DATES = {"2026-06-21": dt.date(2026, 6, 21), "2026-07-21": dt.date(2026, 7, 21), "2026-12-18": dt.date(2026, 12, 18)}
DAY = {}
for k, d in DATES.items():
    S, A = sun_vec_fast(local_ts(d, MINS)); DAY[k] = (S, A)
EVM = np.arange(480, 1081, 5)

def tips(Rm, h, dx, dy, S, A):
    return shadow_basis(S, A, Rm @ n0, Rm @ r0, Rm @ u0, PX, PY, h, pin_dx=dx, pin_dy=dy)

def rz(deg): return Rot.from_euler('z', deg, degrees=True).as_matrix()
def rx(deg): return Rot.from_euler('x', deg, degrees=True).as_matrix()
def ry(deg): return Rot.from_euler('y', deg, degrees=True).as_matrix()

def true_device(rng):
    R = rz(rng.normal(0, 5)) @ rx(rng.normal(0, 2)) @ ry(rng.normal(0, 2)) @ rz(rng.normal(0, 2))   # facing, tilt (2 axes), roll
    return dict(R=R, h=H + rng.normal(0, 0.7), dx=rng.normal(0, 1)/PITCH, dy=rng.normal(0, 1)/PITCH)

def model_dev(p, full):
    R = Rot.from_rotvec(p[:3]).as_matrix()
    return dict(R=R, h=H + (p[3] if full else 0), dx=p[4] if full else 0, dy=p[5] if full else 0)

def fit(S, A, X, Y, full):
    def res(p):
        m = model_dev(p, full); x, y, v = tips(m['R'], m['h'], m['dx'], m['dy'], S, A)
        r = np.concatenate([x - X, y - Y]); return np.where(np.isfinite(r), r, 1e4)
    p0 = np.zeros(6 if full else 3)
    xs = np.array([0.05, 0.05, 0.05, 1, 5, 5.0])[:len(p0)]
    return least_squares(res, p0, x_scale=xs).x

def evalerr(truth, mdl, key):
    S, A = DAY[key]
    xt, yt, vt = tips(truth['R'], truth['h'], truth['dx'], truth['dy'], S[EVM], A[EVM])
    on = vt & (xt >= 0) & (xt <= 800) & (yt >= 0) & (yt <= 446)
    if on.sum() < 3: return np.nan
    ok = A > 3
    xc, yc, vc = tips(mdl['R'], mdl['h'], mdl['dx'], mdl['dy'], S, A)
    Q = np.stack([xc, yc], 1); segv = (vc & ok)[:-1] & (vc & ok)[1:]
    par, _ = nearest_on_polyline(np.stack([xt[on], yt[on]], 1), Q, MINS.astype(float), segv)
    return float(np.nanmean(np.abs(par - EVM[on])*60))

def stat(v):
    v = np.array([x for x in v if np.isfinite(x)]); return dict(median=float(np.median(v)), p95=float(np.percentile(v, 95)), n=len(v))

def main():
    rng = np.random.default_rng(7)
    devs = [true_device(rng) for _ in range(NT)]
    nom = dict(R=np.eye(3), h=H, dx=0, dy=0)
    res = {}
    res['A_uncalibrated'] = {k: stat([evalerr(t, nom, k) for t in devs]) for k in DATES}
    for model, full, Ks in (("B", False, (3, 5, 8)), ("C", True, (5, 8))):
        for K in Ks:
            for st in (20, 0):
                for sp in (0.5, 1, 2, 5):
                    r2 = np.random.default_rng(1000 + K)
                    ts = local_ts(DATES["2026-06-21"], np.linspace(540, 1020, K))
                    St, At = sun_vec_fast(ts)
                    errs = {k: [] for k in (DATES if K == 8 else ["2026-06-21"])}
                    pe = []
                    for t in devs:
                        x, y, v = tips(t['R'], t['h'], t['dx'], t['dy'], St, At)
                        Xo = x + r2.normal(0, sp, K); Yo = y + r2.normal(0, sp, K)
                        Sr, Ar = sun_vec_fast(ts + r2.normal(0, st, K))
                        p = fit(Sr, Ar, Xo, Yo, full); m = model_dev(p, full)
                        for k in errs: errs[k].append(evalerr(t, m, k))
                        if full: pe.append([abs(p[3]-(t['h']-H)), abs(p[4]-t['dx'])*PITCH, abs(p[5]-t['dy'])*PITCH])
                    e = {k: stat(v) for k, v in errs.items()}
                    if full: e['median_param_err_h_mm_dx_mm_dy_mm'] = list(map(float, np.median(pe, 0)))
                    res[f"{model} K={K} sigma_px={sp} sigma_t={st}"] = e
    json.dump(res, open(OUT, "w"), indent=1)
    a = res['A_uncalibrated']['2026-06-21']; print(f"A uncalibrated (Jun/Jul/Dec): " + " ".join(f"{res['A_uncalibrated'][k]['median']:.0f}/{res['A_uncalibrated'][k]['p95']:.0f}" for k in DATES))
    print("model K sig_px sig_t | June med/p95 s" + " | K=8: Jul, Dec med/p95")
    for k, v in res.items():
        if k.startswith('A'): continue
        j = v["2026-06-21"]; s = f"{k:34s} {j['median']:7.0f}/{j['p95']:7.0f}"
        if "2026-07-21" in v: s += f" | Jul {v['2026-07-21']['median']:6.0f}/{v['2026-07-21']['p95']:6.0f} Dec {v['2026-12-18']['median']:6.0f}/{v['2026-12-18']['p95']:6.0f}"
        if 'median_param_err_h_mm_dx_mm_dy_mm' in v: s += " paramerr(h,dx,dy mm)=" + ",".join(f"{q:.2f}" for q in v['median_param_err_h_mm_dx_mm_dy_mm'])
        print(s)

SEAS = {"2026-03-20": dt.date(2026,3,20), "2026-06-21": dt.date(2026,6,21), "2026-09-23": dt.date(2026,9,23), "2026-12-18": dt.date(2026,12,18)}
for _k, _d in SEAS.items():
    if _k not in DAY: DAY[_k] = sun_vec_fast(local_ts(_d, MINS))
ALL5 = np.arange(0, 1440, 5)

def evalerr2(truth, mdl, key):
    S, A = DAY[key]
    xt, yt, vt = tips(truth['R'], truth['h'], truth['dx'], truth['dy'], S[ALL5], A[ALL5])
    on = vt & (xt >= 0) & (xt <= 800) & (yt >= 0) & (yt <= 446) & (A[ALL5] > 10)
    if on.sum() < 3: return np.nan
    ok = A > 3
    xc, yc, vc = tips(mdl['R'], mdl['h'], mdl['dx'], mdl['dy'], S, A)
    Q = np.stack([xc, yc], 1); segv = (vc & ok)[:-1] & (vc & ok)[1:]
    par, _ = nearest_on_polyline(np.stack([xt[on], yt[on]], 1), Q, MINS.astype(float), segv)
    return float(np.nanmean(np.abs(par - ALL5[on])*60))

def read_day(t, key, K, sp, r2):
    S, A = DAY[key]
    x, y, v = tips(t['R'], t['h'], t['dx'], t['dy'], S, A)
    on = np.where(v & (x >= 0) & (x <= 800) & (y >= 0) & (y <= 446) & (A > 10))[0]
    if len(on) < K: return None
    idx = np.round(np.linspace(on[0], on[-1], K)).astype(int)
    idx = np.array([on[np.argmin(np.abs(on - i))] for i in idx])
    ts = local_ts(SEAS[key], idx)
    Xo = x[idx] + r2.normal(0, sp, K); Yo = y[idx] + r2.normal(0, sp, K)
    Sr, Ar = sun_vec_fast(ts + r2.normal(0, 20, K))
    return Sr, Ar, Xo, Yo

def seasons():
    rng = np.random.default_rng(7)
    devs = [true_device(rng) for _ in range(NT)]
    nom = dict(R=np.eye(3), h=H, dx=0, dy=0)
    res = {"A_uncalibrated": {k: stat([evalerr2(t, nom, k) for t in devs]) for k in SEAS}}
    sets = {"18Dec": ["2026-12-18"], "21Jun": ["2026-06-21"], "21Jun+18Dec": ["2026-06-21", "2026-12-18"], "20Mar": ["2026-03-20"]}
    for model, full in (("B", False), ("C", True)):
        for sname, keys in sets.items():
            for sp in (0.5, 1, 2):
                r2 = np.random.default_rng(55)
                errs = {k: [] for k in SEAS}; nskip = 0
                for t in devs:
                    parts = [read_day(t, k, 8, sp, r2) for k in keys]
                    if any(q is None for q in parts): nskip += 1; continue
                    S_ = np.concatenate([q[0] for q in parts]); A_ = np.concatenate([q[1] for q in parts])
                    X_ = np.concatenate([q[2] for q in parts]); Y_ = np.concatenate([q[3] for q in parts])
                    m = model_dev(fit(S_, A_, X_, Y_, full), full)
                    for k in SEAS: errs[k].append(evalerr2(t, m, k))
                e = {k: stat(v) for k, v in errs.items()}; e['n_skipped_trials'] = nskip
                res[f"{model} cal={sname} sigma_px={sp}"] = e
    json.dump(res, open(OUT.replace("calib_scaling", "calib_seasons"), "w"), indent=1)
    print("A uncal:", " ".join(f"{k[5:]}:{v['median']:.0f}/{v['p95']:.0f}" for k, v in res["A_uncalibrated"].items()))
    print("cell".ljust(34), " ".join(k[5:].rjust(11) for k in SEAS), " (median/p95 s)")
    for k, v in res.items():
        if k.startswith("A_"): continue
        print(k.ljust(34), " ".join(f"{v[d]['median']:5.0f}/{v[d]['p95']:5.0f}".rjust(11) for d in SEAS), "skipped", v['n_skipped_trials'])

if "--seasons" in sys.argv: seasons()
else: main()
