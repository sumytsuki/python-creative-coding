"""ETERNAL ROSE - a luminous ruby rose that grows and blooms out of ASCII characters.

Stems rise from the dark with a glowing tip, serrated leaves unfurl, the bud swells and its
spiral of cupped petals opens around a tight heart; golden dust spirals up around the bloom,
glowing petals drift down through pink and gold bokeh. 15 s loop, fades out in the last 0.5 s.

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
FADE = .5                           # closing fade (s) that joins the end back to the start
TAU = math.tau
F = 1500.0                          # focal length (px), camera at the origin looking +z
GOLDEN = math.pi * (3 - math.sqrt(5))

RAMP = " .:-=+*#%@"
EXTRA = "|/\\~,'`o^"
CHARS = RAMP + EXTRA
IDX = {c: i for i, c in enumerate(CHARS)}
LIGHT = np.array([-.35, .75, -.60]) / np.linalg.norm([-.35, .75, -.60])

RUBY = np.array([(.20, .00, .05), (1., .05, .24), (1., .60, .68)])          # ruby red -> hot pink
EDGE = np.array([1., .80, .86])
LEAF = np.array([(.02, .13, .07), (.10, .58, .30), (.58, .98, .66)])
STEM = np.array([(.03, .17, .09), (.16, .62, .36), (.62, .98, .70)])
GOLD = np.array([1., .78, .32])
GOLD_HI = np.array([1., .96, .76])


def smooth(e0, e1, x):
    u = np.clip((np.asarray(x, float) - e0) / (e1 - e0), 0, 1)
    return u * u * (3 - 2 * u)


def norm(v):
    return v / np.sqrt((v * v).sum(-1, keepdims=True) + 1e-12)


def palette(p, b):
    b = np.clip(b, 0, 1)[..., None]
    lo = p[0] + (p[1] - p[0]) * np.clip(b / .55, 0, 1)
    return lo + (p[2] - p[1]) * np.clip((b - .55) / .45, 0, 1)


def to_chars(b):
    return 1 + np.clip(np.clip(b, 0, 1) ** 1.1 * 9.2, 0, 8.99).astype(int)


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


# ------------------------------------------------------------------ the roses
class Rose:
    def __init__(self, base, head, lean, scale, delay, phase, petals, bloom, leaves):
        self.base, self.head = np.array(base, float), np.array(head, float)
        self.lean, self.sc, self.d, self.ph = np.array(lean, float), scale, delay, phase
        self.n, self.bloom, self.leaf_spots = petals, bloom, leaves

    # -- growth timeline: rise from the dark, then stay in full bloom until the end
    def stem_p(self, t):  return float(smooth(.3, 3.3, t - self.d))
    def leaf_p(self, t, j):  return float(smooth(0, 1.7, t - 1.3 - self.d - .45 * j))
    def bud_p(self, t):  return float(smooth(0, 1.1, t - 2.6 - self.d))
    def open_p(self, t):  return float(smooth(0, 4.6, t - 3.4 - self.d)) * self.bloom

    def frame(self, t):
        th = TAU * t / PERIOD
        sway = np.array([.045 * math.sin(2 * th + self.ph) + .015 * math.sin(3 * th + 2 * self.ph),
                         .010 * math.sin(4 * th + self.ph), .02 * math.sin(2 * th + self.ph + 1)])
        C = self.head + sway * self.sc
        A = norm(self.lean + np.array([.14 * math.sin(2 * th + self.ph + .6), 0, .06 * math.sin(3 * th + self.ph)]))
        e1 = norm(np.cross(A, [0, 0, 1.]))
        e2 = np.cross(A, e1)
        spin = .22 * math.sin(th + self.ph) + .06 * math.sin(2 * th)
        e1, e2 = math.cos(spin) * e1 + math.sin(spin) * e2, -math.sin(spin) * e1 + math.cos(spin) * e2
        return C, A, e1, e2

    def stem_curve(self, s, fr):
        C, A = fr[0], fr[1]
        p0, p3 = self.base, C - A * .10 * self.sc
        p1 = p0 + np.array([0, 1.1 * self.sc, 0])
        p2 = p3 - A * .9 * self.sc
        s = s[:, None]
        return (1 - s) ** 3 * p0 + 3 * (1 - s) ** 2 * s * p1 + 3 * (1 - s) * s * s * p2 + s ** 3 * p3


class Scene:
    def __init__(self):
        pygame.font.init()
        mono = 'consolas,dejavusansmono,couriernew,monospace'
        self.glyphs = GlyphCache(pygame.font.SysFont(mono, 11, bold=True))
        self.title_font = pygame.font.SysFont(mono, 22, bold=True)
        self.show_title = True
        self.surface = pygame.Surface((W, H))
        rng = np.random.default_rng(23)
        xs, ys = (np.arange(COLS) + .5) * CW, (np.arange(ROWS) + .5) * CH
        self.X, self.Y = np.meshgrid(xs, ys)
        self.roses = [
            Rose((.05, -2.3, 3.5), (.0, .12, 3.2), (0., 1., -.85), 1.05, 0.0, 0.0, 21, 1.0,
                 ((.34, 1), (.56, -1))),
            Rose((-.25, -3.0, 5.4), (-1.42, -.70, 5.2), (-.40, 1., -.95), .58, .8, 1.9, 17, .78, ((.40, -1),)),
            Rose((.30, -3.0, 5.5), (1.40, -.46, 5.3), (.42, 1., -.95), .52, 1.4, 3.3, 15, .45, ((.42, 1),)),
        ]
        self.pl, self.pw = np.linspace(0, 1, 34), np.linspace(-1, 1, 49)
        self.stem_s, self.stem_a = np.linspace(0, 1, 150), np.linspace(0, TAU, 10, endpoint=False)
        self.leaf_l, self.leaf_w = np.linspace(0, 1, 26), np.linspace(-1, 1, 11)
        self._build_background(rng)

    # ------------------------------------------------------------ background
    def _build_background(self, rng):
        yy = np.linspace(0, 1, H)[:, None, None]
        xx = np.linspace(-1, 1, W)[None, :, None]
        bg = np.array([.045, .020, .075]) * (1 - .55 * yy) + np.array([.010, .004, .016]) * yy
        bg = bg + np.exp(-(xx / .70) ** 2 - ((yy - .38) / .36) ** 2) * np.array([.090, .018, .070])
        self.bg = pygame.surfarray.make_surface((np.clip(bg, 0, 1) * 255 + .5).astype(np.uint8).transpose(1, 0, 2))
        n = 140
        self.stars = (rng.uniform(0, W, n), rng.uniform(0, H * .8, n), rng.integers(1, 4, n), rng.uniform(0, TAU, n))
        n = 22
        self.bokeh = dict(x=rng.uniform(0, W, n), y=rng.uniform(80, H * .85, n), r=rng.uniform(28, 85, n),
                          m=rng.integers(1, 3, n), ph=rng.uniform(0, TAU, n),
                          col=np.array([(1., .35, .60), (1., .75, .35), (.65, .35, 1.)])[rng.integers(0, 3, n)])
        n = 90
        self.grass = dict(x=np.sort(rng.uniform(-20, W + 20, n)), h=rng.uniform(60, 170, n), lean=rng.uniform(-.5, .5, n),
                          z=rng.uniform(5.0, 8.5, n), ph=rng.uniform(0, TAU, n), k=rng.integers(1, 3, n))
        n = 190
        self.dust = dict(a=rng.uniform(0, TAU, n), m=rng.choice([-2, -1, 1, 2], n), u=rng.random(n),
                         k=rng.integers(1, 3, n), r=rng.uniform(.45, 1.0, n), tw=rng.integers(3, 8, n),
                         ph=rng.uniform(0, TAU, n), gold=rng.random(n) < .7)
        n = 9
        self.fall = dict(x=rng.uniform(-1.6, 1.6, n), u=(np.arange(n) + rng.random(n) * .6) / n, z=rng.uniform(4.0, 6.5, n),
                         m=rng.integers(1, 3, (n, 3)), ph=rng.uniform(0, TAU, (n, 3)), s=rng.uniform(.8, 1.2, n))

    def _stars(self, th):
        x, y, m, ph = self.stars
        tw = .5 + .5 * np.sin(m * th * 2 + ph)
        b = .10 + .16 * tw
        ch = np.where(tw > .85, IDX['+'], IDX['.'])
        return x, y, np.full_like(x, 60.), ch, np.array([.85, .70, .95]) * b[:, None]

    def _grass(self, th):
        g = self.grass
        s = np.linspace(0, 1, 26)[None, :]
        sway = (14 * np.sin(g['k'] * th + g['ph']) + 6 * np.sin(3 * th + g['ph'] * 2))[:, None]
        x = g['x'][:, None] + (g['lean'][:, None] * g['h'][:, None] * .5 + sway) * s ** 1.6
        y = H + 4 - g['h'][:, None] * s
        dx, dy = np.gradient(x, axis=1), np.gradient(y, axis=1)
        ang = (np.degrees(np.arctan2(-dy, dx)) + 180) % 180
        ch = np.choose(np.digitize(ang, [30, 75, 105, 150]), [IDX['-'], IDX['/'], IDX['|'], IDX['\\'], IDX['-']])
        ch = np.where(s > .9, IDX["'"], ch)
        near = 1 - (g['z'][:, None] - 5) / 3.5
        b = (.16 + .28 * s) * (.55 + .45 * near)
        col = np.array([.12, .46, .28]) * b[..., None] + np.array([.05, .0, .04]) * s[..., None]
        z = np.broadcast_to(g['z'][:, None], x.shape)
        return x.ravel(), y.ravel(), z.ravel(), ch.ravel(), col.reshape(-1, 3)

    # ------------------------------------------------------------ shading helpers
    @staticmethod
    def _light(P, n):
        V = norm(-P)
        facing = (n * V).sum(-1)
        diff = (.5 + .5 * n @ LIGHT) ** 1.8
        spec = np.clip((n * norm(LIGHT + V)).sum(-1), 0, 1) ** 30
        rim = (1 - np.abs(facing)) ** 3
        return diff, spec, rim

    @staticmethod
    def _face_viewer(P, n):
        s = np.sign((n * -P).sum(-1, keepdims=True))
        return n * s, s[..., 0] > 0

    # ------------------------------------------------------------ plant parts (world-space points)
    def _stem(self, ro, fr, t):
        p = ro.stem_p(t)
        if p <= 0:
            return []
        s = self.stem_s[self.stem_s <= p]
        if len(s) < 3:
            return []
        Cs = ro.stem_curve(s, fr)
        T = norm(np.gradient(Cs, axis=0))
        N = norm(np.cross(T, [0, 0, 1.]))
        B = np.cross(T, N)
        a = self.stem_a
        rad = ro.sc * (.034 - .010 * s)[:, None, None]
        ring = np.cos(a)[None, :, None] * N[:, None] + np.sin(a)[None, :, None] * B[:, None]
        P = (Cs[:, None] + rad * ring).reshape(-1, 3)
        n = ring.reshape(-1, 3)
        diff, spec, rim = self._light(P, n)
        b = .8 * (.20 + .52 * diff + .25 * spec + .35 * rim)
        items = [(P, to_chars(b), palette(STEM, b))]
        # thorns: small hooked spikes along the stem
        k = np.arange(7)
        st = .12 + .11 * k
        st = st[st < p - .02]
        if len(st):
            base = ro.stem_curve(st, fr)
            side = np.where(np.arange(len(st)) % 2, 1., -1.)
            out = norm(N[(st * (len(s) - 1)).astype(int).clip(0, len(s) - 1)] * side[:, None] + np.array([0, .45, 0]))
            q = np.linspace(0, 1, 6)[None, :, None]
            Pt = (base[:, None] + out[:, None] * q * .07 * ro.sc + np.array([0, .03, 0]) * q * q * ro.sc).reshape(-1, 3)
            tip = np.broadcast_to(q[..., 0], (len(st), 6)).ravel()
            items.append((Pt, np.where(tip > .8, IDX['^'], IDX['+']), STEM[2] * (.35 + .4 * tip[:, None])))
        if p < 1:                                     # glowing growth tip
            items.append((Cs[-1:], np.array([IDX['@']]), GOLD_HI[None] * .95))
        return items

    def _leaflet(self, base, d, side_up, L, ph):
        Wd = norm(np.cross(d, side_up))
        Nl = np.cross(Wd, d)
        l, w = self.leaf_l[:, None], self.leaf_w[None, :]
        spine = base + L * (l[..., None] * d + (.14 * l * l)[..., None] * np.array([0, -1., 0]))
        teeth = 1 + .10 * np.sign(np.sin(l * 34 + ph))                       # serrated rose-leaf edge
        width = L * .30 * np.sin(np.pi * l ** .85) ** .9 * np.where(np.abs(w) > .8, teeth, 1)
        P = spine + (w * width)[..., None] * Wd + (.30 * np.abs(w) * width)[..., None] * Nl
        n = norm(np.cross(np.gradient(P, axis=0), np.gradient(P, axis=1)))
        n, front = self._face_viewer(P, n)
        P, n = P.reshape(-1, 3), n.reshape(-1, 3)
        diff, spec, rim = self._light(P, n)
        ll, ww = (q.ravel() for q in np.broadcast_arrays(l, w))
        vein = np.exp(-(ww / .09) ** 2) * .30 + .10 * (np.abs(((ll * 8 - np.abs(ww) * 2.5) % 1) - .5) < .08)
        ledge = np.exp(-((np.abs(ww) - 1) / .16) ** 2) * smooth(.04, .2, ll)
        b = .85 * ((.18 + .46 * diff) * (1 + vein) + .12 * spec + .26 * rim + .30 * ledge)
        return P, to_chars(b), palette(LEAF, b)

    def _leaves(self, ro, fr, t):
        out = []
        sp = ro.stem_p(t)
        th = TAU * t / PERIOD
        for j, (frac, side) in enumerate(ro.leaf_spots):
            g = ro.leaf_p(t, j)
            if g <= 0 or sp < frac + .05:
                continue
            base = ro.stem_curve(np.array([frac]), fr)[0]
            elev = math.radians(78 - 40 * g) + .06 * math.sin(2 * th + ro.ph + j)
            d = norm(np.array([side * math.cos(elev), math.sin(elev), -.25]))
            up = np.array([0, 0, 1.])
            L = .36 * ro.sc * g
            stalk = base + d * .22 * ro.sc * g
            s = np.linspace(0, 1, 14)[:, None]
            Ps = base + s * (stalk - base)
            out.append((Ps, np.full(len(Ps), IDX['-']), np.tile(STEM[1] * .8, (len(Ps), 1))))
            Wd = norm(np.cross(d, up))
            for k, (off, ang) in enumerate(((.0, 0.), (.45, .85), (.45, -.85))):   # three leaflets
                dd = norm(math.cos(ang * g) * d + math.sin(ang * g) * Wd * side)
                bp = base + d * .22 * ro.sc * g * (1 - off)
                out.append(self._leaflet(bp, dd, up, L * (1. if k == 0 else .82), ro.ph + k))
        return out

    def _cups(self, C, A, e1, e2, psi, r0, h0, L, alpha0, bend, delta, curl):
        """Petal surfaces in cylindrical coordinates around the flower axis: (n, nl, nw, 3)."""
        l, w = self.pl[None, :, None], self.pw[None, None, :]
        alpha = alpha0[:, None, None] + bend[:, None, None] * l ** 2 + curl[:, None, None] * np.abs(w) ** 2.5 * l
        Lw = L[:, None, None] * (.80 + .20 * np.sqrt(1 - w * w))
        dl = 1 / (len(self.pl) - 1)
        dr, dh = np.sin(alpha) * dl * Lw, np.cos(alpha) * dl * Lw
        r = r0[:, None, None] + np.cumsum(dr, 1) - dr[:, :1]
        h = h0[:, None, None] + np.cumsum(dh, 1) - dh[:, :1]
        ang = psi[:, None, None] + w * delta[:, None, None] * (.45 + .55 * smooth(0, .55, l))
        P = (C + A * h[..., None] + r[..., None] * (np.cos(ang)[..., None] * e1 + np.sin(ang)[..., None] * e2))
        return P

    def _petals(self, ro, fr, t):
        bud, op = ro.bud_p(t), ro.open_p(t)
        if bud <= .01:
            return []
        C, A, e1, e2 = fr
        sc = ro.sc * (.30 + .70 * bud)
        th = TAU * t / PERIOD
        N = ro.n
        k = np.arange(N)
        q = (k + 1) / N                                       # 0 = heart .. 1 = outermost petal
        o = smooth(0, 1, op * 1.6 - .6 * (1 - q))             # the outer petals open first
        breath = .04 * np.sin(2 * th + k * 1.3 + ro.ph) * o
        psi = k * GOLDEN + ro.ph
        r0 = sc * (.012 + .10 * q ** .8)
        h0 = -sc * .10 * q
        L = sc * (.15 + .38 * q ** .7)
        a_closed = .05 + .24 * q
        a_open = .12 + 1.05 * q ** 1.3
        alpha0 = a_closed + (a_open - a_closed) * o + breath
        bend = .10 + (.20 + .70 * q) * o
        delta = 1.75 - .70 * q
        curl = .25 + .55 * o
        P = self._cups(C, A, e1, e2, psi, r0, h0, L, alpha0, bend, delta, curl)
        nr = norm(np.cross(np.gradient(P, axis=1), np.gradient(P, axis=2)))
        n_v, front = self._face_viewer(P, nr)
        shp = P.shape[:-1]
        P, n_v = P.reshape(-1, 3), n_v.reshape(-1, 3)
        diff, spec, rim = self._light(P, n_v)
        ll = np.broadcast_to(self.pl[None, :, None], shp).ravel()
        wv = np.broadcast_to(self.pw[None, None, :], shp).ravel()
        qq = np.broadcast_to(q[:, None, None], shp).ravel()
        edge = (np.exp(-((ll - 1) / .07) ** 2) + .5 * np.exp(-((np.abs(wv) - 1) / .08) ** 2) * smooth(.3, .8, ll))
        ao = .22 + .78 * smooth(0, .80, ll) * (.40 + .60 * qq)              # deep shadow inside the rose
        vein = .05 * np.cos(wv * np.pi * 7) * ll
        pv = np.broadcast_to((.88 + .2 * np.sin(k * 2.3))[:, None, None], shp).ravel()
        b = 1.12 * ((.20 + .46 * diff) * ao * pv + .20 * rim * ao + .08 * spec + .34 * edge * (.5 + .5 * ao) + vein)
        col = palette(RUBY, b)
        col = col * (1 - .55 * np.clip(edge, 0, 1))[:, None] + EDGE * (.55 * np.clip(edge, 0, 1) * np.clip(b + .2, 0, 1))[:, None]
        items = [(P, to_chars(b), col)]
        # sepals: five green tips curling down under the head
        ks = np.arange(5)
        sp = smooth(0, 1, bud) * np.ones(5)
        Ps = self._cups(C, A, e1, e2, ks * TAU / 5 + ro.ph + .3, np.full(5, .05 * sc), np.full(5, -.08 * sc),
                        np.full(5, .26 * sc), .5 + 1.4 * smooth(0, .5, op) * sp, np.full(5, .8), np.full(5, .22), np.zeros(5))
        Ps = Ps.reshape(-1, 3)
        ns = norm(Ps - C)
        diff, spec, rim = self._light(Ps, ns)
        b = .25 + .45 * diff + .3 * rim
        items.append((Ps, to_chars(b), palette(LEAF, b)))
        return items

    # ------------------------------------------------------------ magic: dust and falling petals
    def _dust(self, fr, t, k_vis):
        if k_vis <= 0:
            return []
        d = self.dust
        th = TAU * t / PERIOD
        C, A = fr[0], fr[1]
        u = (d['u'] + d['k'] * t / PERIOD) % 1.0
        a = d['a'] + d['m'] * th
        r = d['r'] * (.75 + .5 * u)
        P = np.stack([C[0] + r * np.cos(a), C[1] - .45 + 1.5 * u, C[2] + .6 * r * np.sin(a)], -1)
        tw = .5 + .5 * np.sin(d['tw'] * th + d['ph'])
        b = np.sin(np.pi * u) ** .6 * (.50 + .60 * tw) * k_vis
        col = np.where(d['gold'][:, None], GOLD_HI[None], np.array([[1., .55, .75]])) * b[:, None]
        ch = np.where(b > .7, IDX['*'], np.where(b > .45, IDX['+'], np.where(b > .25, IDX["'"], IDX['.'])))
        keep = b > .05
        return [(P[keep], ch[keep], col[keep])]

    def _falling_petals(self, t, k_vis):
        if k_vis <= 0:
            return []
        f = self.fall
        th = TAU * t / PERIOD
        l = np.linspace(0, 1, 8)[:, None]
        w = np.linspace(-1, 1, 9)[None, :]
        out = []
        for i in range(len(f['x'])):
            z = f['z'][i]
            hh = 560 / F * z + .4
            u = (f['u'][i] + t / PERIOD) % 1.0
            pos = np.array([f['x'][i] * z / 4.6 + .25 * math.sin(f['m'][i, 0] * th + f['ph'][i, 0]),
                            hh - 2 * hh * u, z])
            a1 = f['m'][i, 1] * th + f['ph'][i, 1]
            a2 = f['m'][i, 2] * th + f['ph'][i, 2]
            ca, sa, cb, sb = math.cos(a1), math.sin(a1), math.cos(a2), math.sin(a2)
            R = np.array([[ca, 0, sa], [0, 1, 0], [-sa, 0, ca]]) @ np.array([[1, 0, 0], [0, cb, -sb], [0, sb, cb]])
            s = .12 * f['s'][i]
            width = np.sin(np.pi * l ** .8) * .7
            loc = np.stack([w * width * s + 0 * l, (l - .5) * 1.3 * s + 0 * w, .5 * (w * width) ** 2 * s + .3 * l * l * s], -1)
            P = pos + loc @ R.T
            n = norm(np.cross(np.gradient(P, axis=0), np.gradient(P, axis=1)))
            P, n = P.reshape(-1, 3), n.reshape(-1, 3)
            n, _ = self._face_viewer(P, n)
            diff, spec, rim = self._light(P, n)
            b = (.35 + .45 * diff + .25 * rim) * k_vis
            out.append((P, to_chars(b), palette(RUBY, b) * 1.05))
        return out

    # ------------------------------------------------------------ frame
    def _project(self, P):
        z = P[:, 2]
        return W / 2 + F * P[:, 0] / z, H / 2 - F * P[:, 1] / z, z

    def render(self, t):
        """Frame at time t. In the last half second the roses fade out, so t = 15 meets t = 0."""
        t = t % PERIOD
        fade = float(smooth(PERIOD - FADE, PERIOD, t))
        if fade <= 0:
            return self._render(t, True)
        full = self._render(t, True).copy()
        empty = self._render(t, False).copy()           # the same night, without the roses
        empty.set_alpha(int(round(255 * fade)))
        self.surface.blit(full, (0, 0))
        self.surface.blit(empty, (0, 0))
        return self.surface

    def _render(self, t, plants):
        th = TAU * t / PERIOD
        groups = [self._stars(th), self._grass(th)]
        glows = []
        if plants:
            for i, ro in enumerate(self.roses):
                fr = ro.frame(t)
                parts = self._stem(ro, fr, t) + self._leaves(ro, fr, t) + self._petals(ro, fr, t)
                if i == 0:
                    parts += self._dust(fr, t, float(smooth(.35, .9, ro.open_p(t))))
                for P, ch, col in parts:
                    groups.append((*self._project(P), ch, col))
                sx, sy, _ = self._project(fr[0][None] + fr[1][None] * .12 * ro.sc)
                glows.append((sx[0], sy[0], ro.sc, ro.bud_p(t), ro.open_p(t)))
            for P, ch, col in self._falling_petals(t, float(smooth(6.0, 8.0, t))):
                groups.append((*self._project(P), ch, col))

        chi = np.zeros((ROWS, COLS), int)
        fg = np.zeros((ROWS, COLS, 3))
        sx, sy, z, ch, col = (np.concatenate([g[i] for g in groups]) for i in range(5))
        cx, cy = (sx // CW).astype(int), (sy // CH).astype(int)
        ok = (cx >= 0) & (cx < COLS) & (cy >= 0) & (cy < ROWS)
        order = np.argsort(-z[ok], kind='stable')
        cell = (cy[ok] * COLS + cx[ok])[order]
        chi.reshape(-1)[cell] = ch[ok][order]
        fg.reshape(-1, 3)[cell] = col[ok][order]
        return self._compose(chi, fg, glows, th)

    def _compose(self, chi, fg, glows, th):
        X, Y = self.X[::4, ::4], self.Y[::4, ::4]
        haze = np.zeros(X.shape + (3,))
        b = self.bokeh
        bx = b['x'] + 30 * np.sin(b['m'] * th + b['ph'])
        by = b['y'] + 22 * np.cos(b['m'] * th + b['ph'])
        bb = .045 + .025 * np.sin(2 * b['m'] * th + b['ph'] * 2)
        for i in range(len(bx)):
            d = np.sqrt((X - bx[i]) ** 2 + (Y - by[i]) ** 2)
            disc = smooth(b['r'][i], b['r'][i] * .82, d) * (.75 + .25 * smooth(b['r'][i] * .5, b['r'][i], d))
            haze += disc[..., None] * b['col'][i] * bb[i]
        for x, y, sc, bud, bloom in glows:
            d2 = (X - x) ** 2 + (Y - y) ** 2
            haze += np.exp(-d2 / (2 * (230 * sc) ** 2))[..., None] * np.array([.26, .03, .10]) * (.3 * bud + .7 * bloom)
            haze += np.exp(-d2 / (2 * (90 * sc) ** 2))[..., None] * np.array([.16, .05, .06]) * bloom * (1 + .08 * math.sin(4 * th))
        haze += np.exp(-((Y - H) / 130) ** 2)[..., None] * np.array([.035, .012, .040])   # ground mist
        small = pygame.surfarray.make_surface((np.clip(haze, 0, 1) * 255).astype(np.uint8).transpose(1, 0, 2))
        self.surface.blit(self.bg, (0, 0))
        self.surface.blit(pygame.transform.smoothscale(small, (W, H)), (0, 0), special_flags=pygame.BLEND_ADD)
        cells = np.flatnonzero(chi)
        keys = self.glyphs.keys(chi.reshape(-1)[cells], fg.reshape(-1, 3)[cells] * 1.08)
        get, seq = self.glyphs.get, []
        for key, x, y in zip(keys.tolist(), (cells % COLS * CW).tolist(), (cells // COLS * CH).tolist()):
            surf, ox, oy = get(key)
            seq.append((surf, (x + ox, y + oy)))
        self.surface.blits(seq, doreturn=False)
        lum = fg.max(-1)
        bright = np.clip((lum - .45) * 1.5, 0, 1)[..., None] * fg
        glow = pygame.surfarray.make_surface((np.clip(bright, 0, 1) * 160).astype(np.uint8).transpose(1, 0, 2))
        glow = pygame.transform.smoothscale(glow, (COLS // 3, ROWS // 3))
        self.surface.blit(pygame.transform.smoothscale(glow, (W, H)), (0, 0), special_flags=pygame.BLEND_ADD)
        if self.show_title:
            title = self.title_font.render("E T E R N A L   R O S E", True, (255, 170, 190))
            handle = self.title_font.render("pythonwsumy", True, (255, 170, 190))
            for label, x in ((title, 44), (handle, W - 44 - handle.get_width())):
                label.set_alpha(125)
                self.surface.blit(label, (x, 44))
        return self.surface


def main():
    pygame.init()
    info = pygame.display.Info()
    scale = min(1.0, (info.current_h - 90) / H)
    view = (int(W * scale), int(H * scale))
    screen = pygame.display.set_mode(view)
    pygame.display.set_caption("ETERNAL ROSE  |  ASCII")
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
                    pygame.image.save(scene.surface, str(out / f"eternal_rose_{t:05.2f}.png"))
        dt = clock.tick(FPS) / 1000
        if not paused:
            t = (t + dt) % PERIOD
        frame = scene.render(t)
        screen.blit(pygame.transform.smoothscale(frame, view) if scale < 1 else frame, (0, 0))
        pygame.display.flip()


if __name__ == '__main__':
    main()
