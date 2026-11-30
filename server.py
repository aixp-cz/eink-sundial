"""HTTP server: /dial.png, /dial.json, / (help). stdlib only."""
import argparse
import datetime as dt
import io
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse
from zoneinfo import ZoneInfo

from sundial.geometry import Display
from sundial.render import build_dial

HELP = """<!doctype html><html lang="cs"><meta charset="utf-8"><title>E-ink sluneční hodiny</title>
<body style="font-family:sans-serif;max-width:50em;margin:2em auto">
<h1>E-ink sluneční hodiny</h1>
<p>Server kreslí číselník pro dnešní den; špička stínu hřebíku ukazuje občanský čas (Europe/Prague).</p>
<ul>
<li><code>/dial.png</code> - 1bitové PNG, <code>/dial.json</code> - značky ve formátu JSON</li>
</ul>
<table border="1" cellpadding="4" style="border-collapse:collapse">
<tr><th>parametr</th><th>význam</th><th>výchozí</th></tr>
<tr><td>lat, lon</td><td>zeměpisná šířka a délka (°)</td><td>50.0755, 14.4378</td></tr>
<tr><td>tz</td><td>časová zóna</td><td>Europe/Prague</td></tr>
<tr><td>date</td><td>datum YYYY-MM-DD</td><td>dnes</td></tr>
<tr><td>w, h</td><td>rozměr displeje v px</td><td>800, 480</td></tr>
<tr><td>pitch</td><td>rozteč pixelů (mm)</td><td>0.204</td></tr>
<tr><td>az</td><td>azimut, kam displej směřuje (° od severu, 180 = jih)</td><td>180</td></tr>
<tr><td>tilt</td><td>sklon (0 = vodorovně, 90 = svisle)</td><td>0</td></tr>
<tr><td>roll</td><td>natočení displeje v rovině (°)</td><td>0</td></tr>
<tr><td>px, py</td><td>poloha paty hřebíku (px od levého horního rohu)</td><td>400, 120</td></tr>
<tr><td>ph</td><td>výška hřebíku (mm)</td><td>20</td></tr>
<tr><td>glass</td><td>tloušťka krycího skla nad e-inkem (mm)</td><td>0</td></tr>
<tr><td>gn</td><td>index lomu skla</td><td>1.5</td></tr>
<tr><td>ev</td><td>událost <code>HH:MM|Popis</code>, lze opakovat</td><td>-</td></tr>
</table>
<p>Neplatné hodnoty (např. nenahrazené <code>EPAPER-SIRKA</code>) se nahradí výchozími.</p>
<p>Příklad pro Živý obraz:<br>
<code>http://HOST:8765/dial.png?lat=50.0755&amp;lon=14.4378&amp;w=EPAPER-SIRKA&amp;h=EPAPER-VYSKA&amp;az=180&amp;tilt=0&amp;px=400&amp;py=360&amp;ph=20</code></p>
</body></html>"""


def _num(q, key, default, cast=float, lo=None, hi=None):
    try:
        v = cast(q[key][0])
        if v != v or (lo is not None and v < lo) or (hi is not None and v > hi):
            return default
        return v
    except (KeyError, ValueError, IndexError, TypeError):
        return default


def render_from_query(q):
    tzn = q.get("tz", ["Europe/Prague"])[0]
    try:
        tz = ZoneInfo(tzn)
    except Exception:
        tzn, tz = "Europe/Prague", ZoneInfo("Europe/Prague")
    try:
        date = dt.date.fromisoformat(q["date"][0])
    except Exception:
        date = dt.datetime.now(tz).date()
    w = _num(q, "w", 800, int, 100, 2000)
    h = _num(q, "h", 480, int, 100, 2000)
    disp = Display(width=w, height=h, pitch_mm=_num(q, "pitch", 0.204, float, 0.01, 5),
                   facing_az=_num(q, "az", 180.0), tilt=_num(q, "tilt", 0.0), roll=_num(q, "roll", 0.0),
                   pin_x=_num(q, "px", w / 2), pin_y=_num(q, "py", 120.0),
                   pin_h_mm=_num(q, "ph", 20.0, float, 0.1, 500),
                   glass_mm=_num(q, "glass", 0.0, float, 0.0, 50),
                   glass_n=_num(q, "gn", 1.5, float, 1.0, 3.0))
    events = []
    for e in q.get("ev", []):
        hm, _, text = e.partition("|")
        events.append((hm.strip(), text.strip()))
    return build_dial(disp, date, _num(q, "lat", 50.0755, float, -90, 90),
                      _num(q, "lon", 14.4378, float, -180, 180), tzn, events or None)


class Handler(BaseHTTPRequestHandler):
    def _send(self, code, ctype, body):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        u = urlparse(self.path)
        q = parse_qs(u.query)
        try:
            if u.path == "/dial.png":
                img, _ = render_from_query(q)
                buf = io.BytesIO()
                img.save(buf, "PNG")
                self._send(200, "image/png", buf.getvalue())
            elif u.path == "/dial.json":
                _, marks = render_from_query(q)
                self._send(200, "application/json; charset=utf-8",
                           json.dumps(marks, ensure_ascii=False).encode("utf-8"))
            elif u.path == "/":
                self._send(200, "text/html; charset=utf-8", HELP.encode("utf-8"))
            else:
                self._send(404, "text/plain; charset=utf-8", b"not found")
        except Exception as e:  # noqa
            self._send(500, "text/plain; charset=utf-8", f"error: {e}".encode("utf-8"))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8765)
    a = ap.parse_args()
    print(f"http://{a.host}:{a.port}/", flush=True)
    ThreadingHTTPServer((a.host, a.port), Handler).serve_forever()


if __name__ == "__main__":
    main()
