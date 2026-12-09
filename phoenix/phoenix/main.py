"""PHOENIX - a firebird with blazing wings, sculpted from luminous ASCII characters.

Seen from the front, the phoenix hovers in a smoky night sky: its great wings are raised in a V
and beat slowly, their outer feathers burning with rising flame tongues and embers, while a long
fiery tail streams below it and sheds a falling curtain of golden sparks. 15 s seamless loop.

Run:  python main.py   (live preview, 1080x1120, 30 fps)
Keys: ESC quit | SPACE pause | H title on/off | S save PNG
"""
import math
from pathlib import Path

import numpy as np
import pygame

W, H = 1080, 1120
CW, CH = 6, 10                      # character cell in pixels -> 180 x 112 grid
COLS, ROWS = W // CW, H // CH
FPS = 30
PERIOD = 15.0
TAU = math.tau
CX, CY = W / 2, 495.0               # bird centre on screen
S = .82                             # model px -> screen px

RAMP = " .:-=+*#%@"
EXTRA = "|/\\'`,^!~v;"
CHARS = RAMP + EXTRA
IDX = {c: i for i, c in enumerate(CHARS)}
DIR = np.array([IDX['-'], IDX['/'], IDX['|'], IDX['\\']])
FLAME_SETS = [".`'", "':,", ":;^", "^*;", "*^#", "#*%", "%#@", "@%#"]
FEATHER = np.array([IDX[c] for c in " .':;+*#%@"])

FIRE_X = np.array([0, .30, .55, .80, 1.])
FIRE_C = np.array([(.22, .02, .03), (.80, .14, .04), (1., .45, .08), (1., .76, .30), (1., .96, .82)])
PEACH_X = np.array([0, .35, .70, 1.])
PEACH_C = np.array([(.16, .06, .04), (.58, .30, .17), (.97, .72, .52), (1., .93, .82)])

# timeline (seconds): the bird rises out of ashes, bottom to top; fades out in the last half second
FORM = (.15, 4.0)
FRONT = (965., -280.)                # screen y of the forming front at the start / end of FORM
BAND = 115.
FADE = .5
ASH = np.array([.46, .41, .38])

# wing geometry (model px, right wing; y up, origin at the body centre)
SHOULDER = (22., 45.)
ARM_LEN = 255.
D_A, D_DEG = [0, .25, .5, .7, .85, 1], [-128, -108, -84, -60, -34, -10]     # feather angle vs. arm
L_A, L_V = [0, .3, .6, .8, .9, 1], [150, 168, 200, 232, 240, 222]         # flight feather length


def smooth(e0, e1, x):
    u = np.clip((np.asarray(x, float) - e0) / (e1 - e0), 0, 1)
    return u * u * (3 - 2 * u)


def pal(c, xs, cs):
    c = np.clip(c, 0, 1)
    return np.stack([np.interp(c, xs, cs[:, k]) for k in range(3)], -1)


def fire(c):
    return pal(c, FIRE_X, FIRE_C)


def peach(c):
    return pal(c, PEACH_X, PEACH_C)


def to_chars(b):
    return 1 + np.clip(np.clip(b, 0, 1) ** 1.1 * 9.2, 0, 8.99).astype(int)


def dir_char(ang):
    return DIR[((np.degrees(ang) + 22.5) % 180 // 45).astype(int)]


def sample(tex, u, v):
    """Bilinear lookup in a periodic texture."""
    n = tex.shape[0]
    u0, v0 = np.floor(u).astype(int), np.floor(v).astype(int)
    fu, fv = u - u0, v - v0
    u0, v0 = u0 % n, v0 % n
    u1, v1 = (u0 + 1) % n, (v0 + 1) % n
    return (tex[v0, u0] * (1 - fu) * (1 - fv) + tex[v0, u1] * fu * (1 - fv)
            + tex[v1, u0] * (1 - fu) * fv + tex[v1, u1] * fu * fv)


class GlyphCache:
    """Pre-rendered anti-aliased glyph surfaces, keyed by character and 5-bit RGB colour."""
    def __init__(self, font):
        self.font, self.cache = font, {}

    def keys(self, chars, rgb):
        q = (np.clip(rgb, 0, 1) * 31.99).astype(np.int64)
        return chars * 32768 + q[:, 0] * 1024 + q[:, 1] * 32 + q[:, 2]

    def get(self, key):
        g = self.cache.get(key)
        if g is None:
            ch, q = CHARS[key >> 15], key & 32767
            col = tuple(int(c * 8.2) for c in ((q >> 10) & 31, (q >> 5) & 31, q & 31))
            surf = self.font.render(ch, True, col).convert_alpha()
            g = self.cache[key] = (surf, (CW - surf.get_width()) // 2, (CH - surf.get_height()) // 2)
        return g


class Scene:
    def __init__(self):
        pygame.font.init()
        mono = 'consolas,dejavusansmono,couriernew,monospace'
        self.glyphs = GlyphCache(pygame.font.SysFont(mono, 11, bold=True))
        self.title_font = pygame.font.SysFont(mono, 22, bold=True)
        self.show_title = True
        self.surface = pygame.Surface((W, H))
        rng = np.random.default_rng(11)
        xs, ys = (np.arange(COLS) + .5) * CW, (np.arange(ROWS) + .5) * CH
        self.X, self.Y = np.meshgrid(xs, ys)
        self.wf = TAU * 4 / PERIOD          # four slow, majestic wing beats per loop
        self.tf = TAU * 3 / PERIOD          # tail sway
        self.feather_rand = rng.random(64)
        self.cell_hash = rng.integers(0, 3, (ROWS, COLS))
        self.flame_lut = np.array([[IDX[c] for c in st] for st in FLAME_SETS])
        self._build_background(rng)
        self._build_particles(rng)
        r2 = np.random.default_rng(5)
        self.rand = r2.random((ROWS, COLS))
        n = 900                                               # ash swirling up while the bird forms
        self.ash = dict(r1=r2.random(n), r2=r2.random(n), r3=r2.random(n), w=r2.uniform(0, TAU, n))

    # ------------------------------------------------------------ static layers
    def _build_background(self, rng):
        yy = np.linspace(0, 1, H)[:, None, None]
        xx = np.linspace(-1, 1, W)[None, :, None]
        bg = np.array([.050, .040, .040]) * (1 - yy) ** 1.2 + np.array([.030, .014, .008]) * yy
        bg = bg * (1 - .45 * np.clip(xx * xx * .8 + (yy - .45) ** 2 * .9, 0, 1))
        self.bg = pygame.surfarray.make_surface((np.clip(bg, 0, 1) * 255 + .5).astype(np.uint8).transpose(1, 0, 2))
        n = 256                                               # periodic smoke texture (1/f noise)
        f = np.fft.fftfreq(n)
        fr = np.sqrt(f[:, None] ** 2 + f[None, :] ** 2)
        fr[0, 0] = 1
        spec = (rng.normal(size=(n, n)) + 1j * rng.normal(size=(n, n))) / fr ** 1.75
        spec[0, 0] = 0
        tex = np.real(np.fft.ifft2(spec))
        lo, hi = np.percentile(tex, [2, 98])
        self.smoke_tex = np.clip((tex - lo) / (hi - lo), 0, 1)
        self.HX, self.HY = self.X[::1, ::1], self.Y
        self.gx, self.gy = np.meshgrid(np.arange(4, W, 8.), np.arange(4, H, 8.))

    def _build_particles(self, rng):
        n = 900                                              # sparks falling from the tail
        self.fall = dict(s=.40 + .60 * rng.random(n) ** .55, u=rng.uniform(-.9, .9, n),
                         n=rng.integers(5, 8, n).astype(float), ph=rng.random(n),
                         vx=rng.normal(0, 16, n), v0=rng.uniform(10, 45, n), m=rng.integers(18, 40, n),
                         w=rng.uniform(0, TAU, n))
        n = 420                                               # embers rising from the burning wings
        self.rise = dict(a=.45 + .55 * rng.random(n) ** .6, side=np.where(rng.random(n) < .5, 1., -1.),
                         l=rng.uniform(.55, 1., n), n=rng.integers(8, 12, n).astype(float), ph=rng.random(n),
                         vx=rng.uniform(5, 40, n), vy=rng.uniform(55, 120, n), m=rng.integers(20, 45, n),
                         w=rng.uniform(0, TAU, n))

    # ------------------------------------------------------------ pose
    def _pose(self, t):
        th = TAU * np.asarray(t) / PERIOD
        sway = 12 * np.sin(th) + 4 * np.sin(2 * th + 1)
        bob = -10 * np.sin(self.wf * t - .8)
        roll = .035 * np.sin(th + .5)
        return sway, bob, roll

    def _screen(self, x, y, t):
        sway, bob, roll = self._pose(t)
        c, s = np.cos(roll), np.sin(roll)
        return CX + sway + S * (x * c - y * s), CY - S * (x * s + (y + bob) * c)

    def _theta(self, t, a):
        return .64 + .22 * np.sin(self.wf * t - 1.1 * a)

    def _arm(self, a, t):
        """Leading-edge point at fraction a of the wing (model px, right wing)."""
        a = np.asarray(a, float)[..., None]
        t = np.asarray(t, float)[..., None]
        g = (np.arange(24) + .5) / 24 * a
        psi = self._theta(t, g) + .22 - .50 * g
        da = a / 24
        return (SHOULDER[0] + ARM_LEN * (np.cos(psi) * da).sum(-1),
                SHOULDER[1] + ARM_LEN * (np.sin(psi) * da).sum(-1))

    def _axis(self, a, t, l, dshift, lscale):
        """Feather centre line: root on the arm, constant curvature (analytic integral)."""
        a2, l2 = a[..., None], l
        A0 = (self._theta(t, a) + np.radians(np.interp(a, D_A, D_DEG)) + dshift
              + .12 * np.sin(self.wf * t - 1.0 - 1.6 * a) * a)[..., None]
        c = np.interp(a, [0, .6, 1], [.15, .22, .38])[..., None] + 1e-3
        L = (np.interp(a, L_A, L_V) * lscale)[..., None]
        rx, ry = self._arm(a, t)
        x = rx[..., None] + L * (np.sin(A0 + c * l2) - np.sin(A0)) / c
        y = ry[..., None] + L * (np.cos(A0) - np.cos(A0 + c * l2)) / c
        return x, y, A0 + c * l2, L, a2

    # ------------------------------------------------------------ bird parts (model coords)
    def _feathers(self, side, t, nf, a0, a1, nl, nw, dshift, lscale, hw, depth0, kind):
        th = TAU * t / PERIOD
        a = np.linspace(a0, a1, nf)
        l = np.linspace(0, 1, nl)[None, :]
        cx, cy, ang, L, aa = self._axis(a, t, l, dshift, lscale)
        w = np.linspace(-1, 1, nw)
        prof = np.sqrt(np.clip(1 - l, 0, 1)) * (.45 + .55 * np.minimum(l * 5, 1))
        half = (hw * prof)[..., None] * np.where(w < 0, .65 * w, w)
        x = cx[..., None] - np.sin(ang)[..., None] * half
        y = cy[..., None] + np.cos(ang)[..., None] * half
        shp = x.shape
        ll = np.broadcast_to(l[..., None], shp)
        ww = np.broadcast_to(w, shp)
        A = np.broadcast_to(aa[..., None], shp)
        rf = np.broadcast_to(self.feather_rand[:nf, None, None], shp)
        stripe = .5 + .5 * np.sin(L[..., None] * ll / 3.4 - 2.4 * np.abs(ww) * hw / 6)
        shaft = np.exp(-(ww / .2) ** 2) * (ll < .93)
        edge = smooth(.7, 1, np.abs(ww))
        flick = .5 + .5 * np.sin(9 * th + 23 * A + 6 * ll)
        if kind == 'flight':
            b = .20 + .52 * smooth(0, .9, ll) + .16 * shaft - .20 * edge + .08 * (stripe - .5) + .12 * (rf - .5)
            heat = smooth(.66, 1, ll) * (.40 + .60 * A) + .95 * smooth(.40, .92, A) * smooth(.10, .80, ll)
            emit = 1.2 * smooth(.35, .85, A) * smooth(.40, 1, ll) + .45 * smooth(.85, 1, ll) * A
        elif kind == 'covert':
            b = .28 + .44 * smooth(0, .9, ll) + .14 * shaft - .18 * edge + .06 * (stripe - .5) + .06 * (rf - .5)
            heat = .75 * smooth(.6, 1, A) * (.4 + .6 * ll) + .25 * smooth(.75, 1, ll) * A
            emit = .8 * smooth(.6, 1, A) * smooth(.5, 1, ll)
        else:
            b = .42 + .32 * ll - .12 * edge + .05 * (stripe - .5) + .06 * (rf - .5)
            heat = .55 * smooth(.7, 1, A)
            emit = 0 * A
        heat = np.clip(heat * (.86 + .14 * flick), 0, 1)
        hh = heat ** 1.3
        col = (1 - hh)[..., None] * peach(b) * (.75 + .45 * b)[..., None] \
            + hh[..., None] * fire(.38 + .50 * b) * (.70 + .45 * b)[..., None]
        bc = np.clip(np.maximum(b, .72 * heat), 0, 1)
        ch = FEATHER[to_chars(bc * .85)]
        sa = np.broadcast_to(ang[..., None], shp)
        barb = sa + np.sign(ww) * .55                     # barbs angle off the shaft toward the tip
        if side < 0:
            sa, barb = np.pi - sa, np.pi - barb
        vane = (bc > .30) & (stripe > .22) & (np.abs(ww) < .72)
        if kind == 'flight':
            dc = dir_char(sa)
            ch = np.where(vane & (dc != DIR[0]), dc, ch)
        ch = np.where((shaft > .5) & (bc > .3) & (dir_char(sa) != DIR[0]), dir_char(sa), ch)
        depth = depth0 + .3 * (1 - A) + 0 * ll
        return (side * x).ravel(), y.ravel(), depth.ravel(), ch.ravel(), col.reshape(-1, 3), \
            (emit * heat).ravel(), sa.ravel()

    def _wing(self, side, t):
        out = [self._feathers(side, t, 24, .03, 1., 56, 9, 0., 1., 15., 4., 'flight'),
               self._feathers(side, t, 20, .02, .88, 24, 7, .12, .48, 14., 3., 'covert'),
               self._feathers(side, t, 24, 0., .80, 12, 5, .25, .22, 11., 2., 'marginal')]
        a = np.linspace(0, .9, 110)                              # bright leading edge
        ex, ey = self._arm(a, t)
        b = .62 + .2 * np.sin(a * 40)
        col = peach(b) * 1.05
        col = (1 - smooth(.6, .9, a))[:, None] * col + smooth(.6, .9, a)[:, None] * fire(.85 + 0 * a)
        out.append((side * ex, ey, np.full(a.shape, 1.5), FEATHER[to_chars(b * .9)], col, 0 * a, 0 * a))
        return [o[:6] for o in out]

    def _tail_line(self, s, u, t):
        """Tail point (model px). s: 0 at the body .. 1 at the tip; u: -1..1 across the plume."""
        tf = self.tf
        Lt = 440 * (.84 + .16 * (1 - np.abs(u)))
        cx = (-70 * s ** 2 + 30 * s * np.sin(2.4 * s - tf * t) + 12 * s ** 1.5 * np.sin(6 * s - 2 * tf * t + 1))
        env = (28 + 50 * smooth(0, .30, s)) * (1 - s) ** .75
        env = env * (1 + .22 * np.sin(9 * s - 3 * tf * t + 2.5 * np.sign(u)) * s)
        x = cx + u * env + 7 * s * np.sin(11 * s - 3 * tf * t + 5.3 * u)
        return x, -88 - Lt * s

    def _tail(self, t):
        th = TAU * t / PERIOD
        u = np.linspace(-1, 1, 33)[:, None]
        s = np.linspace(0, 1, 175)[None, :]
        x, y = self._tail_line(s, u, t)
        ang = np.arctan2(np.gradient(y, axis=1), np.gradient(x, axis=1))
        streak = .5 + .5 * np.sin(u * 10 + 3 * np.sin(6 * s - 3 * th))
        flow = .5 + .5 * np.sin(17 * s - 15 * th + 2 * u)
        core = np.exp(-(u / .7) ** 2)
        I = ((.50 + .50 * core) * (.55 + .25 * streak + .20 * flow) * (1 - s) ** .40
             * (1 - np.abs(u) ** 4) * (.6 + .4 * smooth(0, .06, s)))
        heat = np.clip(.50 + .55 * core * (1 - .6 * s) + .15 * flow - .25 * s, 0, 1)
        col = fire(heat) * (.55 + .70 * I)[..., None]
        ch = np.where(I > .55, FEATHER[to_chars(I)], np.where(streak > .6, dir_char(ang), FEATHER[to_chars(I * 1.15)]))
        keep = (I > .08).ravel()
        emit = .7 * I * smooth(.05, .2, s) * smooth(.8, .5, s) * (np.abs(u) > .55)
        return (x.ravel()[keep], y.ravel()[keep], np.full(keep.sum(), 5.), ch.ravel()[keep],
                col.reshape(-1, 3)[keep], emit.ravel()[keep])

    def _body(self, t):
        th = TAU * t / PERIOD
        v = np.linspace(0, 1, 70)[:, None]
        u = np.linspace(-1, 1, 25)[None, :]
        y = -100 + 175 * v
        hw = np.interp(v, [0, .15, .45, .75, .9, 1], [16, 32, 40, 32, 20, 16])
        x = u * hw
        cyl = np.sqrt(np.clip(1 - u * u, 0, 1))
        scales = .5 + .5 * np.sin(y / 5.5 + 7 * u * u)
        b = (.22 + .46 * cyl) * (.78 + .22 * scales) + .10 * smooth(.6, 1, v)
        heat = .85 * smooth(.35, 0, v) * (.85 + .15 * np.sin(8 * th + 20 * v))
        hh = heat ** 1.2
        col = (1 - hh)[..., None] * peach(b) * (.8 + .4 * b)[..., None] + hh[..., None] * fire(.5 + .5 * b)
        chev = np.sin((y + 9 * np.abs(u)) / 4.2) > .1
        bch = np.where(chev & (b > .3), np.where(u < 0, DIR[3], DIR[1]), FEATHER[to_chars(b * .7)])
        parts = [(x.ravel(), (y + 0 * u).ravel(), np.full(x.size, .5), bch.ravel(),
                  col.reshape(-1, 3), np.zeros(x.size))]
        r = np.linspace(0, 1, 9)[:, None]                         # head
        p = np.linspace(0, TAU, 40, endpoint=False)[None, :]
        hx, hy = 21 * r * np.cos(p), 98 + 23 * r * np.sin(p)
        bh = .45 + .45 * np.sqrt(1 - r * r) + .12 * (np.sin(p) * r) + 0 * p
        parts.append((hx.ravel(), hy.ravel(), np.full(hx.size, .2), to_chars(bh * .9).ravel(),
                      (peach(bh) * 1.05).reshape(-1, 3), np.zeros(hx.size)))
        q = np.linspace(0, 1, 8)[:, None]                         # beak
        k = np.linspace(-1, 1, 5)[None, :]
        bx, by = k * 6 * (1 - q), 92 - 20 * q + 0 * k
        parts.append((bx.ravel(), by.ravel(), np.full(bx.size, .1), np.full(bx.size, IDX['v']),
                      np.tile([1., .80, .38], (bx.size, 1)), np.zeros(bx.size)))
        ex = np.array([-9., 9.])
        parts.append((ex, np.array([102., 102.]), np.full(2, .05), np.full(2, IDX['@']),
                      np.array([[1., .97, .85]] * 2), np.zeros(2)))
        return parts

    # ------------------------------------------------------------ particles
    def _falling_sparks(self, t):
        p = self.fall
        age = (p['n'] * t / PERIOD + p['ph']) % 1.0
        T = PERIOD / p['n']
        tau = age * T
        te = t - tau
        x, y = self._tail_line(p['s'], p['u'] * .7, te)
        sx, sy = self._screen(x, y, te)
        sx = sx + p['vx'] * tau + 7 * np.sin(p['w'] + 3 * tau)
        sy = sy + p['v0'] * tau + .5 * 105 * tau * tau
        tw = .5 + .5 * np.sin(p['m'] * TAU * t / PERIOD + p['w'])
        k = (1 - age) ** .9 * smooth(0, .04, age) * (.45 + .55 * tw) * (.55 + .45 * p['s'])
        return sx, sy, k

    def _rising_embers(self, t):
        p = self.rise
        age = (p['n'] * t / PERIOD + p['ph']) % 1.0
        tau = age * PERIOD / p['n']
        te = t - tau
        a = p['a']
        cx, cy, _, _, _ = self._axis(a, te, p['l'][:, None], 0., 1.)
        x, y = p['side'] * cx[:, 0], cy[:, 0]
        sx, sy = self._screen(x, y, te)
        sx = sx + p['side'] * p['vx'] * tau + 9 * np.sin(p['w'] + 4 * tau)
        sy = sy - p['vy'] * tau + 12 * tau * tau
        tw = .5 + .5 * np.sin(p['m'] * TAU * t / PERIOD + p['w'])
        k = (1 - age) ** 1.4 * smooth(0, .05, age) * (.5 + .5 * tw) * smooth(.4, .8, a)
        return sx, sy, k

    # ------------------------------------------------------------ fields
    def _flame_field(self, E, th, bxc):
        """Flame tongues rising from the burning cells (cell grid)."""
        F = np.zeros_like(E)
        xi = np.arange(COLS)
        Lc = 2 + 16 * (.5 + .5 * (.40 * np.sin(xi * .23 + 3 * th + 1.3 * np.sin(xi * .071 - 2 * th))
                                  + .30 * np.sin(xi * .57 - 5 * th) + .30 * np.sin(xi * 1.13 + 7 * th)))
        out = np.sign(xi - bxc)                                # flames lean away from the body
        E = np.maximum(E, .7 * np.maximum(np.roll(E, 1, 1), np.roll(E, -1, 1)))
        for k in range(1, 19):
            sh = (1.2 * math.sin(.45 * k + 4 * th) + .9) * k / 7
            idx = np.clip((xi - np.round(sh * out)).astype(int), 0, COLS - 1)
            src = np.zeros_like(E)
            src[:-k] = E[k:][:, idx]
            F = np.maximum(F, src * np.clip(1 - k / Lc, 0, 1) ** .8)
        yi = np.arange(ROWS)[:, None]
        F *= .62 + .38 * np.sin(yi * .85 + 16 * th + 2.4 * np.sin(xi * .31 - 6 * th))
        return F

    def _smoke(self, px, py, th):
        sc = 1 / 5.0
        A = sample(self.smoke_tex, px * sc + 20 * math.cos(th), py * sc + 20 * math.sin(th))
        B = sample(self.smoke_tex, px * sc * 1.7 + 97 - 14 * math.cos(2 * th + 1), py * sc * 1.7 + 41 + 14 * math.sin(2 * th + 1))
        d = np.clip((.62 * A + .38 * B - .47) * 2.4, 0, 1) ** 1.3
        return d * (.15 + .85 * smooth(.62 * H, .02 * H, py))

    # ------------------------------------------------------------ frame
    def render(self, t):
        t = t % PERIOD
        th = TAU * t / PERIOD
        parts = self._wing(1, t) + self._wing(-1, t) + [self._tail(t)] + self._body(t)
        x, y, dep, ch, col, em = (np.concatenate([p[i] for p in parts]) for i in range(6))
        sx, sy = self._screen(x, y, t)
        cx, cy = (sx // CW).astype(int), (sy // CH).astype(int)
        ok = (cx >= 0) & (cx < COLS) & (cy >= 0) & (cy < ROWS)
        p = float(smooth(*FORM, t))
        vis = 1 - float(smooth(PERIOD - FADE, PERIOD, t))
        yf = FRONT[0] + (FRONT[1] - FRONT[0]) * p
        if p < 1:                                            # rising out of the ashes
            jit = self.rand[np.clip(cy, 0, ROWS - 1), np.clip(cx, 0, COLS - 1)]
            d = (sy - yf) / BAND + .6 * (jit - .5)
            ash = (d >= 0) & (d < .35)
            ok &= (d >= .35) | (ash & (jit > .40))
            hot = (d >= .35) & (d < 1)
            k = smooth(.35, 1, d[hot])
            ch, col, em = ch.copy(), col.copy(), em.copy()
            ch[ash] = np.where(jit[ash] > .8, IDX[':'], np.where(jit[ash] > .6, IDX[','], IDX['.']))
            col[ash] = ASH * (.45 + .55 * jit[ash])[:, None]
            col[hot] = (1 - k)[:, None] * fire(np.ones(hot.sum())) * 1.1 + k[:, None] * col[hot]
            ch[hot] = np.where(k < .3, IDX['*'], ch[hot])
            em[d < 1] = 0
        if vis < 1:
            col, em = col * vis, em * vis
        order = np.argsort(-dep[ok], kind='stable')
        cell = (cy[ok] * COLS + cx[ok])[order]
        chi = np.zeros(ROWS * COLS, int)
        fg = np.zeros((ROWS * COLS, 3))
        E = np.zeros(ROWS * COLS)
        chi[cell] = ch[ok][order]
        fg[cell] = col[ok][order]
        E[cell] = em[ok][order]
        chi, fg, E = chi.reshape(ROWS, COLS), fg.reshape(ROWS, COLS, 3), E.reshape(ROWS, COLS)
        lum = fg.max(-1)

        bxc = self._screen(0., 0., t)[0] / CW
        F = self._flame_field(np.clip((E - .12) / .5, 0, 1), th, bxc)
        fl = F > .10
        rep = fl & ((chi == 0) | (F > .30 + .28 * lum))
        lvl = np.clip(F[rep] * .9 * 7.99, 0, 7).astype(int)
        var = ((self.cell_hash[rep] + int(t * 12)) % 3)
        chi[rep] = self.flame_lut[lvl, var]
        fg[rep] = fire(.40 + .62 * F[rep]) * (.55 + .80 * F[rep])[:, None]
        tint = fl & ~rep
        fg[tint] = np.clip(fg[tint] + fire(np.full(tint.sum(), .7)) * F[tint, None] * .6, 0, 1)

        if 0 < p < 1:
            px, py, k = self._ash(t, yf, math.sin(math.pi * p) ** .6)
            gx, gy = (px // CW).astype(int), (py // CH).astype(int)
            m = (k > .08) & (gx >= 0) & (gx < COLS) & (gy >= 0) & (gy < ROWS)
            gx, gy, k, r3 = gx[m], gy[m], k[m], self.ash['r3'][m]
            free = chi[gy, gx] == 0
            gx, gy, k, r3 = gx[free], gy[free], k[free], r3[free]
            chi[gy, gx] = np.where(k > .6, IDX[':'], np.where(k > .35, IDX[','], IDX['.']))
            ember = (r3 > .82)[:, None]
            fg[gy, gx] = np.where(ember, fire(.6 + .3 * k), ASH) * (.35 + .75 * k)[:, None]
        sp = smooth(.0, .25, p) * vis
        for px, py, k in (self._falling_sparks(t), self._rising_embers(t)):
            k = k * sp
            sp = smooth(.7, 1, p) * vis
            o = np.argsort(k)
            px, py, k = px[o], py[o], k[o]
            gx, gy = (px // CW).astype(int), (py // CH).astype(int)
            m = (k > .06) & (gx >= 0) & (gx < COLS) & (gy >= 0) & (gy < ROWS)
            gx, gy, k = gx[m], gy[m], k[m]
            free = fg[gy, gx].max(-1) < .55 * k + .08
            gx, gy, k = gx[free], gy[free], k[free]
            chi[gy, gx] = np.where(k > .70, IDX['*'], np.where(k > .42, IDX["'"], np.where(k > .22, IDX[':'], IDX['.'])))
            fg[gy, gx] = fire(.50 + .50 * k) * (.35 + .80 * k)[:, None]

        bx, by = self._screen(0., 0., t)
        tips = [self._screen(*self._tip(sd, t), t) for sd in (1, -1)]
        tail_tip = self._screen(*self._tail_line(.95, 0., t), t)
        return self._compose(chi, fg, (bx, by), tips, tail_tip, th, (smooth(.1, .9, p) * vis, smooth(.65, 1, p) * vis))

    def _ash(self, t, yf, w):
        a = self.ash
        u = ((a['r1'] - .45 * t) % 1.0) ** 1.7               # dense near the front, drifting upward
        y = yf - 50 + (1160 - yf) * u
        hw = np.interp(y, [100, 400, 600, 1000], [470, 420, 160, 75])
        x = CX + (a['r2'] - .5) * 2 * hw + 25 * np.sin(a['w'] + 3 * t + y / 60)
        k = w * (1 - u) ** .5 * (.35 + .65 * a['r3']) * (1 - np.abs(2 * a['r2'] - 1) ** 1.5) * smooth(1150, 950, y)
        return x, y, k

    def _tip(self, side, t):
        cx, cy, _, _, _ = self._axis(np.array([.95]), t, np.array([[.85]]), 0., 1.)
        return side * cx[0, 0], cy[0, 0]

    def _compose(self, chi, fg, centre, tips, tail_tip, th, glow):
        X, Y = self.gx, self.gy
        bx, by = centre
        r2 = (X - bx) ** 2 + (Y - by) ** 2
        g0, g1 = glow
        haze = np.exp(-r2 / (2 * 330 ** 2))[..., None] * np.array([.20, .075, .022]) * g0
        haze += np.exp(-r2 / (2 * 120 ** 2))[..., None] * np.array([.10, .04, .01]) * g0
        for tx, ty in tips:
            haze += np.exp(-((X - tx) ** 2 + (Y - ty) ** 2) / (2 * 150 ** 2))[..., None] * np.array([.16, .06, .012]) * g1
        tx, ty = tail_tip
        haze += (np.exp(-((X - tx) / 80) ** 2) * smooth(ty - 120, ty + 60, Y) * smooth(H + 200, ty, Y))[..., None] \
            * np.array([.07, .028, .008]) * g0
        sm = self._smoke(X, Y, th)
        warm = np.exp(-r2 / (2 * 420 ** 2))
        haze += sm[..., None] * (np.array([.11, .10, .10]) + warm[..., None] * np.array([.16, .07, .025]) * (.25 + .75 * g0))
        small = pygame.surfarray.make_surface((np.clip(haze, 0, 1) * 255).astype(np.uint8).transpose(1, 0, 2))
        self.surface.blit(self.bg, (0, 0))
        self.surface.blit(pygame.transform.smoothscale(small, (W, H)), (0, 0), special_flags=pygame.BLEND_ADD)
        cells = np.flatnonzero(chi)
        keys = self.glyphs.keys(chi.reshape(-1)[cells], fg.reshape(-1, 3)[cells] * 1.06)
        get, seq = self.glyphs.get, []
        for key, x, y in zip(keys.tolist(), (cells % COLS * CW).tolist(), (cells // COLS * CH).tolist()):
            surf, ox, oy = get(key)
            seq.append((surf, (x + ox, y + oy)))
        self.surface.blits(seq, doreturn=False)
        lum = fg.max(-1)
        bright = np.clip((lum - .45) * 1.5, 0, 1)[..., None] * fg
        glow = pygame.surfarray.make_surface((np.clip(bright, 0, 1) * 140).astype(np.uint8).transpose(1, 0, 2))
        glow = pygame.transform.smoothscale(glow, (COLS // 3, ROWS // 3))
        self.surface.blit(pygame.transform.smoothscale(glow, (W, H)), (0, 0), special_flags=pygame.BLEND_ADD)
        if self.show_title:
            title = self.title_font.render("P H O E N I X", True, (240, 180, 120))
            handle = self.title_font.render("pythonwsumy", True, (240, 180, 120))
            for label, x in ((title, 44), (handle, W - 44 - handle.get_width())):
                label.set_alpha(130)
                self.surface.blit(label, (x, 44))
        return self.surface


def main():
    pygame.init()
    info = pygame.display.Info()
    scale = min(1.0, (info.current_h - 90) / H)
    view = (int(W * scale), int(H * scale))
    screen = pygame.display.set_mode(view)
    pygame.display.set_caption("PHOENIX  |  ASCII")
    scene, clock = Scene(), pygame.time.Clock()
    t, paused = 0.0, False
    while True:
        for e in pygame.event.get():
            if e.type == pygame.QUIT or (e.type == pygame.KEYDOWN and e.key == pygame.K_ESCAPE):
                pygame.quit()
                return
            if e.type == pygame.KEYDOWN:
                if e.key == pygame.K_SPACE:
                    paused = not paused
                elif e.key == pygame.K_h:
                    scene.show_title = not scene.show_title
                elif e.key == pygame.K_s:
                    out = Path(__file__).resolve().parent / 'outputs'
                    out.mkdir(exist_ok=True)
                    pygame.image.save(scene.surface, str(out / f"phoenix_{t:05.2f}.png"))
        dt = clock.tick(FPS) / 1000
        if not paused:
            t = (t + dt) % PERIOD
        frame = scene.render(t)
        screen.blit(pygame.transform.smoothscale(frame, view) if scale < 1 else frame, (0, 0))
        pygame.display.flip()


if __name__ == '__main__':
    main()
