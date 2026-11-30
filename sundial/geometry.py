"""Pin-shadow projection geometry on a tilted display. Pure stdlib."""
import math
from dataclasses import dataclass
from datetime import datetime

from .solar import sun_position, refraction_deg

_R = math.pi / 180.0
_COS88 = math.cos(88.0 * _R)


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


@dataclass(frozen=True)
class Display:
    width: int = 800
    height: int = 480
    pitch_mm: float = 0.204
    facing_az: float = 180.0
    tilt: float = 0.0
    roll: float = 0.0
    pin_x: float = 400.0
    pin_y: float = 120.0
    pin_h_mm: float = 20.0
    glass_mm: float = 0.0
    glass_n: float = 1.5

    def axes(self):
        """Returns (right, up, normal) unit vectors in ENU."""
        t = self.tilt * _R
        f = self.facing_az * _R
        r = self.roll * _R
        n = (math.sin(f) * math.sin(t), math.cos(f) * math.sin(t), math.cos(t))
        up0 = (-math.sin(f) * math.cos(t), -math.cos(f) * math.cos(t), math.sin(t))
        r0 = _cross(up0, n)
        c, s = math.cos(r), math.sin(r)
        right = tuple(r0[i] * c - up0[i] * s for i in range(3))
        up = tuple(r0[i] * s + up0[i] * c for i in range(3))
        return right, up, n


def shadow_tip_px(display: Display, az_deg: float, alt_deg: float):
    if alt_deg <= 0.0:
        return None
    a, h = az_deg * _R, alt_deg * _R
    sun = (math.sin(a) * math.cos(h), math.cos(a) * math.cos(h), math.sin(h))
    right, up, n = display.axes()
    sn = _dot(sun, n)
    if sn <= _COS88:
        return None
    H = display.pin_h_mm
    du = -H * _dot(sun, right) / sn
    dv = -H * _dot(sun, up) / sn
    if display.glass_mm > 0.0:
        # ray refracts at the cover-glass surface and runs on to the ink layer
        # glass_mm below it, shifting the shadow further away from the pin
        L = math.hypot(du, dv)
        if L > 1e-12:
            sin_i = math.sqrt(max(0.0, 1.0 - sn * sn))
            sin_r = sin_i / display.glass_n
            extra = display.glass_mm * sin_r / math.sqrt(max(1e-18, 1.0 - sin_r * sin_r))
            du += extra * du / L
            dv += extra * dv / L
    return (display.pin_x + du / display.pitch_mm, display.pin_y - dv / display.pitch_mm)


def shadow_tip_at(display: Display, dt: datetime, lat: float, lon: float, refraction: bool = True):
    az, alt = sun_position(dt, lat, lon)
    if refraction:
        alt += refraction_deg(alt)
    return shadow_tip_px(display, az, alt)
