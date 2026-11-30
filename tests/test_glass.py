"""Independent 3D vector check of the cover-glass shift (Snell's law in vector form)."""
import math, random, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from sundial.geometry import Display, shadow_tip_px

R = math.pi / 180


def _dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def _trace(disp, az, alt):
    """Pixel of the ink-layer point hit by the ray through the pin tip (vector Snell)."""
    s = (math.sin(az * R) * math.cos(alt * R), math.cos(az * R) * math.cos(alt * R), math.sin(alt * R))
    right, up, n = disp.axes()
    P = tuple(disp.pin_h_mm * c for c in n)          # pin tip, pin base at origin
    d = tuple(-c for c in s)                          # ray direction
    cos_i = -_dot(n, d)
    t = (_dot(n, P) - 0.0) / cos_i                    # reach the glass surface n.x = 0
    Q = tuple(P[i] + t * d[i] for i in range(3))
    eta = 1.0 / disp.glass_n
    k = 1.0 - eta * eta * (1.0 - cos_i * cos_i)
    dr = tuple(eta * d[i] + (eta * cos_i - math.sqrt(k)) * n[i] for i in range(3))
    t2 = disp.glass_mm / (-_dot(n, dr))               # down to depth glass_mm
    X = tuple(Q[i] + t2 * dr[i] for i in range(3))
    return (disp.pin_x + _dot(X, right) / disp.pitch_mm, disp.pin_y - _dot(X, up) / disp.pitch_mm)


def test_matches_vector_snell():
    rnd = random.Random(7)
    n_ok = 0
    worst = 0.0
    while n_ok < 200:
        disp = Display(facing_az=rnd.uniform(0, 360), tilt=rnd.uniform(0, 90), roll=rnd.uniform(-180, 180),
                       pin_x=rnd.uniform(0, 800), pin_y=rnd.uniform(0, 480), pin_h_mm=rnd.uniform(5, 40),
                       glass_mm=rnd.uniform(0.2, 3.0), glass_n=rnd.uniform(1.2, 1.9))
        az, alt = rnd.uniform(0, 360), rnd.uniform(1, 89)
        tip = shadow_tip_px(disp, az, alt)
        if tip is None:
            continue
        ref = _trace(disp, az, alt)
        err = max(abs(tip[0] - ref[0]), abs(tip[1] - ref[1]))
        worst = max(worst, err)
        assert err < 1e-6, (disp, az, alt, tip, ref)
        n_ok += 1
    print("worst", worst)


def test_zero_glass_identity():
    rnd = random.Random(3)
    for _ in range(100):
        kw = dict(facing_az=rnd.uniform(0, 360), tilt=rnd.uniform(0, 90), roll=rnd.uniform(-90, 90),
                  pin_x=rnd.uniform(0, 800), pin_y=rnd.uniform(0, 480), pin_h_mm=rnd.uniform(5, 40))
        az, alt = rnd.uniform(0, 360), rnd.uniform(1, 89)
        a = shadow_tip_px(Display(**kw), az, alt)
        b = shadow_tip_px(Display(glass_mm=0.0, glass_n=1.7, **kw), az, alt)
        assert a == b


def test_shift_away_from_pin():
    rnd = random.Random(5)
    for _ in range(100):
        kw = dict(facing_az=rnd.uniform(0, 360), tilt=rnd.uniform(0, 90), roll=rnd.uniform(-90, 90),
                  pin_h_mm=rnd.uniform(5, 40))
        az, alt = rnd.uniform(0, 360), rnd.uniform(1, 89)
        a = shadow_tip_px(Display(**kw), az, alt)
        if a is None:
            continue
        b = shadow_tip_px(Display(glass_mm=1.0, **kw), az, alt)
        d0 = (a[0] - 400.0, a[1] - 120.0)
        sh = (b[0] - a[0], b[1] - a[1])
        L0 = math.hypot(*d0)
        assert L0 > 1e-6
        assert (d0[0] * sh[0] + d0[1] * sh[1]) / (L0 * math.hypot(*sh)) > 1 - 1e-9
        assert math.hypot(*sh) > 0
