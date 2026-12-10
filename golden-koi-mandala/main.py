"""GOLDEN KOI II - THE MANDALA. One koi, a trail of gold, and the school that is born from it.

The camera swims close above a single golden koi, then pulls back: the trail it left behind is
a ring, and the gold dust condenses into a second koi, then four, then eight. Eight ivory koi
spiral out of a lotus of light and circle the other way while the whole mandala breathes. At
the end everything melts into gold dust and flows back into one koi. Seamless 15 s loop.

Run:  python main.py   (live preview, 1080x1120, 30 fps)
Keys: ESC quit | SPACE pause | H title on/off | S save PNG
"""
import math
from pathlib import Path

import numpy as np
import pygame

W, H = 1080, 1120
CX, CY = W / 2, H / 2 + 8
FPS = 30
PERIOD = 15.0
TAU = math.tau

# The mandala has 8-fold symmetry, so 11/8 of a turn per loop already closes it.
FOLD = 8
OMEGA = TAU * 11 / FOLD / PERIOD
R_OUT, R_IN = 760.0, 415.0              # ring radii in world units (a koi is about 630 long)
BEAT = TAU * 15 / PERIOD                # one tail beat per second
BIRTH = {0: -99., 4: 4.0, 2: 4.9, 6: 4.9, 1: 5.8, 3: 5.8, 5: 5.8, 7: 5.8}
BIRTH_IN, MELT = 7.0, 12.0

CHARS = " .:-=+*o%#@|/\\~'"
IDX = {c: i for i, c in enumerate(CHARS)}
SKIN = np.array([IDX[c] for c in ".:-=+*o%#@"])
DIR = np.array([IDX[c] for c in "-/|\\"])
SIZES = np.array([7, 8, 9, 10, 11, 12])

WATER = np.array([.008, .036, .058])
GOLD = np.array([(.10, .035, .01), (.60, .24, .04), (1., .62, .12), (1., .88, .46), (1., .98, .86)])
IVORY = np.array([(.16, .15, .17), (.66, .61, .58), (.94, .88, .78), (1., .95, .86), (1., 1., .98)])
EMBER = np.array([(.10, .02, .01), (.55, .12, .02), (1., .34, .06), (1., .62, .26), (1., .92, .74)])
LOTUS = np.array([(.22, .05, .08), (.86, .28, .30), (1., .58, .44), (1., .84, .62), (1., .98, .90)])

# Half widths from the nose through the shoulders to the base of the tail.
PROFILE = np.array([(0, 3), (8, 21), (25, 36), (57, 49), (105, 56), (157, 55), (211, 48),
                    (267, 38), (318, 27), (367, 17), (399, 12), (430, 7)], float)


def smooth(e0, e1, x):
    u = np.clip((np.asarray(x, float) - e0) / (e1 - e0), 0, 1)
    return u * u * (3 - 2 * u)


def ramp(p, b):
    b = np.clip(b, 0, 1) * (len(p) - 1)
    i = np.minimum(b.astype(int), len(p) - 2)
    return p[i] + (p[i + 1] - p[i]) * (b - i)[..., None]


def half_width(s):
    return np.interp(s, PROFILE[:, 0], PROFILE[:, 1])


def noise(rng, n, power, low=0):
    """Periodic 1/f noise with zero mean and unit deviation."""
    k = np.hypot(*np.meshgrid(np.fft.fftfreq(n) * n, np.fft.fftfreq(n) * n))
    amp = np.where(k > low, np.maximum(k, 1) ** -power, 0)
    f = np.fft.ifft2(amp * np.exp(1j * rng.uniform(0, TAU, (n, n)))).real
    return (f - f.mean()) / f.std()


# ------------------------------------------------------------------ motion
def ring_radius(t):
    """Lazy meander while the koi is alone, deep breathing while the mandala turns."""
    t = np.asarray(t, float) % PERIOD
    alone = 1 - smooth(2.0, 4.4, t) + smooth(12.4, 14.4, t)
    breathe = smooth(7.6, 8.8, t) * (1 - smooth(11.2, 12.6, t))
    return R_OUT + 95 * alone * np.sin(4 * TAU * t / PERIOD + .6) + 95 * breathe * np.sin(TAU * (t - 8) / 2.5)


def outer_path(t):
    a = OMEGA * np.asarray(t, float) - 2.2
    r = ring_radius(t)
    return np.stack([r * np.cos(a), r * np.sin(a)], -1)


def inner_path(t):
    t = np.asarray(t, float)
    a = -.62 * t + .3
    r = R_IN + 48 * smooth(7.6, 8.8, t) * (1 - smooth(11.2, 12.6, t)) * np.sin(TAU * (t - 8) / 2.5)
    return np.stack([r * np.cos(a), r * np.sin(a)], -1)


def turn(P, a):
    c, s = math.cos(a), math.sin(a)
    return np.stack([c * P[..., 0] - s * P[..., 1], s * P[..., 0] + c * P[..., 1]], -1)


class GlyphCache:
    """Pre-rendered glyphs keyed by font size, character and 5-bit RGB colour."""
    def __init__(self, name):
        self.fonts = [pygame.font.SysFont(name, int(s), bold=True) for s in SIZES]
        self.cache = {}

    def blit(self, target, xy, chars, rgb, size):
        ok = (chars > 0) & (rgb.max(-1) > .05) & (xy[:, 0] > -9) & (xy[:, 0] < W + 9) & (xy[:, 1] > -9) & (xy[:, 1] < H + 9)
        q = (np.clip(rgb[ok], 0, 1) * 31.99).astype(np.int64)
        f = int(np.abs(SIZES - size).argmin())
        keys = (f * 32 + chars[ok]) * 32768 + q[:, 0] * 1024 + q[:, 1] * 32 + q[:, 2]
        seq = []
        for key, (x, y) in zip(keys.tolist(), np.rint(xy[ok]).astype(int).tolist()):
            g = self.cache.get(key)
            if g is None:
                col = tuple(int(c * 8.2) for c in ((key >> 10) & 31, (key >> 5) & 31, key & 31))
                surf = self.fonts[key >> 20].render(CHARS[(key >> 15) & 31], True, col).convert_alpha()
                g = self.cache[key] = (surf, surf.get_width() // 2, surf.get_height() // 2)
            seq.append((g[0], (x - g[1], y - g[2])))
        target.blits(seq, doreturn=False)


# ------------------------------------------------------------------ anatomy
class Anatomy:
    """Points of one koi in body coordinates: s from nose to tail, n to the side."""
    def __init__(self, rng):
        fins = [self._fan(84, 37, 138, 1.45, .30, 17), self._fan(232, 36, 84, 1.15, .22, 12),
                self._fan(345, 15, 58, .85, .18, 8), self._tail()]
        self.fin = {k: np.concatenate([f[k] for f in fins]) for k in fins[0]}
        self.fin['rank'] = rng.random(len(self.fin['s']))
        self.skin = self._skin(rng)
        self.dorsal = self._dorsal()
        self.dorsal['rank'] = rng.random(len(self.dorsal['s']))

    @staticmethod
    def _rays(s, n, q, ray, rays, gain):
        ds, dn = np.gradient(s, axis=1), np.gradient(n, axis=1)
        j = np.broadcast_to(np.arange(s.shape[1]), s.shape)
        level = np.where((ray % 4 == 0) & (j % 4 == 0), 2, np.where((ray % 2 == 0) & (j % 2 == 0), 1, 0))
        edge = np.maximum(smooth(.86, 1, q), ((ray == 0) | (ray == rays - 1)) * .7)
        value = gain * ((.40 + .20 * (ray % 2 == 0)) * (1 - .55 * q) + .34 * edge)
        return [a.ravel() for a in (s, n, ds, dn, q, value, level)]

    def _fan(self, root, width, length, a0, a1, rays):
        parts = []
        for side in (-1, 1):
            ray, q = np.meshgrid(np.arange(rays), np.linspace(.03, 1, int(length / 5.5)), indexing='ij')
            c = ray / (rays - 1)
            a = a0 + (a1 - a0) * c - .42 * q
            L = length * (.72 + .28 * np.sin(math.pi * (.25 + .6 * c))) * (1 - .30 * c)
            s = root + 22 * c + q * L * np.cos(a)
            n = side * (width - 4 * c + q * L * np.sin(a))
            parts.append(self._rays(s, n, q, ray, rays, .95) + [np.full(s.size, side), np.zeros(s.size)])
        return self._pack(parts)

    def _tail(self):
        parts = []
        for side in (-1, 1):
            rays = 19
            ray, q = np.meshgrid(np.arange(rays), np.linspace(.02, 1, 40), indexing='ij')
            c = ray / (rays - 1)
            L = 112 + 108 * c ** 1.25
            a = .05 + .56 * c
            s = 420 + q * L * np.cos(a * (1 - .35 * q))
            n = side * (2 + 8 * c + q * L * np.sin(a) * (1 - .18 * q))
            parts.append(self._rays(s, n, q, ray, rays, 1.05) + [np.full(s.size, side), np.ones(s.size)])
        return self._pack(parts)

    @staticmethod
    def _pack(parts):
        names = ('s', 'n', 'ds', 'dn', 'q', 'value', 'level', 'side', 'tail')
        return {k: np.concatenate([p[i] for p in parts]) for i, k in enumerate(names)}

    @staticmethod
    def _skin(rng):
        i, j = np.meshgrid(np.arange(1, 86), np.arange(-12, 13), indexing='ij')
        i, j = i.ravel(), j.ravel()
        s, n = i * 5., j * 5.
        w = half_width(s)
        ok = np.abs(n) < w * .985
        i, j, s, n, w = i[ok], j[ok], s[ok], n[ok], w[ok]
        v = n / w
        level = np.where((i % 4 == 0) & (j % 4 == 0), 2, np.where((i % 2 == 0) & (j % 2 == 0), 1, 0))
        # overlapping scales: staggered cells whose rear rim catches the light
        rim = np.full_like(s, -1.)
        for off in (0., .5):                                  # two interleaved rows of round scales
            ds, dn = ((s / 30 + off) % 1 - .5) * 30, ((n / 26 + off) % 1 - .5) * 26
            d = np.hypot(ds, dn)
            rim = np.maximum(rim, np.where(d < 15, np.where(ds > 0, 2 * smooth(6, 13, d) - 1, -.6), -1.))
        scale = smooth(74, 100, s) * (1 - .6 * smooth(330, 420, s))
        # ember-coloured pigment clouds, as on a real koi
        cloud = np.sin(.034 * s + .05 * n) + .69 * np.cos(.063 * s - .057 * n + 1.2) + .38 * np.sin(.113 * s + .13 * n)
        gill = np.exp(-((s - 70 - 14 * np.cos(v * 1.5)) / 4.5) ** 2) * (np.abs(v) > .25)
        return dict(s=s, n=n, v=v, level=level, rim=rim * scale, patch=smooth(.35, 1.1, cloud), gill=gill,
                    up=np.sqrt(np.clip(1 - v * v, 0, 1)), grain=rng.random(len(s)), rank=rng.random(len(s)))

    @staticmethod
    def _dorsal():
        s = np.arange(122., 338., 4.)
        u = (s - 122) / 216
        rows = [(s + 14 * k * u, np.full_like(s, k), np.full_like(s, 1 - .25 * k)) for k in (0., 1., 2.)]
        return dict(s=np.concatenate([r[0] for r in rows]), k=np.concatenate([r[1] for r in rows]),
                    u=np.tile(u, 3), value=np.concatenate([r[2] for r in rows]),
                    level=np.tile(np.where(np.arange(len(s)) % 4 == 0, 2, np.where(np.arange(len(s)) % 2 == 0, 1, 0)), 3))


class Spine:
    """The body bends along the path already swum, plus a wave that grows towards the tail."""
    S = np.arange(-44., 720., 4.)

    def __init__(self, path, t, scale):
        te = t + np.linspace(.35, -2.6, 260)
        P = path(te)
        arc = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(P, axis=0).T))])
        arc -= np.interp(-t, -te, arc)                       # arc = 0 at the nose
        x, y = (np.interp(self.S * scale, arc, P[:, i]) for i in (0, 1))
        tx, ty = np.gradient(x), np.gradient(y)
        m = np.hypot(tx, ty)
        wave = scale * (2.5 + 40 * np.clip(self.S / 620, 0, 1) ** 1.6) * np.sin(BEAT * t - self.S * .0125)
        x, y = x - wave * ty / m, y + wave * tx / m
        tx, ty = np.gradient(x), np.gradient(y)
        m = np.hypot(tx, ty)
        self.table = np.stack([x, y, tx / m, ty / m])
        self.scale = scale

    def at(self, s):
        return [np.interp(s, self.S, row) for row in self.table]

    def place(self, s, n):
        x, y, bx, by = self.at(s)
        return np.stack([x - n * self.scale * by, y + n * self.scale * bx], -1)


# ------------------------------------------------------------------ the pond
class Scene:
    def __init__(self):
        pygame.font.init()
        mono = 'consolas,dejavusansmono,couriernew,monospace'
        self.glyphs = GlyphCache(mono)
        self.title_font = pygame.font.SysFont(mono, 22, bold=True)
        self.show_title = True
        self.surface = pygame.Surface((W, H))
        self.low = pygame.Surface((W // 4, H // 4))
        rng = np.random.default_rng(8)
        self.koi = Anatomy(rng)
        self.n1, self.n2 = noise(rng, 256, 3.2, 5), noise(rng, 256, 3.2, 5)
        gx, gy = np.meshgrid((np.arange(W // 10) + .5) * 10, (np.arange(H // 14) + .5) * 14)
        self.grid = np.stack([gx, gy], -1)
        n = 420
        self.motes = dict(p=rng.uniform(0, 2400, (n, 2)), ph=rng.uniform(0, TAU, n), m=rng.integers(1, 4, n), b=rng.random(n))
        n = 15000
        self.trail = dict(te=np.sort(rng.uniform(-3.6, 8.6, n)), d=rng.normal(0, 1, n), ph=rng.uniform(0, TAU, n),
                          life=rng.random(n), k=rng.integers(3, 9, n))
        self.scatter = rng.normal(0, 1, (4000, 2))
        self.target = rng.uniform(20, 420, 4000)
        self._build_lotus()

    def _build_lotus(self):
        self.lotus = []
        for layer, (R, wd, off) in enumerate(((255, 62, 0.), (188, 50, .5), (122, 35, 0.))):
            u, v = np.meshgrid(np.linspace(.12, 1, int(R / 9)), np.linspace(-1, 1, 11), indexing='ij')
            w = wd * np.sin(math.pi * np.clip(u, 0, 1) ** 1.25) ** .8
            b = .42 + .24 * u + .40 * np.abs(v) ** 4 + .22 * np.exp(-(v / .12) ** 2) + .25 * smooth(.85, 1, u)
            rim = np.linspace(.08, 1, 18)
            rw = wd * np.sin(math.pi * rim ** 1.25) ** .8
            outline = np.concatenate([np.stack([rim * R, rw], -1), np.stack([rim * R, -rw], -1)[::-1]])
            self.lotus.append((np.stack([u * R, v * w], -1).reshape(-1, 2), b.ravel(), outline, off, layer))

    # ------------------------------------------------------------ camera
    def _camera(self, t, th):
        near = float(1 - smooth(1.9, 5.5, t) + smooth(12.3, 14.7, t))
        self.zoom = .50 * (1.28 / .50) ** near
        self.eye = outer_path(th - .62) * near

    def _screen(self, P):
        return (P - self.eye) * self.zoom + (CX, CY)

    # ------------------------------------------------------------ water
    def _sample(self, tex, P, size):
        u = P / size * 256
        i = np.floor(u).astype(int)
        f = u - i
        x0, y0, x1, y1 = i[..., 0] % 256, i[..., 1] % 256, (i[..., 0] + 1) % 256, (i[..., 1] + 1) % 256
        fx, fy = f[..., 0], f[..., 1]
        return ((tex[y0, x0] * (1 - fx) + tex[y0, x1] * fx) * (1 - fy) + (tex[y1, x0] * (1 - fx) + tex[y1, x1] * fx) * fy)

    def _water(self, t, rings, lights, lotus):
        ph = TAU * t / PERIOD
        P = (self.grid - (CX, CY)) / self.zoom + self.eye
        size = 2600.
        a = self._sample(self.n1, P + 150 * np.array([math.cos(ph), math.sin(ph)]), size)
        b = self._sample(self.n2, P + 150 * np.array([math.sin(ph + 1), math.cos(ph + 1)]), size)
        net = np.exp(-np.abs(a + b) / .17) * .80 + np.exp(-np.abs(a - b) / .13) * .50    # caustic web
        x, y = self.grid[..., 0], self.grid[..., 1]
        wave = np.zeros_like(x)
        for (rx, ry), age, gain in rings:
            d = np.hypot(x - rx, y - ry)
            for k, g in ((0, 1.), (1, .55), (2, .3)):
                wave += g * gain * np.exp(-((d - (330 * age - 34 * k)) / 9) ** 2) * (1 - age / 2) ** 2 * (age * 330 > 34 * k)
        warm = np.zeros_like(x)
        for (lx, ly), r, g in lights:
            warm += g * np.exp(-((x - lx) ** 2 + (y - ly) ** 2) / (r * r))
        vignette = np.exp(-(((x - CX) / 620) ** 2 + ((y - CY) / 640) ** 2) ** 1.5)
        base = WATER * (.45 + .9 * vignette)[..., None]
        base = base + (net * (.35 + .65 * vignette))[..., None] * np.array([.006, .060, .078])
        base = base + warm[..., None] * np.array([.090, .046, .008]) * (.55 + 1.1 * net[..., None])
        base = base + wave[..., None] * np.array([.10, .085, .045])
        img = pygame.surfarray.make_surface((np.clip(base, 0, 1) * 255).astype(np.uint8).transpose(1, 0, 2))
        pygame.transform.smoothscale(img, (W, H), self.surface)
        s = (net * .42 * (.25 + .75 * vignette) + warm * net * .35 + wave * .9).ravel()
        ch = np.select([s > .75, s > .48, s > .30, s > .17], [IDX['+'], IDX['='], IDX['~'], IDX['-']], IDX['.'])
        tint = np.clip(warm * .8 + wave, 0, 1).ravel()[:, None]
        col = (np.array([.10, .36, .42]) * (1 - tint) + np.array([1., .70, .28]) * tint) * np.clip(s * 1.15, 0, .85)[:, None]
        self.glyphs.blit(self.surface, self.grid.reshape(-1, 2), np.where(s > .09, ch, 0), col, 9)
        m = self.motes
        p = m['p'] + 30 * np.stack([np.cos(m['m'] * ph + m['ph']), np.sin(m['m'] * ph + m['ph'])], -1) - 1200
        tw = .25 + .75 * (.5 + .5 * np.sin(4 * m['m'] * ph + m['ph'] * 3)) ** 2
        self.glyphs.blit(self.surface, self._screen(p), np.where(m['b'] > .85, IDX['+'], IDX['.']),
                         np.array([.75, .68, .50]) * (tw * (.2 + .5 * m['b']))[:, None], 9)

    # ------------------------------------------------------------ gold dust
    def _draw_trail(self, t, th):
        d = self.trail
        age = th - .95 - d['te']
        fade = (1 - float(smooth(7.0, 8.8, t))) if t < 9.5 else 1.
        on = (age > 0) & (fade > 0)
        if not on.any():
            return
        te, age = d['te'][on], age[on]
        P, Q = outer_path(te), outer_path(te + .02)
        T = (Q - P) / np.hypot(*(Q - P).T)[:, None]
        side = 46 * np.sin(BEAT * (te + .95) - 5.6) * np.exp(-age * .5) + d['d'][on] * (7 + 13 * np.sqrt(age))
        side += 12 * np.sin(1.3 * age + d['ph'][on])
        P = P + np.stack([-T[:, 1], T[:, 0]], -1) * side[:, None]
        tw = .55 + .45 * np.sin(d['k'][on] * age + d['ph'][on])
        b = fade * smooth(0, .25, age) * (.30 + .75 * np.exp(-age / 2.2)) * tw * smooth(-3.6, -2.6, te)
        b = b * (d['life'][on] > .55 * smooth(.5, 4, age))
        ch = np.select([b > .72, b > .45, b > .22], [IDX['*'], IDX['+'], IDX[':']], IDX['.'])
        self.glyphs.blit(self.surface, self._screen(P), ch, ramp(GOLD, .35 + .6 * b) * np.clip(b * 1.5, 0, 1)[:, None], 10)

    # ------------------------------------------------------------ a koi
    def _life(self, t, rank, kind, j):
        """Returns (born, melt) progress 0..1 of every character of a koi."""
        if kind == 'hero':
            return np.ones_like(rank), np.zeros_like(rank)
        start = BIRTH_IN if kind == 'inner' else BIRTH[j]
        born = smooth(0, 1, (t - start - .75 * rank) / .75)
        melt = np.clip((t - MELT - .85 * rank) / 1.25, 0, 1)
        return born, melt

    def _morph(self, P, rank, born, melt, kind, hero):
        """Dust flies in from the trail (or the lotus) and later spirals home into the first koi."""
        n = len(P)
        if born.min() < 1:
            e = (1 - born)[:, None]
            if kind == 'inner':
                r, a = np.hypot(*P.T) * born, np.arctan2(P[:, 1], P[:, 0]) + 2.4 * (1 - born)
                P = np.stack([r * np.cos(a), r * np.sin(a)], -1) + self.scatter[:n] * 26 * e
            else:
                P = P + self.scatter[:n] * 85 * e
        if melt.max() > 0:
            e = melt * melt * (3 - 2 * melt)
            goal = hero.place(self.target[:n], self.scatter[:n, 0] * 14)
            r0, a0 = np.hypot(*P.T), np.arctan2(P[:, 1], P[:, 0])
            r1, a1 = np.hypot(*goal.T), np.arctan2(goal[:, 1], goal[:, 0])
            da = (a1 - a0) % TAU                              # always with the current
            r = r0 + (r1 - r0) * e - 150 * np.sin(math.pi * e) * (.4 + .6 * rank)
            a = a0 + da * e
            Q = np.stack([r * np.cos(a), r * np.sin(a)], -1) + self.scatter[:n] * (30 * np.sin(math.pi * e))[:, None]
            P = np.where((melt > 0)[:, None], Q, P)
        return P

    def _draw_koi(self, t, spine, rot, kind, j, hero):
        zs = self.zoom * spine.scale
        size = float(np.interp(zs, [.3, .5, .9, 1.28], [7, 8, 10, 11]))
        weight = np.array([smooth(.58, .92, zs), smooth(.26, .38, zs), 1.])
        pal = IVORY if kind == 'inner' else GOLD
        phase = BEAT * t
        far = float(1 - smooth(.5, 1.1, self.zoom))             # small koi need a stronger base colour
        dark = np.array([.50, .45, .40]) if kind == 'inner' else np.array([.20, .085, .018]) * (1 + 1.1 * far)
        lift = .24 if kind == 'inner' else .08 * far
        if kind == 'hero':                                      # the returning dust lights up the first koi
            lift += .05 + .09 * float(smooth(12.9, 13.8, t) * (1 - smooth(13.9, 14.9, t)))

        def finish(P, ch, col, rank, level):
            born, melt = self._life(t, rank, kind, j)
            P = self._morph(turn(P, rot), rank, born, melt, kind, hero)
            flash = np.sin(math.pi * np.clip(born, 0, 1)) + np.sin(math.pi * melt) * .8
            col = col + (np.array([1., .80, .38]) - col) * np.clip(flash, 0, 1)[:, None] * .75
            vis = smooth(0, .25, born) * (1 - smooth(.86, 1, melt)) * weight[level]
            loose = (born < .9) | (melt > .05)
            ch = np.where(loose, np.where(rank > .7, IDX['*'], np.where(rank > .35, IDX['+'], IDX['.'])), ch)
            o = np.argsort(level, kind='stable')               # fading detail stays underneath
            self.glyphs.blit(self.surface, self._screen(P[o]), ch[o], (col * vis[:, None])[o], size)

        # translucent fins, drawn as strokes along their rays
        f = self.koi.fin
        ripple = np.where(f['tail'] > 0, 20 * f['q'] ** 1.6 * np.sin(phase - .022 * f['s'] + 1.1 * f['side'] * f['q']),
                          f['side'] * 13 * f['q'] * np.sin(phase - .010 * f['s'] + 2.4 * f['q']))
        s = f['s'] + np.where(f['tail'] > 0, 0, 9 * f['q'] * np.cos(phase + f['side'] * .8))
        n = f['n'] + ripple
        x, y, bx, by = spine.at(s)
        dx, dy = turn(np.stack([bx * f['ds'] - by * f['dn'], by * f['ds'] + bx * f['dn']], -1), rot).T
        ang = np.degrees(np.arctan2(-dy, dx)) % 180
        ch = DIR[np.digitize(ang, [22.5, 67.5, 112.5, 157.5]) % 4]
        sheen = .16 * np.maximum(0, np.sin(phase - 3.2 * f['q'] - .012 * f['s'])) ** 2
        finish(spine.place(s, n), ch, ramp(pal, f['value'] + sheen + .6 * lift) * .92, f['rank'], f['level'])

        # dark underbody so that crossing koi and the water never show through
        solid = 1. if kind == 'hero' else float(smooth(.9, 1.5, t - (BIRTH_IN if kind == 'inner' else BIRTH[j]))
                                                * (1 - smooth(MELT, MELT + .5, t)))
        if solid > .02:
            so = np.linspace(1, 430, 46)
            w = half_width(so)
            pts = self._screen(turn(np.concatenate([spine.place(so, w), spine.place(so, -w)[::-1]]), rot))
            fill = WATER * 1.6 + (dark - WATER * 1.6) * solid
            pygame.draw.polygon(self.surface, tuple((fill * 255).astype(int).tolist()), pts.tolist())

        # scaled skin, lit from the upper left of the picture
        k = self.koi.skin
        x, y, bx, by = spine.at(k['s'])
        nx, ny = turn(np.stack([-by, bx], -1) * k['v'][:, None], rot).T
        diff = np.clip(-.48 * nx - .52 * ny + .71 * k['up'], 0, 1)
        shine = np.exp(-((((k['s'] / 430 - t * 5 / PERIOD) % 1) - .5) / .10) ** 2) * k['up']     # gleam from head to tail
        b = .27 + .42 * diff + .24 * diff ** 10 + .17 * k['rim'] * (.5 + .5 * diff) + .20 * shine - .24 * k['gill']
        b = b + lift + .10 * np.exp(-((k['s'] - 30) / 26) ** 2) * k['up'] + .05 * (k['grain'] - .5)
        col = ramp(pal, b)
        col = col + (ramp(GOLD if kind == 'inner' else EMBER, b) - col) * (k['patch'] * .75)[:, None]
        ch = SKIN[np.clip(b * 10, 0, 9).astype(int)]
        finish(spine.place(k['s'], k['n']), ch, col, k['rank'], k['level'])

        # dorsal fin folding from side to side, barbels and eyes
        d = self.koi.dorsal
        lean = np.sin(math.pi * np.clip(d['u'], 0, 1)) * (5 * d['k'] + 1) * (.5 + .9 * np.sin(phase - 4 * d['u']))
        finish(spine.place(d['s'], lean), np.where(d['k'] == 0, IDX['='], IDX['-']),
               ramp(pal, .62 + .34 * d['value']), d['rank'], d['level'])
        if solid > .6:
            q = np.linspace(0, 1, 9)
            for side in (-1, 1):
                P = spine.place(9 - 34 * q, side * (14 + 20 * q + 9 * q * q + 4 * q * math.sin(phase + side)))
                self.glyphs.blit(self.surface, self._screen(turn(P, rot)), np.full(9, IDX['.']),
                                 ramp(pal, .85 - .4 * q) * smooth(.3, .6, zs), size)
                ex, ey = self._screen(turn(spine.place(np.array([33.]), np.array([side * 32.])), rot))[0]
                r = max(1.5, 6.2 * zs)
                pygame.draw.circle(self.surface, (12, 8, 6), (ex, ey), r)
                if zs > .45:
                    pygame.draw.circle(self.surface, (255, 236, 190), (ex - r * .3, ey - r * .35), max(1, r * .32))

    # ------------------------------------------------------------ lotus of light
    def _draw_lotus(self, t, amp):
        if amp <= .01:
            return
        spin = .22 * (t - 8)
        for pts, b, outline, off, layer in self.lotus:
            o = float(smooth(.18 * layer, .55 + .22 * layer, amp))
            if o <= .02:
                continue
            o *= 1 + .05 * math.sin(TAU * (t - 8) / 2.5 - .5 * layer)
            for i in range(FOLD):
                a = spin * (1 if layer != 1 else -1) + (i + off) * TAU / FOLD
                stretch = np.array([o, .35 + .65 * o])
                poly = self._screen(turn(outline * stretch, a))
                pygame.draw.polygon(self.surface, (int(2 + (128 + 22 * layer) * amp), int(9 + (34 + 22 * layer) * amp), int(15 + (36 + 10 * layer) * amp)), poly.tolist())
                v = b * (.55 + .5 * amp) + .10 * layer
                glow = v + .20 * np.maximum(0, np.sin(TAU * (pts[:, 0] / 150 - t * 1.2))) ** 4
                keep = np.arange(len(b)) % 2 == layer % 2
                ch = SKIN[np.clip(glow * 8, 0, 8).astype(int)]
                self.glyphs.blit(self.surface, self._screen(turn(pts[keep] * stretch, a)), ch[keep],
                                 ramp(LOTUS, glow[keep]) * min(1, amp * 1.6), 8)
        n = 90
        i = np.arange(n)
        r, a = 62 * np.sqrt(i / n) * amp, i * 2.39996 + t * .8
        P = np.stack([r * np.cos(a), r * np.sin(a)], -1)
        self.glyphs.blit(self.surface, self._screen(P), np.where(i % 3 == 0, IDX['@'], IDX['*']),
                         ramp(GOLD, 1 - .35 * i / n) * amp, 8)

    # ------------------------------------------------------------ frame
    def render(self, t):
        t = t % PERIOD
        th = t if t < 9.5 else t - PERIOD         # the survivor of this loop is the first koi of the next
        self._camera(t, th)
        hero = Spine(outer_path, th, 1.)
        show_in = BIRTH_IN < t < MELT + 2.2
        inner = Spine(inner_path, t, .66) if show_in else None
        lotus = float(smooth(6.7, 9.0, t) * (1 - smooth(11.7, 13.0, t)))
        step = TAU / FOLD
        golds = [j for j in range(1, FOLD) if BIRTH[j] < t < MELT + 2.2]

        rings = []
        for k in range(1, FOLD):
            age = t - BIRTH[k] - .7
            if 0 < age < 2:
                rings.append((self._screen(turn(outer_path(BIRTH[k] + .4), k * step)), age, .55))
        for t0, g in ((8.6, .8), (9.9, .6), (11.2, .6)):
            if 0 < t - t0 < 2:
                rings.append((self._screen(np.zeros(2)), t - t0, g))
        for i in range(-2, 1):                    # every second tail beat leaves a soft ripple
            tb = (math.floor(th / 1.5) + i) * 1.5
            age = th - tb
            solo = float(1 - smooth(3, 5, tb % PERIOD) + smooth(13.2, 14.2, tb % PERIOD))
            if 0 < age < 2 and solo > 0:
                rings.append((self._screen(outer_path(tb - 1.15)), age, .34 * solo))
        mid = hero.place(np.array([170.]), np.array([0.]))[0]
        lights = [(self._screen(mid), 330 * self.zoom, .75)]
        for j in golds:
            g = float(smooth(0, 1.4, t - BIRTH[j]) * (1 - smooth(MELT, MELT + 1.6, t)))
            lights.append((self._screen(turn(mid, j * step)), 330 * self.zoom, .75 * g))
        if lotus > 0:
            lights.append((self._screen(np.zeros(2)), 190, 1.3 * lotus))

        self._water(t, rings, lights, lotus)
        self._draw_trail(t, th)
        self._draw_lotus(t, lotus)
        if show_in:
            for j in range(FOLD):
                self._draw_koi(t, inner, j * step, 'inner', j, hero)
        for j in golds:
            self._draw_koi(t, hero, j * step, 'gold', j, hero)
        self._draw_koi(t, hero, 0., 'hero', 0, hero)
        return self._finish()

    def _finish(self):
        pygame.transform.smoothscale(self.surface, self.low.get_size(), self.low)
        a = pygame.surfarray.array3d(self.low).astype(np.float32)
        a *= np.clip((a.max(-1, keepdims=True) - 70) / 130, 0, 1) * .55
        glow = pygame.surfarray.make_surface(a.astype(np.uint8))
        glow = pygame.transform.smoothscale(pygame.transform.smoothscale(glow, (W // 18, H // 18)), (W, H))
        self.surface.blit(glow, (0, 0), special_flags=pygame.BLEND_ADD)
        if self.show_title:
            title = self.title_font.render("G O L D E N   K O I", True, (255, 214, 140))
            handle = self.title_font.render("pythonwsumy", True, (255, 214, 140))
            for label, x in ((title, 44), (handle, W - 44 - handle.get_width())):
                label.set_alpha(135)
                self.surface.blit(label, (x, 36))
        return self.surface


def main():
    pygame.init()
    info = pygame.display.Info()
    scale = min(1.0, (info.current_h - 90) / H)
    view = (int(W * scale), int(H * scale))
    screen = pygame.display.set_mode(view)
    pygame.display.set_caption("GOLDEN KOI II  |  ASCII")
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
                    pygame.image.save(scene.surface, str(out / f"golden_koi_mandala_{t:05.2f}.png"))
        dt = clock.tick(FPS) / 1000
        if not paused:
            t = (t + dt) % PERIOD
        frame = scene.render(t)
        screen.blit(pygame.transform.smoothscale(frame, view) if scale < 1 else frame, (0, 0))
        pygame.display.flip()


if __name__ == '__main__':
    main()
