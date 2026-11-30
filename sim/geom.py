"""Independent sundial geometry (numpy + astropy). Refraction: Bennett formula added to geometric altitude."""
import numpy as np, os, datetime as dt
from zoneinfo import ZoneInfo
from astropy.utils import iers
iers.conf.auto_download = False
iers.conf.auto_max_age = None
import astropy.units as u
from astropy.time import Time
from astropy.coordinates import EarthLocation, AltAz, get_sun

LAT, LON = 50.0755, 14.4378
TZ = ZoneInfo("Europe/Prague")
PITCH = 0.204
_loc = EarthLocation(lat=LAT*u.deg, lon=LON*u.deg, height=0*u.m)
EPOCH = dt.datetime(1970, 1, 1, tzinfo=dt.timezone.utc)

def to_ts(d):
    """aware datetime -> unix seconds"""
    return (d - EPOCH).total_seconds()
def from_ts(ts):
    return EPOCH + dt.timedelta(seconds=float(ts))

def refraction_deg(alt_deg):
    a = np.asarray(alt_deg, float)
    r = 1.02 / np.tan(np.radians(a + 10.3 / (a + 5.11))) / 60.0
    return np.where(a > -1.0, r, 0.0)

def sun_altaz(ts):
    """unix seconds array -> (alt_deg incl. refraction, az_deg), via astropy."""
    ts = np.atleast_1d(np.asarray(ts, float))
    t = Time(ts, format="unix", scale="utc")
    aa = get_sun(t).transform_to(AltAz(obstime=t, location=_loc))
    alt = aa.alt.deg; az = aa.az.deg
    return alt + refraction_deg(alt), az

def sun_vec_from_altaz(alt, az):
    a = np.radians(alt); z = np.radians(az)
    return np.stack([np.sin(z)*np.cos(a), np.cos(z)*np.cos(a), np.sin(a)], -1)

def sun_vec(ts):
    alt, az = sun_altaz(ts)
    return sun_vec_from_altaz(alt, az), alt

_TAB = {}
def sun_vec_fast(ts, step=300):
    """interpolated sun vector from a cached astropy table for 2025-12-01..2027-01-31 (5-min grid)."""
    if 'v' not in _TAB:
        fn = os.path.join(os.path.dirname(__file__), "suntab.npz")
        t0 = to_ts(dt.datetime(2025, 12, 1, tzinfo=dt.timezone.utc))
        t1 = to_ts(dt.datetime(2027, 2, 1, tzinfo=dt.timezone.utc))
        if os.path.exists(fn):
            z = np.load(fn); g = z['g']; v = z['v']
        else:
            g = np.arange(t0, t1, step)
            alt, az = sun_altaz(g)
            v = np.concatenate([sun_vec_from_altaz(alt, az), alt[:, None]], 1)
            np.savez(fn, g=g, v=v)
        _TAB['g'] = g; _TAB['v'] = v
    g, v = _TAB['g'], _TAB['v']
    ts = np.asarray(ts, float)
    out = np.stack([np.interp(ts, g, v[:, k]) for k in range(4)], -1)
    s = out[..., :3]
    s = s / np.linalg.norm(s, axis=-1, keepdims=True)
    return s, out[..., 3]

def basis(facing_az, tilt, roll):
    f, t, r = np.radians([facing_az, tilt, roll])
    n = np.array([np.sin(f)*np.sin(t), np.cos(f)*np.sin(t), np.cos(t)])
    up0 = np.array([-np.sin(f)*np.cos(t), -np.cos(f)*np.cos(t), np.sin(t)])
    right0 = np.cross(up0, n)
    right = right0*np.cos(r) - up0*np.sin(r)
    up = right0*np.sin(r) + up0*np.cos(r)
    return n, right, up

def shadow_px(s, alt, facing_az, tilt, roll, pin_x, pin_y, h, pitch=PITCH, pin_dx=0.0, pin_dy=0.0):
    """Shadow tip pixel(s) by real ray-plane intersection. s: (...,3). Returns x,y,valid.
    pin_dx/dy: ACTUAL pin base offset in px from nominal (x right, y down) - used for error studies (pass actual orientation/pin here)."""
    n, right, up = basis(facing_az, tilt, roll)
    tip = h * n                       # O = origin
    sn = s @ n
    with np.errstate(divide='ignore', invalid='ignore'):
        lam = (tip @ n) / sn          # P = tip - lam*s lies in plane n.P=0
    P = tip[None, :] - lam[..., None] * s if s.ndim > 1 else tip - lam*s
    x = pin_x + pin_dx + (P @ right)/pitch
    y = pin_y + pin_dy - (P @ up)/pitch
    valid = (alt > 0) & (sn > 0.035)
    return x, y, valid

def shadow_basis(s, alt, n, right, up, pin_x, pin_y, h, pitch=PITCH, pin_dx=0.0, pin_dy=0.0):
    """Same as shadow_px but takes an explicit orthonormal basis (for small-rotation error studies)."""
    tip = h * n
    sn = s @ n
    with np.errstate(divide='ignore', invalid='ignore'):
        lam = (tip @ n) / sn
    P = tip - lam[..., None] * s
    x = pin_x + pin_dx + (P @ right)/pitch
    y = pin_y + pin_dy - (P @ up)/pitch
    return x, y, (alt > 0) & (sn > 0.035)

def nearest_on_polyline(P, Q, u, segvalid=None):
    """P (M,2) points; Q (L,2) polyline vertices with parameter u (L,); returns (param (M,), dist (M,)).
    segvalid (L-1,) bool mask of usable segments. param=nan if no usable segment."""
    Q0 = Q[:-1]; d = Q[1:] - Q0; dd = (d*d).sum(1); dd[dd == 0] = 1e-12
    w = P[:, None, :] - Q0[None]
    t = np.clip((w*d[None]).sum(2)/dd[None], 0, 1)
    proj = Q0[None] + t[..., None]*d[None]
    dist = np.linalg.norm(P[:, None, :] - proj, axis=2)
    if segvalid is not None:
        dist = np.where(segvalid[None], dist, np.inf)
    k = dist.argmin(1); r = np.arange(len(P))
    par = u[:-1][k] + t[r, k]*(u[1:] - u[:-1])[k]
    dm = dist[r, k]
    par = np.where(np.isfinite(dm), par, np.nan)
    return par, dm

def local_ts(date, minutes):
    """unix seconds of civil (Europe/Prague) minute-of-day array for a date (noon-offset anchored, DST-correct at midday)."""
    noon = to_ts(dt.datetime(date.year, date.month, date.day, 12, tzinfo=TZ))
    return noon + (np.asarray(minutes, float) - 720)*60.0
