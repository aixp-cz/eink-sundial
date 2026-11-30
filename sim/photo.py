"""Synthetic photo: python sim/photo.py dial.png marks.json --time 2026-06-21T10:00:00+02:00 --out photo.png [--gif out.gif]"""
import sys, os, json, argparse, datetime as dt
import numpy as np
from PIL import Image, ImageDraw
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from geom import *

def frame(base, c, when, label=True):
    im = base.copy(); d = ImageDraw.Draw(im)
    s, alt = sun_vec([to_ts(when)])
    x, y, v = shadow_px(s, alt, c["facing_az"], c["tilt"], c.get("roll", 0), c["pin_x"], c["pin_y"], c["pin_h_mm"], c.get("pitch_mm", PITCH))
    px, py = c["pin_x"], c["pin_y"]
    if v[0]:
        d.line([(px, py), (float(x[0]), float(y[0]))], fill=(70, 70, 70), width=6)
    d.ellipse([px-5, py-5, px+5, py+5], fill=(40, 40, 40))
    if label: d.text((8, 4), when.strftime("%Y-%m-%d %H:%M %Z"), fill=(0, 0, 0))
    return im

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("png"); ap.add_argument("marks"); ap.add_argument("--time", required=True); ap.add_argument("--out", default="photo.png"); ap.add_argument("--gif")
    a = ap.parse_args()
    c = json.load(open(a.marks))["config"]
    img = Image.open(a.png).convert("RGB")
    paper = Image.new("RGB", img.size, (214, 210, 200))
    base = Image.blend(paper, img, 0.0) if False else Image.fromarray((np.asarray(img, float)*np.array([214, 210, 200])/255).astype(np.uint8))
    when = dt.datetime.fromisoformat(a.time)
    frame(base, c, when).save(a.out)
    if a.gif:
        frames = []
        t0 = dt.datetime(when.year, when.month, when.day, 0, 0, tzinfo=when.tzinfo)
        for m in range(0, 1440, 10):
            t = t0 + dt.timedelta(minutes=m)
            s, alt = sun_vec([to_ts(t)])
            if alt[0] > 0: frames.append(frame(base, c, t))
        frames[0].save(a.gif, save_all=True, append_images=frames[1:], duration=80, loop=0)

if __name__ == "__main__":
    main()
