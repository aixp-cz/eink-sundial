import math, random, sys, os
from datetime import datetime, timezone, timedelta, date
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from sundial.solar import sun_position, equation_of_time_min, solar_noon, sunrise_sunset, refraction_deg
from sundial.geometry import Display, shadow_tip_px

LAT, LON = 50.0755, 14.4378


def test_vs_astropy():
    import astropy.units as u
    from astropy.utils import iers
    iers.conf.auto_download = False
    iers.conf.auto_max_age = None
    from astropy.time import Time
    from astropy.coordinates import get_sun, AltAz, EarthLocation
    rnd = random.Random(1)
    t0 = datetime(2024, 1, 1, tzinfo=timezone.utc)
    span = (datetime(2030, 12, 31, tzinfo=timezone.utc) - t0).total_seconds()
    dts = [t0 + timedelta(seconds=rnd.random() * span) for _ in range(300)]
    loc = EarthLocation(lat=LAT * u.deg, lon=LON * u.deg, height=0 * u.m)
    t = Time(dts)
    aa = get_sun(t).transform_to(AltAz(obstime=t, location=loc, pressure=0 * u.bar))
    ea, ez = [], []
    for d, a_alt, a_az in zip(dts, aa.alt.deg, aa.az.deg):
        az, alt = sun_position(d, LAT, LON)
        ea.append(abs(alt - a_alt))
        dz = (az - a_az + 180) % 360 - 180
        ez.append(abs(dz) * math.cos(math.radians(a_alt)))
    print(f"alt max {max(ea):.4f} mean {sum(ea)/len(ea):.4f}; az*cos max {max(ez):.4f} mean {sum(ez)/len(ez):.4f}")
    assert max(ea) < 0.02 and max(ez) < 0.02


def eot(m, d, y=2025):
    return equation_of_time_min(datetime(y, m, d, 12, tzinfo=timezone.utc))


def test_eot():
    assert abs(eot(2, 11) - (-14.2)) < 0.4
    assert abs(eot(11, 3) - 16.4) < 0.4
    for m, d in [(4, 15), (6, 13), (9, 1), (12, 25)]:
        assert abs(eot(m, d)) < 1.0, (m, d, eot(m, d))


def test_noon_rise_set():
    from zoneinfo import ZoneInfo
    tz = ZoneInfo("Europe/Prague")
    n = solar_noon(date(2025, 6, 21), LON, tz)
    assert n.date() == date(2025, 6, 21)
    az, alt = sun_position(n, LAT, LON)
    assert abs(az - 180) < 0.1
    r, s = sunrise_sunset(date(2025, 6, 21), LAT, LON, tz)
    assert (r.hour, r.minute) in [(4, 52), (4, 53), (4, 54)] and s.hour == 21 and 13 <= s.minute <= 18, (r, s)
    assert sunrise_sunset(date(2025, 6, 21), 80.0, 0.0, tz) == (None, None)
    assert sunrise_sunset(date(2025, 12, 21), 80.0, 0.0, tz) == (None, None)
    assert abs(refraction_deg(0.0) - 0.48) < 0.05 and refraction_deg(-2) == 0 and refraction_deg(90) >= 0


def close(a, b, tol=1e-9):
    return abs(a - b) < tol


def test_axes():
    r, u, n = Display(tilt=90, facing_az=180).axes()
    assert all(close(a, b) for a, b in zip(r, (1, 0, 0)))  # east
    assert all(close(a, b) for a, b in zip(u, (0, 0, 1)))
    assert all(close(a, b) for a, b in zip(n, (0, -1, 0)))
    # clockwise roll 90: panel up points toward old right
    r, u, n = Display(tilt=90, facing_az=180, roll=90).axes()
    assert all(close(a, b) for a, b in zip(u, (1, 0, 0)))


def test_flat_south():
    d = Display(tilt=0, facing_az=180)
    h = d.pin_h_mm / d.pitch_mm
    x, y = shadow_tip_px(d, 180, 45)  # sun south -> shadow north = top edge
    assert close(x, d.pin_x) and close(y, d.pin_y - h)
    x, y = shadow_tip_px(d, 90, 45)  # sun east -> shadow west = left (right axis is east)
    assert close(y, d.pin_y) and close(x, d.pin_x - h)
    assert shadow_tip_px(d, 90, -1) is None


def test_vertical_south():
    d = Display(tilt=90, facing_az=180)
    h = d.pin_h_mm / d.pitch_mm
    x, y = shadow_tip_px(d, 180, 45)
    assert close(x, d.pin_x) and close(y, d.pin_y + h)  # straight down
    assert shadow_tip_px(d, 0, 45) is None  # sun behind
