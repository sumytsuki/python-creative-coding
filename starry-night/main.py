import pygame
import numpy as np

def setup(w=120, h=62):
    global W, H, A, X, Y, NOISE
    W, H = w, h
    A = 11 * H / (6 * W)                          # canvas height / width (a cell is ~6x11 px)
    X, Y = np.meshgrid((np.arange(W) + .5) / W, (np.arange(H) + .5) / H * A)
    NOISE = np.random.default_rng(7).random((H, W))

def ramp(stops, v):                               # colour ramp: v in 0..1 -> RGB
    c = np.array(stops, float)
    p = np.clip(v, 0, .999) * (len(c) - 1); i = p.astype(int)
    return c[i] + (c[i + 1] - c[i]) * (p - i)[..., None]

def strokes(p, stops): return ramp(stops, .5 + .5 * np.sin(p))

def twirl(x, y, cx, cy, sigma, a):                # rotate the plane around a point: the swirls!
    dx, dy = x - cx, y - cy
    th = a * np.exp(-(dx * dx + dy * dy) / sigma ** 2)
    return cx + dx * np.cos(th) - dy * np.sin(th), cy + dx * np.sin(th) + dy * np.cos(th)

SWIRLS = [(.40, .30, .20, 9), (.64, .36, .15, -8), (.82, .24, .12, 6), (.22, .50, .14, 5)]
YEL, ORG = (255, 232, 130), (255, 160, 50)
LIGHTS = [(.30, .12, .055, YEL, 1), (.47, .08, .045, YEL, 1), (.63, .24, .060, YEL, 1),
          (.71, .10, .050, YEL, 1), (.38, .40, .040, YEL, 1), (.80, .40, .045, YEL, 1),
          (.94, .30, .040, YEL, 1), (.54, .48, .040, YEL, 1), (.06, .30, .035, YEL, 1),
          (.86, .14, .080, ORG, 0)]                # x, y, radius, colour, core (last: moon)
SKY = [(12, 22, 84), (30, 66, 170), (56, 124, 212), (120, 200, 220), (232, 244, 218)]
MTN = [(30, 48, 110), (55, 85, 155), (85, 120, 180)]
HILL = [(14, 30, 70), (34, 72, 105), (62, 120, 125)]
DARK = [(8, 16, 36), (18, 38, 60), (34, 70, 78)]
CYP = [(4, 12, 12), (14, 38, 32), (38, 80, 56), (96, 126, 70)]

def sky(t):
    x, y = X, Y
    for i, (cx, cy, s, a) in enumerate(SWIRLS):
        x, y = twirl(x, y, cx, cy, s, a * (1 + .2 * np.sin(t * .6 + i)))
    phi = 62 * (y + .05 * np.sin(8 * x - t * .5)) + 4 * np.sin(17 * x + 3 * y) - t * 1.6
    wave = np.sin(21 * (y + .05 * np.sin(8 * x - t * .5)) - t * .8) * .5 + .5   # big bands
    glow = .45 + .55 * np.exp(-((Y - .33) / .28) ** 2)        # brighter across the middle
    v = glow * (.25 + .95 * wave ** 1.1) * (.75 + .25 * (np.sin(phi) * .5 + .5)) + .1
    return phi, ramp(SKY, v)

def stars(t):
    h, c = np.zeros_like(X), np.zeros(X.shape + (3,))
    for i, (sx, sy, r, tint, core) in enumerate(LIGHTS):
        d = np.hypot(X - sx, Y - sy)                            # glowing, pulsing rings
        ring = .55 + .45 * np.cos(d / r * 6 - t * 2 + i)
        s = np.exp(-(d / (r * 1.25)) ** 2) * ring + core * (d < r * .3)
        c = np.where((s > h)[..., None], np.array(tint, float), c); h = np.maximum(h, s)
    cres = (np.hypot(X - .86, Y - .14) < .055) & (np.hypot(X - .89, Y - .128) > .044)  # moon
    return np.clip(np.where(cres, 1., h), 0, 1), np.where(cres[..., None], (255, 225, 120), c)

def frame(t):
    phi, col = sky(t)
    fixed = np.full((H, W), " ", dtype="<U1")
    def paint(m, c, p, ch=" "):
        nonlocal phi, col, fixed
        col, phi = np.where(m[..., None], c, col), np.where(m, p, phi)
        fixed = np.where(m, ch, fixed)
    h, sc = stars(t)
    a = np.clip(h * 1.5, 0, 1)[..., None] * (h > .06)[..., None]
    col = col * (1 - a) + sc * a
    glyph = np.array(list(" *oO@"))[np.digitize(h, [.3, .45, .65, .85])]
    fixed = np.where(h > .3, glyph, fixed)
    ridge = .575 + .03 * np.sin(6 * X + .5) + .018 * np.sin(15 * X + 2) + .008 * np.sin(33 * X)
    p = 95 * (Y + .025 * np.sin(9 * X)) - t                     # far blue mountains
    paint(Y > ridge, strokes(p, MTN), p)
    p = 70 * (Y + .03 * np.sin(5 * X + 1)) + 6 * np.sin(17 * X) + t * .8
    paint(Y > .70 + .03 * np.sin(4 * X + 1) + .015 * np.sin(11 * X), strokes(p, HILL), p)
    rng = np.random.default_rng(3)                              # the village
    spec = [(.30, .95), (.025, .05), (.02, .04), (.80, .90)]    # x, width, height, base
    houses = [tuple(rng.uniform(l, u) for l, u in spec) for _ in range(30)]
    houses.sort(key=lambda q: q[3])
    for i, (x0, w, hh, yb) in enumerate(houses):
        body = (X > x0) & (X < x0 + w) & (Y > yb - hh) & (Y < yb)
        k = (Y - yb + hh + .016) / .016                # 0 at the roof tip, 1 at the eaves
        roof = (k > 0) & (k <= 1) & (abs(X - x0 - w / 2) < (w / 2 + .004) * k)
        paint(body | roof, (30, 40, 90) if i % 2 else (46, 60, 115), 0 * X, "#")
        win = (abs(X - x0 - w * .3) < .004) & (abs(Y - yb + hh / 2) < .005)
        win &= np.sin(t * 3 + i * 5) > -.7                       # windows flicker
        paint(body & win, (255, 215, 90), 0 * X, "@")
    paint(((Y > .50) & (Y < .70) & (abs(X - .60) < .014 * (Y - .50) / .2)) |
          ((abs(X - .60) < .016) & (Y >= .70) & (Y < .84)), (14, 20, 56), 0 * X, "#")   # church
    p = 60 * (Y + .04 * np.sin(7 * X + 2)) + 8 * np.sin(13 * X) - t
    paint(Y > .88 + .02 * np.sin(5 * X), strokes(p, DARK), p)
    s = np.clip((Y - .04) / (A - .06), 0, 1)                    # the cypress: a dark flame
    cx = .17 + .02 * s * np.sin(9 * s - t * .7)
    p = 190 * (X - cx) + 60 * s + 6 * np.sin(25 * s + t)
    edge = .10 * s ** .75 * (1 + .1 * np.sin(38 * s + 30 * X - t * 1.4))
    paint((abs(X - cx) < edge) & (Y > .04), strokes(p, CYP), p)
    gx, gy = np.gradient(phi, 1 / W, axis=1), np.gradient(phi, A / H, axis=0)
    ang = np.arctan2(-gx, -gy) % np.pi                           # direction of the stroke
    k = ((ang + np.pi / 8) // (np.pi / 4)).astype(int) % 4
    lum = col @ [.3, .59, .11] / 255
    tier = np.digitize(lum + (NOISE - .5) * .14, [.3, .55, .8])   # brightness -> weight
    chars = np.array([list("-/|\\"), list("~/!\\"), list("=/I\\"), list("#%#%")])[tier, k]
    return np.where(fixed != " ", fixed, chars), np.clip(col, 0, 255).astype(np.uint8)

def main():
    pygame.init()
    setup(120, 62)
    cell_w, cell_h = 8, 15
    screen = pygame.display.set_mode((W * cell_w, H * cell_h))
    pygame.display.set_caption("Starry Night — ASCII Art")
    font = pygame.font.SysFont("consolas,dejavusansmono,monospace", 14)
    clock = pygame.time.Clock()
    start = pygame.time.get_ticks()
    running = True
    try:
        while running:
            for event in pygame.event.get():
                if event.type == pygame.QUIT or (event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE):
                    running = False
            if not running:
                break
            t = (pygame.time.get_ticks() - start) / 1000
            chars, colors = frame(t)
            screen.fill((0, 0, 0))
            for y, (row, rgb_row) in enumerate(zip(chars, colors.tolist())):
                for x, (ch, rgb) in enumerate(zip(row, rgb_row)):
                    glyph = font.render(str(ch), True, rgb)
                    screen.blit(glyph, glyph.get_rect(center=(x * cell_w + cell_w // 2, y * cell_h + cell_h // 2)))
            pygame.display.flip()
            clock.tick(30)
    finally:
        pygame.quit()


if __name__ == "__main__":
    main()
