import math

import numpy as np
import pygame

W, H = 1080, 1120
FPS = 30
PERIOD = 15.0
TAU = math.tau

WALK = 24.0
LZ = 2 * WALK
F = 640.0
HORIZON = 650.0
EYE = 1.65
NEAR, FADE, FAR = .55, 17.0, 26.0
CELL = 8

CHARS = " .:-=+*o%#@&()/\\|'~0"
IDX = {c: i for i, c in enumerate(CHARS)}
SIZES = np.array([6, 7, 8, 9, 10, 12, 14, 17, 20, 24, 30])
TONE = np.array([IDX[c] for c in ".:-=+*o%#@"])
FLOWER = np.array([IDX[c] for c in "*o%&*+@o"])
PETAL = np.array([IDX[c] for c in "()(/-'\\~"])

PINK = np.array([(.09, .03, .12), (.46, .15, .34), (.93, .43, .62), (1., .74, .84), (1., .95, .97)])
BARK = np.array([(.030, .020, .040), (.13, .085, .115), (.32, .21, .22), (.60, .42, .36), (.95, .76, .58)])
RED = np.array([(.10, .010, .025), (.42, .045, .045), (.88, .15, .08), (1., .42, .22), (1., .78, .55)])
STONE = np.array([(.020, .020, .050), (.085, .085, .150), (.23, .22, .33), (.52, .48, .60), (.95, .88, .92)])
GOLD = np.array([(.25, .07, .02), (.85, .34, .07), (1., .66, .24), (1., .88, .56), (1., .98, .86)])
MOON = np.array([(.30, .24, .40), (.58, .48, .64), (.86, .76, .84), (1., .96, .93), (1., 1., 1.)])
WARM = np.array([1., .50, .17])
FOG = np.array([.115, .075, .185])

def smooth(e0, e1, x):
    u = np.clip((np.asarray(x, float) - e0) / (e1 - e0), 0, 1)
    return u * u * (3 - 2 * u)

def ramp(p, b):
    b = np.clip(b, 0, 1) * (len(p) - 1)
    i = np.minimum(b.astype(int), len(p) - 2)
    return p[i] + (p[i + 1] - p[i]) * (b - i)[..., None]

def noise(rng, n, power, low=0):
    k = np.hypot(*np.meshgrid(np.fft.fftfreq(n) * n, np.fft.fftfreq(n) * n))
    amp = np.where(k > low, np.maximum(k, 1) ** -power, 0)
    f = np.fft.ifft2(amp * np.exp(1j * rng.uniform(0, TAU, (n, n)))).real
    return (f - f.mean()) / f.std()

def bezier(p, n):
    u = np.linspace(0, 1, n)[:, None]
    return (1 - u) ** 3 * p[0] + 3 * (1 - u) ** 2 * u * p[1] + 3 * (1 - u) * u * u * p[2] + u ** 3 * p[3]

def gust(t):
    return float(smooth(7.0, 9.6, t) * (1 - smooth(10.6, 14.0, t)))

class GlyphCache:
    def __init__(self, name):
        self.fonts = [pygame.font.SysFont(name, int(s), bold=True) for s in SIZES]
        self.cache = {}

    def blit(self, target, x, y, chars, rgb, size):
        q = (np.clip(rgb, 0, 1) * 31.99).astype(np.int64)
        f = np.digitize(np.broadcast_to(size, chars.shape), (SIZES[1:] + SIZES[:-1]) / 2)
        keys = (f * 32 + chars) * 32768 + q[:, 0] * 1024 + q[:, 1] * 32 + q[:, 2]
        seq = []
        for key, px, py in zip(keys.tolist(), np.rint(x).astype(int).tolist(), np.rint(y).astype(int).tolist()):
            g = self.cache.get(key)
            if g is None:
                col = tuple(int(c * 8.2) for c in ((key >> 10) & 31, (key >> 5) & 31, key & 31))
                surf = self.fonts[key >> 20].render(CHARS[(key >> 15) & 31], True, col).convert_alpha()
                g = self.cache[key] = (surf, surf.get_width() // 2, surf.get_height() // 2)
            seq.append((g[0], (px - g[1], py - g[2])))
        target.blits(seq, doreturn=False)

class Avenue:
    def __init__(self, rng):
        self.rng = rng
        self.limbs, pts, nrm = [], [], []
        for i in range(4):
            for side in (-1, 1):
                z0 = i * 6. + (1.5 if side > 0 else 4.5) + rng.uniform(-.5, .5)
                p, n = self._tree(side, z0)
                pts += p
                nrm += n
        self.P = np.concatenate(pts)
        self.N = np.concatenate(nrm)
        n = len(self.P)
        self.rank, self.tint = rng.random(n), rng.random(n)
        self.ch = FLOWER[rng.integers(0, len(FLOWER), n)]
        self.spin = rng.uniform(0, TAU, n)

        self.lanterns = np.array([(s * 2.55, 2.35, k * 6. + (4.5 if s > 0 else 1.5)) for k in range(8) for s in (-1, 1)])
        self.warm = self.lantern_light(self.P)
        self.gates = [10.0, 12.8, 10.0 + WALK, 12.8 + WALK]
        self._bark()
        self._repeat()

    def _repeat(self):
        step = np.array([0., 0., WALK])
        self.limbs += [(limb + step, r) for limb, r in self.limbs]
        self.P, self.bP = np.concatenate([self.P, self.P + step]), np.concatenate([self.bP, self.bP + step])
        for name in ('N', 'rank', 'tint', 'ch', 'spin', 'warm', 'bN', 'bG', 'bwarm', 'brank'):
            a = getattr(self, name)
            setattr(self, name, np.concatenate([a, a]))

    def lantern_light(self, P):
        w = np.zeros(len(P))
        for L in self.lanterns:
            dz = (P[:, 2] - L[2] + LZ / 2) % LZ - LZ / 2
            d2 = (P[:, 0] - L[0]) ** 2 + (P[:, 1] - L[1]) ** 2 + dz ** 2
            w += 1 / (1 + 1.1 * d2) ** 1.15
        return w

    def _tree(self, side, z0):
        rng = self.rng
        top = np.array([side * 3.75, 3.25, z0 + rng.uniform(-.4, .4)])
        trunk = bezier(np.array([(side * 4.25, -.1, z0), (side * (3.55 + rng.uniform(-.2, .3)), 1.1, z0 + rng.uniform(-.6, .6)),
                                 (side * (4.55 + rng.uniform(-.3, .2)), 2.1, z0 + rng.uniform(-.6, .6)), top]), 16)
        r = np.linspace(.36, .17, 16) + .16 * np.exp(-np.arange(16) / 1.6)
        self.limbs.append((trunk, r))
        nodes, radii, cost = [trunk[7:]], [r[7:]], [np.linspace(.4, 0, 9)]
        n = 46
        a = np.radians(rng.uniform(-8, 112, n))
        R = rng.uniform(3.35, 5.2, n) + .55 * smooth(40, 80, np.degrees(a))
        C = np.stack([side * R * np.cos(a), 1.95 + R * np.sin(a) * .95, z0 + rng.normal(0, 1.45, n)], -1)
        C = C[C[:, 1] > 1.75]
        C = C[np.argsort(((C - top) ** 2).sum(1))]
        pts, nrm = [], []
        for c in C:
            N, Rr, K = np.concatenate(nodes), np.concatenate(radii), np.concatenate(cost)
            d = np.sqrt(((N - c) ** 2).sum(1))
            j = int(np.argmin(d + .35 * K))
            a0, r0 = N[j], min(Rr[j] * .68, .12)
            mid = (a0 + c) / 2 + rng.normal(0, .12 * d[j] + .03, 3) + (0, .13 * d[j], 0)
            limb = bezier(np.array([a0, (a0 + mid) / 2 + rng.normal(0, .05, 3), mid, c]), 9)
            rr = np.linspace(r0, max(.014, r0 * .3), 9)
            self.limbs.append((limb, rr))
            nodes.append(limb[3:])
            radii.append(rr[3:])
            cost.append(K[j] + d[j] * np.linspace(.35, 1, 6))
            m = int(rng.integers(95, 165))
            v = rng.normal(0, 1, (m, 3))
            v /= np.sqrt((v * v).sum(1, keepdims=True))
            rad = rng.uniform(.34, .62) * rng.random((m, 1)) ** .42
            pts.append(c + v * rad * (1.12, .78, 1.12))
            nrm.append(v)
            m = 46
            w = rng.normal(0, 1, (m, 3))
            w /= np.sqrt((w * w).sum(1, keepdims=True))
            pts.append(limb[rng.integers(3, 9, m)] + w * rng.uniform(.05, .26, (m, 1)))
            nrm.append(w)
        return pts, nrm

    def _bark(self):
        rng = self.rng
        P, N, G = [], [], []
        for limb, r in self.limbs:
            if r[0] < .05:
                continue
            length = np.sqrt((np.diff(limb, axis=0) ** 2).sum(1)).sum()
            n = int(min(900, 1500 * length * r.mean() + 12))
            u = rng.uniform(0, len(limb) - 1.001, n)
            i = u.astype(int)
            f = (u - i)[:, None]
            c = limb[i] * (1 - f) + limb[i + 1] * f
            T = limb[i + 1] - limb[i]
            T /= np.sqrt((T * T).sum(1, keepdims=True)) + 1e-9
            e = np.cross(T, (0., 0., 1.))
            e /= np.sqrt((e * e).sum(1, keepdims=True)) + 1e-9
            g = np.cross(T, e)
            a = rng.uniform(0, TAU, n)[:, None]
            v = np.cos(a) * e + np.sin(a) * g
            v = v * np.where(v[:, 2:] > 0, -1, 1)
            P.append(c + v * (r[i] * (1 - f[:, 0]) + r[i + 1] * f[:, 0])[:, None])
            N.append(v)
            G.append(np.where(np.abs(T[:, 1]) > .75, IDX['|'], np.where(T[:, 0] * T[:, 1] > 0, IDX['/'], IDX['\\'])))
        self.bP, self.bN, self.bG = np.concatenate(P), np.concatenate(N), np.concatenate(G)
        self.bwarm = self.lantern_light(self.bP)
        self.brank = rng.random(len(self.bP))

class Scene:
    def __init__(self):
        pygame.font.init()
        mono = 'consolas,dejavusansmono,couriernew,monospace'
        self.glyphs = GlyphCache(mono)
        self.title_font = pygame.font.SysFont(mono, 22, bold=True)
        self.show_title = True
        self.surface = pygame.Surface((W, H))
        self.low = pygame.Surface((W // 4, H // 4))
        rng = np.random.default_rng(21)
        self.av = Avenue(rng)
        gx, gy = np.meshgrid((np.arange(W // CELL) + .5) * CELL, (np.arange(H // CELL) + .5) * CELL)
        self.px, self.py = gx, gy
        self.tex = noise(rng, 256, 1.5, 1)
        fx, fy = np.meshgrid((np.arange(W // 8) + .5) * 8, HORIZON + 6 + (np.arange(int((H - HORIZON) // 11)) + .5) * 11)
        self.fx, self.fy = fx.ravel(), fy.ravel()
        mx, my = np.meshgrid(np.arange(-27, 28) * 6., np.arange(-19, 20) * 9.)
        self.mx, self.my = mx.ravel(), my.ravel()
        n = 150
        self.stars = (rng.uniform(0, W, n), rng.uniform(0, HORIZON - 60, n), rng.integers(1, 5, n), rng.uniform(0, TAU, n))

        n = 7500
        x = np.where(rng.random(n) < .86, rng.choice([-1, 1], n) * (1.75 + rng.gamma(1.7, .75, n)), rng.uniform(-1.9, 1.9, n))
        self.fP = np.stack([x, np.zeros(n) + .01, rng.uniform(0, WALK, n)], -1)
        self.fP = np.concatenate([self.fP, self.fP + (0, 0, WALK)])
        self.fwarm = self.av.lantern_light(self.fP)
        self.frank, self.fch = np.tile(rng.random(n), 2), np.tile(PETAL[rng.integers(0, 8, n)], 2)

        n = 12000
        self.air = dict(r=.35 + 4.4 * np.sqrt(rng.random(n)), a=rng.uniform(0, TAU, n), z=rng.uniform(0, WALK, n),
                        y=rng.random(n), k=rng.integers(1, 3, n), ph=rng.uniform(0, TAU, n), m=rng.integers(2, 5, n),
                        x=rng.uniform(-4.2, 4.2, n), calm=np.arange(n) < 1100, spin=rng.integers(5, 13, n), rank=rng.random(n))

    def _camera(self, t):
        ph = TAU * t / PERIOD
        self.cam = np.array([.42 * math.sin(ph + .4), EYE + .04 * math.sin(3 * ph), WALK * t / PERIOD])
        self.cx = W / 2 - 22 * math.cos(ph + .4)
        self.g = gust(t)
        self.ph = ph

    def _warp(self, P):
        x, y, z = P[..., 0], P[..., 1], P[..., 2]
        high = smooth(1.8, 5.2, y)
        sway = (.035 + .10 * self.g) * np.sin(3 * self.ph + 2 * TAU * z / WALK + .5 * y) * high
        side = np.tanh(x * 1.4)
        far = np.clip((z - self.cam[2] + 1.) % LZ - 8., 0, 30)
        out = (1.5 * self.g + .075 * far) * high * np.exp(-np.abs(x) / 3.2)
        return x + sway + side * out, y + (.75 * self.g + .125 * far) * high + .4 * sway

    def _view(self, x, y, zw):
        z = (zw - self.cam[2] + 1.) % LZ - 1.
        s = F / np.maximum(z, .05)
        return self.cx + (x - self.cam[0]) * s, HORIZON - (y - self.cam[1]) * s, z

    @staticmethod
    def _lit(z):
        return .30 + .95 * smooth(21, 12, z)

    def _haze(self, col, z):
        f = 1 - np.exp(-(z / 22.) ** 1.7)
        return col * (1 - f[..., None]) + FOG * 1.5 * f[..., None]

    def _blossoms(self):
        a = self.av
        z = (a.P[:, 2] - self.cam[2] + 1.) % LZ - 1.
        i = np.flatnonzero((z > 2.2) & (z < FAR) & (a.rank < np.clip(1.25 - z / 34, .3, 1) * smooth(FAR, FADE, z)))
        x, y = self._warp(a.P[i])
        sx, sy, z = self._view(x, y, a.P[i, 2])
        ok = (sx > -20) & (sx < W + 20) & (sy > -20) & (sy < H)
        i, sx, sy, z = i[ok], sx[ok], sy[ok], z[ok]
        n = a.N[i]
        inward = np.clip(-.55 * n[:, 0] * np.sign(a.P[i, 0]) - .75 * n[:, 1], 0, 1)
        moon = np.clip(.55 * n[:, 1] + .45 * np.abs(n[:, 2]) + .25, 0, 1)
        warm = a.warm[i] * self._lit(z) * (.45 + .9 * inward)
        b = .24 + .30 * moon + .22 * a.tint[i] + .50 * np.clip(warm, 0, .9)
        col = ramp(PINK, b) + WARM * (warm * .62)[:, None] * (.35 + .65 * a.tint[i])[:, None]
        size = np.clip(.125 * F / z, 6, 20)
        return i, sx, sy, z, col, size

    def _flowers(self, i, sx, sy, z, col):
        near = np.flatnonzero((z < 5.8 + 3.2 * self.av.rank[i]) & (self.av.rank[i] < .85))
        if not len(near):
            return None
        j, s = i[near], F / z[near]
        a = self.av.spin[j][:, None] + np.arange(5) * TAU / 5
        tilt = (.55 + .45 * np.abs(self.av.N[j, 2]))[:, None]
        r = (.064 * s)[:, None]
        x, y = sx[near][:, None] + r * np.cos(a), sy[near][:, None] + r * np.sin(a) * tilt
        c = np.repeat(np.clip(col[near] * 1.06 + .03, 0, 1), 5, 0)
        size = np.clip(.098 * s, 6, 17)
        petals = (x.ravel(), y.ravel(), np.repeat(z[near], 5), np.full(x.size, IDX['o']), c, np.repeat(size, 5))
        heart = (sx[near], sy[near], z[near] - .01, np.full(len(near), IDX['*']),
                 np.tile([1., .80, .38], (len(near), 1)) * np.clip(col[near].max(1), .45, 1)[:, None], size * .85)
        return near, petals, heart

    def _bark_glyphs(self):
        a = self.av
        z = (a.bP[:, 2] - self.cam[2] + 1.) % LZ - 1.
        i = np.flatnonzero((z > 1.2) & (z < FAR) & (a.brank < np.clip(7 / z, .12, 1) * smooth(FAR, FADE, z)))
        x, y = self._warp(a.bP[i])
        sx, sy, z = self._view(x, y, a.bP[i, 2])
        n = a.bN[i]
        warm = a.bwarm[i] * self._lit(z)
        toward = np.clip(-n[:, 0] * np.sign(a.bP[i, 0]) * .8 + .35, 0, 1)
        b = .12 + .16 * toward + 1.0 * warm * toward + .08 * a.brank[i]
        col = ramp(BARK, b) + WARM * (.20 * warm * toward)[:, None]
        return sx, sy, z - .06, a.bG[i], self._haze(col, z), np.clip(.085 * F / z, 6, 14)

    def _carpet(self):
        z = (self.fP[:, 2] - self.cam[2] + 1.) % LZ - 1.
        i = np.flatnonzero((z > 1.) & (z < FAR) & (self.frank < np.clip(9 / z, .15, 1) * smooth(FAR, FADE, z)))
        sx, sy, z = self._view(self.fP[i, 0], self.fP[i, 1], self.fP[i, 2])
        warm = self.fwarm[i] * self._lit(z)
        col = ramp(PINK, .28 + .28 * self.frank[i] + 1.1 * warm) + WARM * (.5 * warm)[:, None]
        return sx, sy, z, self.fch[i], self._haze(col * .85, z), np.clip(.075 * F / z, 6, 16)

    def _air(self, t):
        d = self.air
        blow = float(smooth(6.6, 14.2, t))
        z = (d['z'] - self.cam[2] - WALK * blow) % WALK
        fall = (d['y'] - d['k'] * t / PERIOD) % 1
        x0 = d['x'] + .45 * np.sin(d['m'] * self.ph + d['ph'])
        y0 = 6. * fall
        a = d['a'] + TAU * blow * 1.0 + .5 * np.sin(d['m'] * self.ph)
        r = d['r'] * (1 - .30 * self.g)
        mixr = np.where(d['calm'], self.g, 1.)
        x = x0 * (1 - mixr) + r * np.cos(a) * mixr
        y = y0 * (1 - mixr) + (2.1 + .85 * r * np.sin(a)) * mixr
        show = np.where(d['calm'], smooth(0, .06, fall) * smooth(1, .94, fall) * (1 - self.g) + self.g, smooth(0, .35, self.g * 1.35 - d['rank']))
        show = show * smooth(NEAR, 1.1, z) * smooth(WALK, WALK - 5, z)
        i = np.flatnonzero((show > .08) & (y > .05))
        z = z[i]
        s = F / z
        sx, sy = self.cx + (x[i] - self.cam[0]) * s, HORIZON - (y[i] - self.cam[1]) * s
        turn = d['spin'][i] * self.ph + d['ph'][i]
        flat = np.abs(np.sin(turn))
        ch = PETAL[(turn / TAU * 8).astype(int) % 8]
        warm = np.exp(-((np.abs(x[i]) - 2.5) / 1.2) ** 2) * np.exp(-((y[i] - 2.3) / 1.6) ** 2)
        col = ramp(PINK, .52 + .36 * flat + .15 * warm) + WARM * (.22 * warm * self._lit(z))[:, None]
        return sx, sy, z, ch, self._haze(col * show[i][:, None], z * .7), np.clip((.095 + .03 * self.g) * s, 6, 30)

    def _paint(self, bl, t):
        x, y = self.px, self.py
        self.moon = (self.cx, HORIZON - 116 - 46 * self.g, 90 * (1 + .55 * self.g))
        mx, my, mr = self.moon
        up = np.clip((HORIZON - y) / HORIZON, 0, 1)[..., None]
        sky = np.array([.105, .055, .165]) * (1 - up) + np.array([.012, .016, .055]) * up
        d = np.hypot(x - mx, y - my)
        sky = sky + np.exp(-d / (mr * 1.9))[..., None] * np.array([.46, .30, .42]) * (.75 + .35 * self.g)
        sky = sky + (np.array([.50, .41, .50]) - sky) * smooth(mr + 5, mr - 5, d)[..., None]
        i, sx, sy, z, col, size = bl
        cx, cy = (sx // CELL).astype(int), (sy // CELL).astype(int)
        ok = (cx >= 0) & (cx < W // CELL) & (cy >= 0) & (cy < H // CELL)
        cell = cy[ok] * (W // CELL) + cx[ok]
        w = (np.clip(.13 * F / z[ok], 5, 40) / CELL) ** 2 * .55
        near = w * np.exp(-z[ok] / 7.)
        n = (W // CELL) * (H // CELL)
        shape = (H // CELL, W // CELL)
        cover = np.bincount(cell, w, n).reshape(shape)
        wn = np.bincount(cell, near, n).reshape(shape)
        rgb = np.stack([np.bincount(cell, near * col[ok, c], n).reshape(shape) for c in range(3)], -1)

        def blur(a):
            p = np.pad(a, [(1, 1), (1, 1)] + [(0, 0)] * (a.ndim - 2), mode='edge')
            p = (p[:-2] + 2 * p[1:-1] + p[2:]) / 4
            return (p[:, :-2] + 2 * p[:, 1:-1] + p[:, 2:]) / 4
        cover, wn, rgb = blur(blur(cover)), blur(blur(wn)), blur(blur(rgb))
        alpha = (1 - np.exp(-1.1 * cover))[..., None]
        img = sky * (1 - alpha * .93) + rgb / (wn[..., None] + 1e-6) * .40 * alpha
        self.alpha = alpha[..., 0]

        row = np.clip(((2 * HORIZON - y) / CELL).astype(int), 0, shape[0] - 1)
        wob = np.rint(1.2 * np.sin(y * .21 + 5 * self.ph) * np.clip((y - HORIZON) / 160, 0, 1)).astype(int)
        colm = np.clip((x // CELL).astype(int) + wob, 0, shape[1] - 1)
        zf = self.cam[1] * F / np.maximum(y - HORIZON, 3)
        xf = (x - self.cx) / F * zf + self.cam[0]
        wet = smooth(2.15, 1.7, np.abs(xf))
        ground = np.array([.030, .022, .060]) + FOG * smooth(6, 30, zf)[..., None] * .9
        ripple = .30 + .70 * (.5 + .5 * np.sin(y * .42 + 2.2 * np.sin(x * .021 + 3 * self.ph) + 7 * self.ph)) ** 1.5
        ground = ground + (np.minimum(img[row, colm], (.62, .46, .60)) * ripple[..., None] * (.42 * wet * smooth(0, 26, y - HORIZON) + .05)[..., None])
        self.ground = ground
        return np.where((y > HORIZON)[..., None], ground, img)

    def _open(self, x, y):
        return self.alpha[np.clip((y // CELL).astype(int), 0, H // CELL - 1),
                          np.clip((x // CELL).astype(int), 0, W // CELL - 1)] < .4

    def _draw_moon(self):
        mx, my, mr = self.moon
        k = mr / 92
        ok = (np.hypot(self.mx, self.my) < mr - 3) & self._open(mx + self.mx, my + self.my) & (my + self.my < HORIZON)
        x, y = self.mx[ok], self.my[ok]
        u, v = (x / mr * 24).astype(int) % 256, (y / mr * 24).astype(int) % 256
        b = .95 - .38 * smooth(-.3, 1.2, self.tex[v, u]) - .16 * (np.hypot(x, y) / mr) ** 4
        self.glyphs.blit(self.surface, mx + x, my + y, TONE[np.clip(b * 11, 0, 9).astype(int)], ramp(MOON, b), 9)

    def _stars(self):
        x, y, m, ph = self.stars
        b = .25 + .55 * (.5 + .5 * np.sin(m * 2 * self.ph + ph))
        ok = (np.hypot(x - self.moon[0], y - self.moon[1]) > self.moon[2] * 1.5) & self._open(x, y)
        self.glyphs.blit(self.surface, x[ok], y[ok], np.where(b > .7, IDX['+'], IDX['.'])[ok],
                         (np.array([.85, .82, 1.]) * b[:, None])[ok], 9)

    def _draw_path(self):
        x, y = self.fx, self.fy
        z = self.cam[1] * F / (y - HORIZON)
        xw = (x - self.cx) / F * z + self.cam[0]
        zw = (z + self.cam[2]) % WALK
        row = np.floor(zw / .8)
        off = np.where(row % 2 == 0, 0., .5)
        u, v = (xw / .95 + off) % 1, (zw / .8) % 1
        edge = np.minimum(np.minimum(u, 1 - u) * .95, np.minimum(v, 1 - v) * .8)
        joint = smooth(.02 + .003 * z, .06 + .010 * z, edge)
        stone = (np.sin(row * 12.9 + np.floor(xw / .95 + off) * 78.2) * 437.5) % 1
        inside = smooth(2.1, 1.95, np.abs(xw))
        g = self.ground[np.clip((y // CELL).astype(int), 0, H // CELL - 1), np.clip((x // CELL).astype(int), 0, W // CELL - 1)]
        warm = np.zeros_like(x)
        for L in self.av.lanterns:
            dz = (L[2] - self.cam[2] + 1.) % LZ - 1.
            if .3 < dz < 24:
                lx = self.cx + (L[0] * .86 - self.cam[0]) * F / dz
                ly = HORIZON + (L[1] + self.cam[1]) * .62 * F / dz
                warm += self._lit(dz) * np.exp(-np.abs(x - lx) / (6 + 85 / dz)) * np.exp(-((y - ly) / (340 / dz + 22)) ** 2)
                d2 = (xw - L[0]) ** 2 + (z - dz) ** 2
                warm += .42 * self._lit(dz) / (1 + 1.6 * d2)
        b = (.12 + .30 * stone + 1.5 * g.max(-1)) * (.10 + .90 * joint)
        col = ramp(STONE, b) * .70 + g * (1.4 + 1.5 * stone)[:, None] * joint[:, None] + WARM * (warm * (.30 + .70 * joint) * 1.0)[:, None]
        lum = col.max(-1)
        ok = (inside > .3) & (lum > .06) & (z < 34) & (joint > .35)
        ch = TONE[np.clip(lum * 9, 0, 8).astype(int)]
        fade = np.exp(-(z / 26) ** 2)[:, None]
        col = col * fade + FOG * 1.2 * (1 - fade)
        self.glyphs.blit(self.surface, x[ok], y[ok], ch[ok], (col * inside[:, None])[ok], 9)

    def _limb_solids(self):
        out = []
        for limb, r in self.av.limbs:
            z0 = (limb[:, 2].mean() - self.cam[2] + 1.) % LZ - 1.
            if not 2.2 < z0 < FAR - 1:
                continue
            x, y = self._warp(limb)
            z = z0 + limb[:, 2] - limb[:, 2].mean()
            if z.min() < .6 or r[0] * F / z0 < 1.1:
                continue
            s = F / z
            sx, sy = self.cx + (x - self.cam[0]) * s, HORIZON - (y - self.cam[1]) * s
            if sx.max() < -30 or sx.min() > W + 30 or sy.max() < -30:
                continue
            fade = float(smooth(FAR - 1, FADE, z0))
            dx, dy = np.gradient(sx), np.gradient(sy)
            m = np.hypot(dx, dy) + 1e-6
            wd = np.maximum(r * s, .6) * fade
            L = np.stack([sx - dy / m * wd, sy + dx / m * wd], -1)
            R = np.stack([sx + dy / m * wd, sy - dx / m * wd], -1)[::-1]
            col = self._haze(np.array([[.050, .030, .055]]), np.array([z0]))[0]
            out.append((float(z.mean()), lambda p=np.concatenate([L, R]).tolist(), c=tuple((col * 255).astype(int).tolist()):
                        pygame.draw.polygon(self.surface, c, p)))
        return out

    def _gate_solids(self):
        out = []
        for gz in self.av.gates:
            z = (gz - self.cam[2] + 1.) % LZ - 1.
            if .7 < z < 18:
                out.append((z, lambda z=z: self._fade_gate(z)))
        return out

    def _fade_gate(self, z):
        fade = float(smooth(18, 11, z))
        behind = self.surface.copy() if fade < 1 else None
        self._gate(z)
        if behind:
            behind.set_alpha(int(round(255 * (1 - fade))))
            self.surface.blit(behind, (0, 0))

    def _gate(self, z):
        s = F / z
        lit = float(self._lit(np.array(z)))
        step = max(6.5, min(11, 46 / z))

        def shape(poly, shade):
            p = np.array(poly, float)
            p = np.stack([self.cx + (p[:, 0] - self.cam[0]) * s, HORIZON - (p[:, 1] - self.cam[1]) * s], -1)
            lo, hi = np.maximum(p.min(0), (-20, -20)), np.minimum(p.max(0), (W + 20, H + 20))
            if (hi <= lo).any():
                return
            under = self._haze(np.array([[.26, .030, .035]]) * (.55 + .5 * lit), np.array([z]))[0]
            pygame.draw.polygon(self.surface, tuple(int(v) for v in np.clip(under, 0, 1) * 255), p.tolist())

            o = p[0]
            gx = np.arange(math.ceil((lo[0] - o[0]) / step), (hi[0] - o[0]) / step) * step + o[0]
            gy = np.arange(math.ceil((lo[1] - o[1]) / (step * 1.25)), (hi[1] - o[1]) / (step * 1.25)) * step * 1.25 + o[1]
            if not len(gx) or not len(gy):
                return
            X, Y = (a.ravel() for a in np.meshgrid(gx, gy))
            inside = np.zeros(len(X), bool)
            for (x1, y1), (x2, y2) in zip(p, np.roll(p, -1, 0)):
                hit = (y1 > Y) != (y2 > Y)
                inside ^= hit & (X < (x2 - x1) * (Y - y1) / (y2 - y1 + 1e-9) + x1)
            X, Y = X[inside], Y[inside]
            xw, yw = (X - self.cx) / s + self.cam[0], (HORIZON - Y) / s + self.cam[1]
            glow = lit * np.exp(-((np.abs(xw) - 2.4) ** 2 + (yw - 2.5) ** 2) / 3.2)
            b = np.clip(shade(xw, yw) + .42 * glow, 0, 1)
            col = self._haze(ramp(RED, b) + WARM * (.22 * glow)[:, None], np.full(len(X), z))
            self.glyphs.blit(self.surface, X, Y, TONE[np.clip(b * 11, 2, 9).astype(int)], col, step * 1.25)

        xs = np.linspace(-3.75, 3.75, 15)
        curve = .30 * (np.abs(xs) / 3.75) ** 2.6
        for side in (-1, 1):
            a, b = side * 2.50 - .21, side * 2.50 + .21
            shape([(a - side * -.10 - .02, 4.75), (b - side * .10, 4.75), (b, 0), (a, 0)],
                  lambda x, y, c=side * 2.45: .30 + .38 * np.clip(1 - ((x - c) / .24) ** 2, 0, 1))
        shape([(-3.05, 3.98), (3.05, 3.98), (3.05, 3.66), (-3.05, 3.66)], lambda x, y: .36 + .5 * (y - 3.66))
        shape([(-.23, 4.72), (.23, 4.72), (.23, 3.98), (-.23, 3.98)], lambda x, y: .52 + 0 * x)
        shape(list(zip(xs, 4.98 + curve)) + list(zip(xs[::-1], 4.64 + curve[::-1])), lambda x, y: .40 + .12 * (y - 4.6))
        shape(list(zip(xs * 1.05, 5.20 + curve * 1.1)) + list(zip(xs[::-1] * 1.05, 4.98 + curve[::-1])), lambda x, y: .34 + 0 * x)

    def _lantern_solids(self):
        out = []
        for k, (lx, ly, lz) in enumerate(self.av.lanterns):
            z = (lz - self.cam[2] + 1.) % LZ - 1.
            if .9 < z < FAR - 2:
                out.append((z, lambda a=(k, lx, ly, z): self._lantern(*a)))
        return out

    def _lantern(self, k, lx, ly, z):
        s = F / z
        fade = float(smooth(FAR - 2, FADE, z))
        lit = float(self._lit(np.array(z)))
        swing = (.035 + .16 * self.g) * math.sin((3 + k % 8 % 3) * self.ph + k % 8)
        x, y = self.cx + (lx + swing - self.cam[0]) * s, HORIZON - (ly - self.cam[1]) * s
        rx, ry = .27 * s, .40 * s
        if x < -rx - 90 or x > W + rx + 90:
            return
        top = HORIZON - (4.2 - self.cam[1]) * s
        pygame.draw.line(self.surface, (46, 28, 44), (self.cx + (lx - self.cam[0]) * s, top), (x, y - ry), max(1, int(.018 * s)))
        R = int(min(230, rx * 4.2))
        if R > 4:
            halo = pygame.transform.smoothscale(self._halo(), (2 * R, 2 * R))
            halo.fill([int(255 * lit * fade * .62)] * 3, special_flags=pygame.BLEND_MULT)
            self.surface.blit(halo, (x - R, y - R), special_flags=pygame.BLEND_ADD)
        a = np.linspace(0, TAU, 25)
        body = np.stack([x + rx * np.sign(np.cos(a)) * np.abs(np.cos(a)) ** .75, y + ry * np.sin(a)], -1)
        c = np.array([.95, .42, .10]) * (.25 + .65 * min(lit, 1)) * fade + FOG * (1 - fade)
        pygame.draw.polygon(self.surface, tuple(int(v) for v in np.clip(c, 0, 1) * 255), body.tolist())
        step = max(6., min(12., rx / 4))
        nx, ny = int(rx / step) + 1, int(ry / (step * 1.2)) + 1
        X, Y = (v.ravel() for v in np.meshgrid(np.arange(-nx, nx + 1) * step, np.arange(-ny, ny + 1) * step * 1.2))
        u, v = X / rx, Y / ry
        ok = np.abs(u) ** 2.4 + v ** 2 < .92
        u, v, X, Y = u[ok], v[ok], X[ok], Y[ok]
        rib = .5 + .5 * np.cos(v * 4.5 * math.pi)
        b = (.40 + .48 * np.sqrt(np.clip(1 - u * u, 0, 1)) - .20 * np.abs(v) ** 3 + .16 * rib) * (.40 + .66 * min(lit, 1.1))
        if len(X):
            self.glyphs.blit(self.surface, x + X, y + Y, np.where(rib > .55, IDX['='], TONE[np.clip(b * 9, 3, 9).astype(int)]),
                             ramp(GOLD, b) * fade + FOG * (1 - fade), step * 1.35)
        for yy in (-ry, ry):
            pygame.draw.line(self.surface, (34, 14, 20), (x - rx * .5, y + yy * .97), (x + rx * .5, y + yy * .97), max(1, int(.06 * s)))

    def _halo(self):
        if not hasattr(self, 'halo'):
            q = np.hypot(*np.meshgrid(np.linspace(-1, 1, 160), np.linspace(-1, 1, 160)))
            g = (np.clip(1 - q, 0, 1) ** 2.6)[..., None] * np.array([1., .50, .20])
            self.halo = pygame.surfarray.make_surface((g * 255).astype(np.uint8))
        return self.halo

    @staticmethod
    def _visible(x, y, z, size):
        c = 10
        cell = (y // c).astype(np.int64) * 200 + (x // c).astype(np.int64)
        order = np.lexsort((z, cell))
        cs, area = cell[order], np.minimum((size[order] / c) ** 2 * .50, 1.)
        total = np.cumsum(area)
        start = np.concatenate([[True], cs[1:] != cs[:-1]])
        base = np.maximum.accumulate(np.where(start, total - area, 0))
        keep = np.zeros(len(x), bool)
        keep[order] = total - area - base < 2.3
        return keep

    def render(self, t):
        t = t % PERIOD
        self._camera(t)
        bl = self._blossoms()
        img = self._paint(bl, t)
        small = pygame.surfarray.make_surface((np.clip(img, 0, 1) * 255).astype(np.uint8).transpose(1, 0, 2))
        pygame.transform.smoothscale(small, (W, H), self.surface)
        self._draw_path()

        i, sx, sy, z, col, size = bl
        col = self._haze(col, z)
        groups = [self._bark_glyphs(), self._carpet(), self._air(t)]
        fl = self._flowers(i, sx, sy, z, col)
        rest = np.ones(len(i), bool)
        if fl:
            near, petals, heart = fl
            rest[near] = False
            groups += [petals, heart]
        groups.append((sx[rest], sy[rest], z[rest], self.av.ch[i][rest], col[rest], size[rest]))
        sx, sy, z, ch, col, size = (np.concatenate([g[k] for g in groups]) for k in range(6))
        ok = (sx > -15) & (sx < W + 15) & (sy > -15) & (sy < H + 15)
        sx, sy, z, ch, col, size = (a[ok] for a in (sx, sy, z, ch, col, size))
        ok = self._visible(sx + 20, sy + 20, z, size)
        order = np.flatnonzero(ok)[np.argsort(-z[ok], kind='stable')]
        sx, sy, z, ch, col, size = (a[order] for a in (sx, sy, z, ch, col, size))

        self._stars_and_moon()
        solids = sorted(self._limb_solids() + self._gate_solids() + self._lantern_solids(), key=lambda s: -s[0])
        start = 0
        for depth, draw in solids:
            end = int(np.searchsorted(-z, -depth))
            if end > start:
                self.glyphs.blit(self.surface, sx[start:end], sy[start:end], ch[start:end], col[start:end], size[start:end])
                start = end
            draw()
        self.glyphs.blit(self.surface, sx[start:], sy[start:], ch[start:], col[start:], size[start:])
        return self._finish()

    def _stars_and_moon(self):
        self._stars()
        self._draw_moon()

    def _finish(self):
        pygame.transform.smoothscale(self.surface, self.low.get_size(), self.low)
        a = pygame.surfarray.array3d(self.low).astype(np.float32)
        a *= np.clip((a.max(-1, keepdims=True) - 120) / 135, 0, 1) * .38
        glow = pygame.surfarray.make_surface(a.astype(np.uint8))
        glow = pygame.transform.smoothscale(pygame.transform.smoothscale(glow, (W // 18, H // 18)), (W, H))
        self.surface.blit(glow, (0, 0), special_flags=pygame.BLEND_ADD)
        if self.show_title:
            title = self.title_font.render("S A K U R A", True, (255, 226, 236))
            handle = self.title_font.render("pythonwsumy", True, (255, 226, 236))
            if not hasattr(self, 'shade'):
                sx, sy = np.arange(W)[:, None], np.arange(170)[None, :]
                edge = np.exp(-(np.maximum(sx - 150, 0) / 90.) ** 2) + np.exp(-(np.maximum(W - 150 - sx, 0) / 90.) ** 2)
                a = 255 * (1 - .74 * edge * np.exp(-((sy - 46) / 38.) ** 2))
                self.shade = pygame.surfarray.make_surface(np.repeat(a[..., None], 3, 2).astype(np.uint8))
            self.surface.blit(self.shade, (0, 0), special_flags=pygame.BLEND_MULT)
            for label, x in ((title, 44), (handle, W - 44 - handle.get_width())):
                self.surface.blit(label, (x, 36))
        return self.surface


def main():
    pygame.init()
    try:
        screen = pygame.display.set_mode((W, H), pygame.RESIZABLE)
        pygame.display.set_caption("Sakura Tunnel | pythonwsumy")
        clock = pygame.time.Clock()
        scene = Scene()
        t = 0.0
        paused = False
        running = True
        while running:
            dt = clock.tick(FPS) / 1000.0
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    running = False
                elif event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_ESCAPE:
                        running = False
                    elif event.key == pygame.K_SPACE:
                        paused = not paused
                    elif event.key == pygame.K_h:
                        scene.show_title = not scene.show_title
            if not running:
                break
            if not paused:
                t = (t + dt) % PERIOD
            frame = scene.render(t)
            sw, sh = screen.get_size()
            scale = min(sw / W, sh / H)
            size = (max(1, int(W * scale)), max(1, int(H * scale)))
            screen.fill((0, 0, 0))
            screen.blit(pygame.transform.smoothscale(frame, size), ((sw-size[0])//2, (sh-size[1])//2))
            pygame.display.flip()
    finally:
        pygame.quit()


if __name__ == "__main__":
    main()
