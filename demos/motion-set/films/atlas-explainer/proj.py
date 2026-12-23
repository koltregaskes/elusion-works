"""One projection family for the whole film, so the globe can become the map without a cut.

A point is first rotated so the view centre (lon0, lat0) sits at (0, 0). Then, with two numbers
s and kappa:

    L = s * lam                       longitudes are squeezed towards the centre
    cos c = cos(phi) * cos(L)         angular distance from the centre on that squeezed sphere
    k = sin(kappa * c) / (kappa * sin c)
    x = (1 / s) * k * cos(phi) * sin(L)
    y = k * sin(phi)

    s = 1,   kappa = 1     orthographic: the globe seen from far away (half the world visible)
    s = 1,   kappa = 1/2   Lambert azimuthal equal-area
    s = 1/2, kappa = 1/2   Hammer: the whole world, equal-area, in a 2:1 ellipse

Geometrically, kappa relaxes the curvature of the globe (an orthographic view of a sphere of
radius 1/kappa on which distances from the centre are kept), and s gathers the far side round
both limbs. A point is visible while kappa * c <= pi/2; the map is cut along the meridian
opposite the centre. Every state has an exact inverse, used to paint land and sea per pixel.
"""
import numpy as np

D2R = np.pi / 180.0
EARTH_KM = 6371.0088


def rotate(lon, lat, lon0, lat0):
    """Degrees in, radians out: (lam, phi) relative to the view centre."""
    l = (np.asarray(lon, float) - lon0) * D2R
    p = np.asarray(lat, float) * D2R
    p0 = lat0 * D2R
    cp = np.cos(p)
    x = cp * np.cos(l); y = cp * np.sin(l); z = np.sin(p)
    x2 = x * np.cos(p0) + z * np.sin(p0)
    z2 = -x * np.sin(p0) + z * np.cos(p0)
    return np.arctan2(y, x2), np.arcsin(np.clip(z2, -1, 1))


def unrotate(lam, phi, lon0, lat0):
    p0 = lat0 * D2R
    cp = np.cos(phi)
    x2 = cp * np.cos(lam); y = cp * np.sin(lam); z2 = np.sin(phi)
    x = x2 * np.cos(p0) - z2 * np.sin(p0)
    z = x2 * np.sin(p0) + z2 * np.cos(p0)
    lon = np.arctan2(y, x) / D2R + lon0
    return (lon + 180.0) % 360.0 - 180.0, np.arcsin(np.clip(z, -1, 1)) / D2R


def forward(lam, phi, s, kappa):
    """Unit-sphere map coordinates and the visibility margin (>= 0 is visible)."""
    L = s * lam
    cp = np.cos(phi)
    cc = np.clip(cp * np.cos(L), -1, 1)
    c = np.arccos(cc)
    sc = np.sin(c)
    with np.errstate(divide="ignore", invalid="ignore"):
        k = np.where(sc > 1e-9, np.sin(kappa * c) / (kappa * np.where(sc > 1e-9, sc, 1)), 1.0)
    return k * cp * np.sin(L) / s, k * np.sin(phi), np.pi / 2 - kappa * c


def inverse(x, y, s, kappa):
    xs = x * s
    rho = np.hypot(xs, y)
    ok = kappa * rho <= 1.0
    c = np.arcsin(np.clip(kappa * rho, 0, 1)) / kappa
    sc = np.sin(c); cc = np.cos(c)
    with np.errstate(divide="ignore", invalid="ignore"):
        phi = np.arcsin(np.clip(np.where(rho > 1e-12, y * sc / np.where(rho > 1e-12, rho, 1), 0.0), -1, 1))
    L = np.arctan2(xs * sc, rho * cc)
    lam = L / s
    return lam, phi, ok & (np.abs(lam) <= np.pi)


class View:
    """A projection state placed on the frame: centre, squeeze, curvature, pixel radius and origin."""

    def __init__(self, lon0, lat0, s, kappa, R, cx, cy):
        self.lon0, self.lat0, self.s, self.kappa, self.R, self.cx, self.cy = lon0, lat0, s, kappa, R, cx, cy

    def key(self):
        return (round(self.lon0, 6), round(self.lat0, 6), round(self.s, 7), round(self.kappa, 7), round(self.R, 4), round(self.cx, 4), round(self.cy, 4))

    def name(self):
        if abs(self.s - 1) < 1e-9 and abs(self.kappa - 1) < 1e-9:
            return "Orthographic projection"
        if abs(self.s - 0.5) < 1e-9 and abs(self.kappa - 0.5) < 1e-9:
            return "Hammer equal-area projection" if abs(self.lat0) < 1e-9 else "Oblique Hammer equal-area projection"
        return ""

    def pt(self, lon, lat):
        lam, phi = rotate(lon, lat, self.lon0, self.lat0)
        x, y, m = forward(lam, phi, self.s, self.kappa)
        return self.cx + self.R * x, self.cy - self.R * y, m

    def _xy(self, lam, phi):
        x, y, m = forward(lam, phi, self.s, self.kappa)
        return self.cx + self.R * x, self.cy - self.R * y, m

    def lines(self, lon, lat):
        """Project polylines (degrees; NaN rows separate lines), cutting them exactly at the horizon
        and at the opposite meridian. Returns a list of (N, 2) pixel arrays."""
        lon = np.asarray(lon, float); lat = np.asarray(lat, float)
        gap = np.isnan(lon)
        lam, phi = rotate(np.where(gap, 0.0, lon), np.where(gap, 0.0, lat), self.lon0, self.lat0)
        n = len(lam)
        if n < 2:
            return []
        s, kappa = self.s, self.kappa

        def margin(l, p):
            return np.pi / 2 - kappa * np.arccos(np.clip(np.cos(p) * np.cos(s * l), -1, 1))
        vis = (margin(lam, phi) >= 0) & ~gap
        jump = np.abs(np.diff(lam)) > np.pi
        brk = (vis[1:] != vis[:-1]) | (jump & vis[1:] & vis[:-1])
        idx = np.flatnonzero(brk)
        X, Y, _ = self._xy(lam, phi)
        out = []
        start = 0 if vis[0] else None
        head = None                       # an extra first point (lam, phi) for the run being built

        def horizon(i, j):                # i visible, j hidden
            a, b = 0.0, 1.0
            for _ in range(22):
                t = 0.5 * (a + b)
                if margin(lam[i] + (lam[j] - lam[i]) * t, phi[i] + (phi[j] - phi[i]) * t) >= 0:
                    a = t
                else:
                    b = t
            return lam[i] + (lam[j] - lam[i]) * a, phi[i] + (phi[j] - phi[i]) * a

        def emit(a, b, head, tail):
            pts = [np.stack([X[a:b], Y[a:b]], 1)]
            if head is not None:
                hx, hy, _ = self._xy(np.array([head[0]]), np.array([head[1]])); pts.insert(0, np.stack([hx, hy], 1))
            if tail is not None:
                tx, ty, _ = self._xy(np.array([tail[0]]), np.array([tail[1]])); pts.append(np.stack([tx, ty], 1))
            p = np.concatenate(pts)
            if len(p) >= 2:
                out.append(p)

        for i in idx:                     # a break lies between point i and point i + 1
            if vis[i] and vis[i + 1]:     # crossing the cut: end on one edge, restart on the other
                sgn = 1.0 if lam[i] > 0 else -1.0
                d0 = np.pi - abs(lam[i]); d1 = np.pi - abs(lam[i + 1])
                pm = phi[i] + (phi[i + 1] - phi[i]) * d0 / max(d0 + d1, 1e-12)
                if margin(sgn * np.pi, pm) >= 0:
                    emit(start, i + 1, head, (sgn * np.pi, pm)); head = (-sgn * np.pi, pm)
                else:
                    emit(start, i + 1, head, None); head = None
                start = i + 1
            elif vis[i]:                  # leaving the visible side
                tail = None if (gap[i + 1] or jump[i]) else horizon(i, i + 1)
                emit(start, i + 1, head, tail); start = None; head = None
            else:                         # arriving
                head = None if (gap[i] or jump[i]) else horizon(i + 1, i)
                start = i + 1
        if start is not None:
            emit(start, n, head, None)
        return out

    def outline(self, n=361):
        """The edge of the visible world as one closed pixel polygon."""
        if abs(self.s - 1.0) < 1e-12:
            # with no squeeze the edge is a circle of radius R / kappa (the general construction below
            # degenerates when that edge is the single point opposite the centre, at kappa = 1/2)
            t = np.linspace(0.0, 2 * np.pi, 2 * n, endpoint=False)
            return np.stack([self.cx + self.R / self.kappa * np.cos(t), self.cy - self.R / self.kappa * np.sin(t)], 1)
        phi = np.linspace(-np.pi / 2, np.pi / 2, n)
        cmax = np.pi / (2 * self.kappa)
        cp = np.cos(phi)
        with np.errstate(divide="ignore", invalid="ignore"):
            q = np.where(cp > 1e-12, np.cos(cmax) / np.where(cp > 1e-12, cp, 1), -2.0)
        Lb = np.where(q <= -1.0, np.pi, np.arccos(np.clip(q, -1, 1)))
        lam = np.minimum(np.pi, Lb / self.s)
        xr, yr, _ = self._xy(lam, phi)
        xl, yl, _ = self._xy(-lam[::-1], phi[::-1])
        return np.stack([np.concatenate([xr, xl]), np.concatenate([yr, yl])], 1)

    def lonlat_grid(self, w, h, scale=1.0):
        """Longitude and latitude (degrees) under every pixel centre of a w x h frame drawn at `scale`."""
        xs = ((np.arange(w) + 0.5) / scale - self.cx) / self.R
        ys = -((np.arange(h) + 0.5) / scale - self.cy) / self.R
        X, Y = np.meshgrid(xs, ys)
        lam, phi, ok = inverse(X, Y, self.s, self.kappa)
        lon, lat = unrotate(lam, phi, self.lon0, self.lat0)
        return lon, lat, ok


def great_circle(lon1, lat1, lon2, lat2, n=96):
    """n points along the shorter great circle, in degrees."""
    a = np.array([np.cos(lat1 * D2R) * np.cos(lon1 * D2R), np.cos(lat1 * D2R) * np.sin(lon1 * D2R), np.sin(lat1 * D2R)])
    b = np.array([np.cos(lat2 * D2R) * np.cos(lon2 * D2R), np.cos(lat2 * D2R) * np.sin(lon2 * D2R), np.sin(lat2 * D2R)])
    w = np.arccos(np.clip(a @ b, -1, 1))
    t = np.linspace(0, 1, n)[:, None]
    if w < 1e-9:
        p = np.repeat(a[None], n, 0)
    else:
        p = (np.sin((1 - t) * w) * a + np.sin(t * w) * b) / np.sin(w)
    return np.arctan2(p[:, 1], p[:, 0]) / D2R, np.arcsin(np.clip(p[:, 2], -1, 1)) / D2R, w * EARTH_KM
