"""Render the e-ink sundial dial (1-bit PNG) for a given date/location/display."""
from __future__ import annotations

import argparse
import datetime as _dt
import json
import math
import os
from zoneinfo import ZoneInfo

from PIL import Image, ImageDraw, ImageFont

from .geometry import Display, shadow_tip_at
from .solar import equation_of_time_min, solar_noon, sunrise_sunset

FOOTER_H = 34
BIG = 5000.0
_FONT_DIR = "C:/Windows/Fonts/"


def _font(bold: bool, size: int):
    name = "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"
    for p in (_FONT_DIR + name, name):
        try:
            return ImageFont.truetype(p, size)
        except OSError:
            continue
    return ImageFont.load_default()


def _tw(font, text):
    b = font.getbbox(text)
    return b[2] - b[0], b[3] - b[1]


class _Labels:
    """Places text without overlapping previous items; keeps everything on-panel."""

    def __init__(self, draw, w, h):
        self.d, self.w, self.h, self.rects = draw, w, h, []

    def reserve(self, r):
        self.rects.append(r)

    def free(self, r):
        x0, y0, x1, y1 = r
        if x0 < 0 or y0 < 0 or x1 > self.w or y1 > self.h:
            return False
        for a in self.rects:
            if not (x1 + 1 < a[0] or x0 - 1 > a[2] or y1 + 1 < a[1] or y0 - 1 > a[3]):
                return False
        return True

    def put(self, cx, cy, text, font, anchor="c"):
        """Centered (anchor c) or left-middle (anchor l) text. Returns True if drawn."""
        bb = font.getbbox(text)
        tw, th = bb[2] - bb[0], bb[3] - bb[1]
        if anchor == "c":
            x0, y0 = cx - tw / 2, cy - th / 2
        else:
            x0, y0 = cx, cy - th / 2
        r = (x0, y0, x0 + tw, y0 + th)
        if not self.free(r):
            return False
        self.d.text((round(x0 - bb[0]), round(y0 - bb[1])), text, font=font, fill=0)
        self.rects.append(r)
        return True


def _fmt_hm(dt):
    return dt.strftime("%H:%M")


def _fmt_eot(m):
    sign = "+" if m >= 0 else "-"
    s = int(round(abs(m) * 60))
    return f"{sign}{s // 60}:{s % 60:02d}"


def build_dial(display: Display, date: _dt.date, lat: float, lon: float, tz_name: str = "Europe/Prague",
               events=None, title=None, *, pin_h2_mm: float | None = None):
    W, H = display.width, display.height
    tz = ZoneInfo(tz_name)
    UTC = _dt.timezone.utc
    plot_h = H - FOOTER_H
    img = Image.new("1", (W, H), 1)
    d = ImageDraw.Draw(img)
    f_small = _font(False, 11)
    f_lab = _font(True, 14)
    f_ev = _font(False, 12)
    lab = _Labels(d, W, plot_h)

    # --- tips every minute of the local day (stepping in UTC so DST days work)
    start_local = _dt.datetime(date.year, date.month, date.day, tzinfo=tz)
    start_utc = start_local.astimezone(UTC)
    pts = []  # (local_dt, tip or None)
    k = 0
    while True:
        t = (start_utc + _dt.timedelta(minutes=k)).astimezone(tz)
        if t.date() != date:
            break
        tip = shadow_tip_at(display, t, lat, lon)
        if tip is not None and (abs(tip[0]) > BIG or abs(tip[1]) > BIG):
            tip = None
        pts.append((t, tip))
        k += 1
    n = len(pts)
    valid = [p[1] for p in pts]
    px, py = display.pin_x, display.pin_y

    def on_panel(tip):
        return tip is not None and 0 <= tip[0] < W and 0 <= tip[1] < plot_h

    marks = []
    config = {"lat": lat, "lon": lon, "tz": tz_name, "date": date.isoformat(), "width": W, "height": H,
              "pitch_mm": display.pitch_mm, "facing_az": display.facing_az, "tilt": display.tilt,
              "roll": display.roll, "pin_x": px, "pin_y": py, "pin_h_mm": display.pin_h_mm,
              "glass_mm": display.glass_mm, "glass_n": display.glass_n}

    if pin_h2_mm is not None:
        config["pin_h2_mm"] = pin_h2_mm

    if not any(v is not None for v in valid):
        msg = "Dnes sem slunce nezasvítí"
        f = _font(True, 28)
        tw, th = _tw(f, msg)
        d.text(((W - tw) / 2, (plot_h - th) / 2), msg, font=f, fill=0)
        _footer(d, W, H, date, lat, lon, tz, [], f_small)
        out = {"config": config, "marks": marks}
        if pin_h2_mm is not None:
            out["marks2"] = []
        return img, out

    # --- pin marker
    d.ellipse((px - 5, py - 5, px + 5, py + 5), outline=0, width=1)
    d.line((px - 9, py, px + 9, py), fill=0)
    d.line((px, py - 9, px, py + 9), fill=0)
    lab.reserve((px - 10, py - 10, px + 10, py + 10))
    # --- dotted hour rays (drawn first, under the curve)
    ray_labels = []
    for i, (t, tip) in enumerate(pts):
        if t.minute != 0 or tip is None:
            continue
        dx, dy = tip[0] - px, tip[1] - py
        dist = math.hypot(dx, dy)
        if dist < 12:
            continue
        ux, uy = dx / dist, dy / dist
        tx = (((W - 1 - px) / ux) if ux > 0 else ((0 - px) / ux)) if abs(ux) > 1e-9 else 1e18
        ty = (((plot_h - 1 - py) / uy) if uy > 0 else ((0 - py) / uy)) if abs(uy) > 1e-9 else 1e18
        t_exit = max(0.0, min(tx, ty))
        inside = dist <= t_exit
        end = dist if inside else t_exit
        s = 10.0
        while s < end:
            d.point((round(px + ux * s), round(py + uy * s)), fill=0)
            s += 6.0
        if not inside:
            ray_labels.append((t.hour, px + ux * t_exit, py + uy * t_exit, ux, uy))

    # --- day curve
    seg = []
    for tip in valid + [None]:
        if tip is None:
            if len(seg) >= 2:
                d.line(seg, fill=0, width=2)
            seg = []
        else:
            seg.append((tip[0], tip[1]))

    # --- ticks and labels
    hour_cands = []
    for i, (t, tip) in enumerate(pts):
        if tip is None or t.minute % 10 != 0:
            continue
        kind = "hour" if t.minute == 0 else ("half" if t.minute == 30 else "tick")
        marks.append({"time": t.isoformat(), "x": round(tip[0], 2), "y": round(tip[1], 2), "kind": kind,
                      "on_panel": bool(on_panel(tip))})
        if not on_panel(tip):
            continue
        a = valid[i - 1] if i > 0 else None
        b = valid[i + 1] if i < n - 1 else None
        if a is None and b is None:
            continue
        a = a or tip
        b = b or tip
        tx, ty = b[0] - a[0], b[1] - a[1]
        ln = math.hypot(tx, ty)
        if ln < 1e-9:
            continue
        nx, ny = -ty / ln, tx / ln
        if nx * (tip[0] - px) + ny * (tip[1] - py) < 0:
            nx, ny = -nx, -ny
        L = {"hour": 18, "half": 11, "tick": 6}[kind]
        d.line((tip[0] - nx * L / 2, tip[1] - ny * L / 2, tip[0] + nx * L / 2, tip[1] + ny * L / 2), fill=0)
        if kind == "hour":
            hour_cands.append((t.hour, tip[0] + nx * (L / 2 + 16), tip[1] + ny * (L / 2 + 16), nx, ny))

    for hh, x, y, nx, ny in hour_cands:
        txt = str(hh)
        if not lab.put(x, y, txt, f_lab):
            # away side does not fit (edge/collision): try the pin side of the curve
            tipx, tipy = x - nx * 25, y - ny * 25
            if not lab.put(tipx - nx * 25, tipy - ny * 25, txt, f_lab):
                lab.put(x + nx * 8, y + ny * 8, txt, f_lab)
    for hh, x, y, ux, uy in ray_labels:
        txt = str(hh)
        tw, th = _tw(f_lab, txt)
        cx = min(max(x - ux * (tw / 2 + 3), tw / 2 + 1), W - tw / 2 - 1)
        cy = min(max(y - uy * (th / 2 + 3), th / 2 + 1), plot_h - th / 2 - 1)
        for extra in (0, 10, 20):
            if lab.put(cx - ux * extra, cy - uy * extra, txt, f_lab):
                break

    marks2 = []
    if pin_h2_mm is not None:
        marks2, v2 = _draw_second(d, lab, display, pts, pin_h2_mm, lat, lon, W, plot_h, px, py, f_small, on_panel)

        for name, vv in (("špička", valid), ("kulička", v2)):
            onp = [q for q in vv if on_panel(q)]
            for q in reversed(onp[-40:]):
                done = False
                for ox, oy in ((8, 4), (8, -10), (-8 - _tw(f_small, name)[0], 4), (-8 - _tw(f_small, name)[0], -10)):
                    if lab.put(q[0] + ox, q[1] + oy, name, f_small, "l"):
                        done = True
                        break
                if done:
                    break

    # --- pin label (after curve/rays: choose a spot with only white pixels)
    pl = f"hřebík {display.pin_h_mm:.0f} mm"
    pw, ph_ = _tw(f_small, pl)
    for cx, cy in ((px + 12, py + 14), (px + 12, py - 14), (px - 12 - pw, py + 14), (px - 12 - pw, py - 14),
                   (px + 12, py + 28), (px - 12 - pw, py + 28)):
        r = (int(cx) - 2, int(cy - ph_ / 2) - 2, int(cx + pw) + 2, int(cy + ph_ / 2) + 3)
        if r[0] < 0 or r[1] < 0 or r[2] > W or r[3] > plot_h:
            continue
        if img.crop(r).getextrema()[0] == 0 or not lab.free((cx, cy - ph_ / 2, cx + pw, cy + ph_ / 2)):
            continue
        lab.put(cx, cy, pl, f_small, "l")
        break

    # --- events
    for ev in events or []:
        try:
            hm, text = ev
            hh, mm = [int(v) for v in hm.split(":")]
        except Exception:
            continue
        tip = None
        for t, tp in pts:
            if t.hour == hh and t.minute == mm:
                tip = tp
                break
        if not on_panel(tip):
            continue
        x, y = tip
        d.polygon([(x, y - 1), (x - 5, y - 11), (x + 5, y - 11)], fill=0)
        d.line((x, y - 11, x, y - 18), fill=0)
        lab.reserve((x - 6, y - 19, x + 6, y + 1))
        tw, th = _tw(f_ev, text)
        for cx, cy in ((x + 7, y - 16), (x - 7 - tw, y - 16), (x + 7, y + 12), (x - 7 - tw, y + 12)):
            if lab.put(cx, cy, text, f_ev, "l"):
                break

    # --- footer
    inside_times = [t for t, tip in pts if on_panel(tip)]
    _footer(d, W, H, date, lat, lon, tz, inside_times, f_small)
    if title:
        d.text((4, 2), title, font=f_small, fill=0)
    out = {"config": config, "marks": marks}
    if pin_h2_mm is not None:
        out["marks2"] = marks2
    return img, out


def _draw_second(d, lab, display, pts, h2, lat, lon, W, plot_h, px, py, f_small, on_panel):
    """Thin day curve of the bead (lower point on the same axis); ticks at full/half hours."""
    from dataclasses import replace
    d2 = replace(display, pin_h_mm=h2)
    v2 = []
    for t, _ in pts:
        tip = shadow_tip_at(d2, t, lat, lon)
        if tip is not None and (abs(tip[0]) > BIG or abs(tip[1]) > BIG):
            tip = None
        v2.append(tip)
    n = len(v2)
    seg = []
    for tip in v2 + [None]:
        if tip is None:
            if len(seg) >= 2:
                d.line(seg, fill=0, width=1)
            seg = []
        else:
            seg.append((tip[0], tip[1]))
    marks2 = []
    ends = []
    for i, (t, _) in enumerate(pts):
        tip = v2[i]
        if tip is None or t.minute % 10 != 0:
            continue
        kind = "hour" if t.minute == 0 else ("half" if t.minute == 30 else "tick")
        marks2.append({"time": t.isoformat(), "x": round(tip[0], 2), "y": round(tip[1], 2), "kind": kind,
                       "on_panel": bool(on_panel(tip))})
        if not on_panel(tip):
            continue
        ends.append(tip)
        if kind == "tick":
            continue
        a = v2[i - 1] if i > 0 else None
        b = v2[i + 1] if i < n - 1 else None
        if a is None and b is None:
            continue
        a, b = a or tip, b or tip
        tx, ty = b[0] - a[0], b[1] - a[1]
        ln = math.hypot(tx, ty)
        if ln < 1e-9:
            continue
        nx, ny = -ty / ln, tx / ln
        if nx * (tip[0] - px) + ny * (tip[1] - py) > 0:
            nx, ny = -nx, -ny  # pin side
        L = 9 if kind == "hour" else 5
        d.line((tip[0] - nx * L / 2, tip[1] - ny * L / 2, tip[0] + nx * L / 2, tip[1] + ny * L / 2), fill=0)
        if kind == "hour":
            for sg in (1, -1):
                if lab.put(tip[0] + sg * nx * (L / 2 + 8), tip[1] + sg * ny * (L / 2 + 8), str(t.hour), f_small):
                    break
    return marks2, v2


def _footer(d, W, H, date, lat, lon, tz, inside_times, font):
    d.line((0, H - FOOTER_H, W, H - FOOTER_H), fill=0)
    items = [f"{date.day}. {date.month}. {date.year}"]
    try:
        noon = solar_noon(date, lon, tz).astimezone(tz)
        items.append(f"pravé poledne {_fmt_hm(noon)}")
        items.append("časová rovnice " + _fmt_eot(equation_of_time_min(noon.astimezone(_dt.timezone.utc))))
    except Exception:
        pass
    try:
        rise, sset = sunrise_sunset(date, lat, lon, tz)
        items.append("východ " + (_fmt_hm(rise.astimezone(tz)) if rise else "--:--"))
        items.append("západ " + (_fmt_hm(sset.astimezone(tz)) if sset else "--:--"))
    except Exception:
        pass
    if inside_times:
        items.append(f"stín na ploše {_fmt_hm(inside_times[0])}–{_fmt_hm(inside_times[-1])}")
    text = ""
    while items:
        text = " · ".join(items)
        if _tw(font, text)[0] <= W - 8 or len(items) == 1:
            break
        items.pop()
    bb = font.getbbox(text)
    th = bb[3] - bb[1]
    d.text((4, round(H - FOOTER_H + (FOOTER_H - th) / 2 - bb[1])), text, font=font, fill=0)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Render e-ink sundial dial")
    ap.add_argument("--date")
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
    ap.add_argument("--pin-h2", type=float, default=None)
    ap.add_argument("--glass-mm", type=float, default=0.0)
    ap.add_argument("--glass-n", type=float, default=1.5)
    ap.add_argument("--out", default="out/dial.png")
    ap.add_argument("--marks")
    ap.add_argument("--event", action="append", default=[])
    ap.add_argument("--title")
    a = ap.parse_args(argv)
    tz = ZoneInfo(a.tz)
    date = _dt.date.fromisoformat(a.date) if a.date else _dt.datetime.now(tz).date()
    disp = Display(width=a.width, height=a.height, pitch_mm=a.pitch, facing_az=a.facing_az, tilt=a.tilt,
                   roll=a.roll, pin_x=a.pin_x, pin_y=a.pin_y, pin_h_mm=a.pin_h,
                   glass_mm=a.glass_mm, glass_n=a.glass_n)
    events = []
    for e in a.event:
        hm, _, text = e.partition(" ")
        events.append((hm, text))
    img, marks = build_dial(disp, date, a.lat, a.lon, a.tz, events or None, a.title, pin_h2_mm=a.pin_h2)
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    img.save(a.out, "PNG")
    if a.marks:
        with open(a.marks, "w", encoding="utf-8") as f:
            json.dump(marks, f, ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
