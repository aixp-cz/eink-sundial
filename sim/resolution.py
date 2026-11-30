"""Time-reading resolution limits: tip speed and penumbra blur. Writes out/experiments/resolution.json"""
import sys, os, json, warnings, datetime as dt
warnings.filterwarnings("ignore")
sys.path.insert(0, os.path.dirname(__file__))
import numpy as np
import geom
from geom import PITCH

PX0, PY0 = 400, 360
R = 0.533 / 2          # solar angular radius, deg
FA, TILT, ROLL = 180, 0, 0
DATES = {"20 Mar": dt.date(2026, 3, 20), "21 Jun": dt.date(2026, 6, 21), "21 Dec": dt.date(2026, 12, 21)}

def tip_mm(ts, h, s=None):
    if s is None:
        s, alt = geom.sun_vec(ts)
    else:
        alt = np.degrees(np.arcsin(s[..., 2]))
    x, y, v = geom.shadow_px(s, alt, FA, TILT, ROLL, PX0, PY0, h)
    return np.stack([x, y], -1) * PITCH, np.stack([x, y], -1), v, alt

def stats(a):
    a = np.asarray(a, float)
    return {"min": float(a.min()), "median": float(np.median(a)), "max": float(a.max())} if len(a) else None

rows, summary = [], {}
for h in (10, 15, 20):
    for dn, d in DATES.items():
        ls = []
        for hr in range(0, 24):
            ts = geom.local_ts(d, [hr*60.0])[0]
            s0, alt0 = geom.sun_vec(np.array([ts - 30, ts, ts + 30]))
            alt = alt0[1]
            if alt <= 10: continue
            p, px, valid, _ = tip_mm(None, h, s0[1])
            if not (0 <= px[0] <= 800 and 0 <= px[1] <= 446): continue
            pa = tip_mm(None, h, s0[0])[0]; pb = tip_mm(None, h, s0[2])[0]
            v = np.linalg.norm(pb - pa) / 1.0                   # mm/min (60 s span)
            tang = s0[2] - s0[0]; tang -= (tang @ s0[1]) * s0[1]; tang /= np.linalg.norm(tang)
            r = np.radians(R)
            sp = s0[1] * np.cos(r) + tang * np.sin(r); sm = s0[1] * np.cos(r) - tang * np.sin(r)
            blur_mm_dir = np.linalg.norm(tip_mm(None, h, sp)[0] - tip_mm(None, h, sm)[0])
            slant = h / np.sin(np.radians(alt))
            pen_mm = slant * 0.0093
            row = dict(h=h, date=dn, hour=hr, alt=float(alt), px=[float(px[0]), float(px[1])],
                       v_mm_min=float(v), v_px_min=float(v / PITCH),
                       penumbra_mm_simple=float(pen_mm), penumbra_px_simple=float(pen_mm / PITCH),
                       blur_mm_alongmotion=float(blur_mm_dir), blur_px_alongmotion=float(blur_mm_dir / PITCH),
                       blur_time_s_directional=float(blur_mm_dir / v * 60),
                       blur_time_s_simple=float(pen_mm / v * 60),
                       pixel_limited_s=float(PITCH / v * 60))
            rows.append(row); ls.append(row)
        keys = ["v_mm_min", "v_px_min", "penumbra_mm_simple", "penumbra_px_simple", "blur_mm_alongmotion",
                "blur_time_s_directional", "blur_time_s_simple", "pixel_limited_s"]
        summary[f"h{h}|{dn}"] = {"n_hours": len(ls), "hours": [r["hour"] for r in ls],
                                 **{k: stats([r[k] for r in ls]) for k in keys}}

# reference time for sun to move own diameter
ref = {}
for dn, d in DATES.items():
    ts = geom.local_ts(d, [720.0])[0]
    s, al = geom.sun_vec(np.array([ts - 30, ts + 30]))
    ang = np.degrees(np.arccos(np.clip(s[0] @ s[1], -1, 1)))  # deg per min
    ref[dn] = {"sun_deg_per_min_noon": float(ang), "diameter_time_s": float(0.533 / ang * 60)}
allb = [r["blur_time_s_directional"] for r in rows]
out = {"assumptions": "disc diameter 0.533 deg; geom.py sun (astropy get_sun+AltAz, Bennett refraction added); tilt 0 facing 180; pin px (400,360); v from t+-30 s; whole civil hours; alt>10 and tip within 0..800 x 0..446 px",
       "sun_diameter_time_ref": ref,
       "blur_time_directional_overall_s": stats(allb),
       "blur_time_simple_overall_s": stats([r["blur_time_s_simple"] for r in rows]),
       "reading_resolution_ASSUMPTION": "human locates center of symmetric blurred edge to 1/5..1/10 of its width -> blur_time/10 .. blur_time/5",
       "summary": summary, "rows": rows}
bt = np.array(allb)
out["reading_resolution_ASSUMPTION_s"] = {"min": float(bt.min()/10), "median_range": [float(np.median(bt)/10), float(np.median(bt)/5)], "max": float(bt.max()/5)}
json.dump(out, open(os.path.join(os.path.dirname(__file__), "..", "out", "experiments", "resolution.json"), "w"), indent=1)
for k, v in summary.items():
    f = lambda n: "%.2f/%.2f/%.2f" % tuple(v[n][x] for x in ("min", "median", "max")) if v[n] else "-"
    print(k, v["n_hours"], "v mm/min", f("v_mm_min"), "px/min", f("v_px_min"), "pen mm", f("penumbra_mm_simple"),
          "pen px", f("penumbra_px_simple"), "blurT dir s", f("blur_time_s_directional"), "blurT simple s", f("blur_time_s_simple"), "pix s", f("pixel_limited_s"))
print(ref); print(out["blur_time_directional_overall_s"], out["blur_time_simple_overall_s"], out["reading_resolution_ASSUMPTION_s"])
