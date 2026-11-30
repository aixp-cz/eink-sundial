"""Low-accuracy solar position (Meeus ch. 25 + nutation), pure stdlib."""
import math
from datetime import datetime, date as _date, timedelta, timezone, tzinfo

_J2000 = datetime(2000, 1, 1, 12, tzinfo=timezone.utc)
_R = math.pi / 180.0


def _utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        raise ValueError("datetime must be timezone-aware")
    return dt.astimezone(timezone.utc)


def _jd(dt: datetime) -> float:
    return 2451545.0 + (_utc(dt) - _J2000).total_seconds() / 86400.0


def _core(dt: datetime):
    """Returns (ra_deg, dec_deg, L0_deg, eps_deg, dpsi_deg, gmst_deg)."""
    jd = _jd(dt)
    T = (jd - 2451545.0) / 36525.0
    L0 = (280.46646 + 36000.76983 * T + 0.0003032 * T * T) % 360.0
    M = (357.52911 + 35999.05029 * T - 0.0001537 * T * T) % 360.0
    Mr = M * _R
    C = ((1.914602 - 0.004817 * T - 0.000014 * T * T) * math.sin(Mr)
         + (0.019993 - 0.000101 * T) * math.sin(2 * Mr)
         + 0.000289 * math.sin(3 * Mr))
    true_lon = L0 + C
    omega = (125.04 - 1934.136 * T) * _R
    lam = (true_lon - 0.00569 - 0.00478 * math.sin(omega)) * _R
    eps0 = 23.0 + 26.0 / 60 + (21.448 - 46.8150 * T - 0.00059 * T * T + 0.001813 * T ** 3) / 3600.0
    eps = (eps0 + 0.00256 * math.cos(omega)) * _R
    ra = math.atan2(math.cos(eps) * math.sin(lam), math.cos(lam)) / _R % 360.0
    dec = math.asin(math.sin(eps) * math.sin(lam)) / _R
    # nutation in longitude (deg), main terms
    dpsi = (-17.20 * math.sin(omega) - 1.32 * math.sin(2 * L0 * _R)) / 3600.0
    gmst = (280.46061837 + 360.98564736629 * (jd - 2451545.0) + 0.000387933 * T * T) % 360.0
    return ra, dec, L0, eps / _R, dpsi, gmst


def declination_deg(dt_utc: datetime) -> float:
    return _core(dt_utc)[1]


def equation_of_time_min(dt_utc: datetime) -> float:
    ra, _dec, L0, eps, dpsi, _g = _core(dt_utc)
    E = L0 - 0.0057183 - ra + dpsi * math.cos(eps * _R)
    E = (E + 180.0) % 360.0 - 180.0
    return E * 4.0


def sun_position(dt_utc: datetime, lat: float, lon: float) -> tuple[float, float]:
    ra, dec, _L0, eps, dpsi, gmst = _core(dt_utc)
    last = gmst + dpsi * math.cos(eps * _R)
    H = (last + lon - ra) * _R
    d = dec * _R
    p = lat * _R
    x = -math.cos(d) * math.sin(H)
    y = math.sin(d) * math.cos(p) - math.cos(d) * math.cos(H) * math.sin(p)
    z = math.sin(d) * math.sin(p) + math.cos(d) * math.cos(H) * math.cos(p)
    alt = math.asin(max(-1.0, min(1.0, z))) / _R
    az = math.atan2(x, y) / _R % 360.0
    return az, alt


def refraction_deg(alt_deg: float) -> float:
    """Saemundsson refraction (geometric alt -> add to get apparent), degrees; 0 below -1 deg."""
    if alt_deg < -1.0:
        return 0.0
    a = min(alt_deg + 10.3 / (alt_deg + 5.11), 89.99)
    return max(0.0, 1.02 / math.tan(a * _R) / 60.0)


def _noon_utc(d: _date, lon: float, guess_off_h: float = 0.0) -> datetime:
    t = datetime(d.year, d.month, d.day, 12, tzinfo=timezone.utc) - timedelta(hours=lon / 15.0)
    for _ in range(4):
        eot = equation_of_time_min(t)
        t = (datetime(d.year, d.month, d.day, 12, tzinfo=timezone.utc)
             - timedelta(hours=lon / 15.0, minutes=eot))
    return t


def solar_noon(date: _date, lon: float, tz: tzinfo) -> datetime:
    t = _noon_utc(date, lon)
    # pick the UTC calendar day so the local date matches
    for _ in range(2):
        loc = t.astimezone(tz)
        if loc.date() < date:
            t = _noon_utc(date + timedelta(days=1), lon)
        elif loc.date() > date:
            t = _noon_utc(date - timedelta(days=1), lon)
        else:
            break
    return t.astimezone(tz)


def sunrise_sunset(date: _date, lat: float, lon: float, tz: tzinfo):
    h0 = -0.833
    noon = solar_noon(date, lon, tz).astimezone(timezone.utc)

    def cosH(t):
        dec = declination_deg(t) * _R
        p = lat * _R
        return (math.sin(h0 * _R) - math.sin(p) * math.sin(dec)) / (math.cos(p) * math.cos(dec))

    c = cosH(noon)
    if c >= 1.0 or c <= -1.0:
        return None, None
    res = []
    for sign in (-1, 1):
        t = noon
        for _ in range(5):
            c = cosH(t)
            if c >= 1.0 or c <= -1.0:
                return None, None
            H = math.degrees(math.acos(c))
            eot = equation_of_time_min(t)
            base = (datetime(noon.year, noon.month, noon.day, 12, tzinfo=timezone.utc))
            # solar-noon instant for this t's EoT, same UTC day as `noon`
            tn = base - timedelta(hours=lon / 15.0, minutes=eot)
            if abs((tn - noon).total_seconds()) > 12 * 3600:
                tn += timedelta(days=1 if tn < noon else -1)
            t = tn + sign * timedelta(hours=H / 15.0)
        res.append(t.astimezone(tz))
    return res[0], res[1]
