"""Golden Koi — The Endless Flow.

Run with Python 3.13 and pygame. Space pauses, H toggles branding,
G toggles glow, and Esc exits. Scene.render(t) takes seconds.
"""
import math
import random
from time import perf_counter

import pygame

WIDTH, HEIGHT = 1080, 1119
CENTER = (WIDTH / 2, HEIGHT / 2)
LOOP_SECONDS = 15
TAU = math.tau
RADIUS = 286
RAMP = ".:-=+*%#@"
PALETTES = (
    ((45, 20, 10), (152, 74, 29), (236, 156, 67), (255, 230, 170)),
    ((34, 31, 26), (117, 108, 89), (220, 211, 188), (255, 249, 230)),
)
# Half widths from the nose through the shoulders to the caudal peduncle.
PROFILE = ((0, 0), (8, 21), (25, 36), (57, 49), (105, 56), (157, 55),
           (211, 47), (267, 37), (318, 26), (367, 15), (399, 9), (428, 10))


def clamp(value):
    return max(0.0, min(1.0, value))


def smooth(value):
    value = clamp(value)
    return value * value * (3 - 2 * value)


def mix(a, b, weight):
    return tuple(round(x + (y - x) * weight) for x, y in zip(a, b))


def ink(palette, value):
    level = clamp(value) * 3
    index = min(2, int(level))
    return mix(palette[index], palette[index + 1], level - index)


def half_width(s):
    for (a, left), (b, right) in zip(PROFILE, PROFILE[1:]):
        if s <= b:
            return left + (right - left) * smooth((s - a) / (b - a))
    return PROFILE[-1][1]


def flecks(s, n, variant):
    """Soft, irregular pigment boundaries in the fish's own coordinates."""
    cloud = (math.sin(.034 * s + .075 * n + variant)
             + .69 * math.cos(.063 * s - .057 * n + 1.2)
             + .38 * math.sin(.113 * s + .13 * n))
    return smooth((cloud - .12) / .86)


def anatomy():
    """Sample the body surface and translucent fins in spine coordinates."""
    rng = random.Random(186)
    skin, fins, face = [], [], []

    for s in range(3, 429, 6):
        width = half_width(s)
        for n in range(-int(width / 6) * 6, int(width) + 1, 6):
            eye_distance = math.hypot(s - 34, abs(n) - 33)
            if eye_distance < 7:
                continue
            v = n / width
            depth = math.sqrt(max(0, 1 - v * v))
            light = .25 + .49 * depth + .14 * v
            if s >= 69:
                row = round(n / 8)
                scale = math.cos((s + (row % 2) * 5 - 5 * (n / 25) ** 2) * TAU / 11)
                light += .12 * max(0, scale) ** 3 * depth
                light -= .05 * abs(math.sin(n * TAU / 16))
            noise = rng.random()
            light += (noise - .5) * .10
            if s < 70:
                light += .08 * math.exp(-((s - 33) / 31) ** 2 - (n / 24) ** 2)
            if abs(v) > .88:
                light += .07
            char = RAMP[min(8, int(clamp(light + .10 * noise) * 9))]
            skin.append((s, n, char, light))

    # Pectoral and pelvic fins. Curved rays spread from each root.
    for root, length, span in ((74, 105, 90), (234, 69, 55)):
        for side in (-1, 1):
            for ray in range(14):
                cross = ray / 13
                for j in range(1, 22):
                    q = j / 22
                    s = root + q * length * (.56 + .44 * cross)
                    n = side * (half_width(root) * .66 + span * q * math.sin(.33 + cross * 2.0)
                                - 15 * q * q)
                    value = (.43 + .18 * (ray % 3 == 0)) * (1 - .52 * q)
                    fins.append((s, n, ".:+*"[(ray + j // 3) % 4], value, q * side))

    # Two supple caudal lobes with a tapering fork and radial fin rays.
    for side in (-1, 1):
        for ray in range(17):
            cross = ray / 16
            for j in range(1, 29):
                q = j / 28
                length = 78 + 49 * math.sin(cross * math.pi * .81)
                s = 416 + q * length
                n = side * (3 + q ** .85 * (9 + 59 * cross)
                            + 11 * math.sin(math.pi * q) * cross)
                value = (.56 + .12 * (ray % 4 == 0)) * (1 - .62 * q)
                fins.append((s, n, ".:+*"[(ray + j // 3) % 4], value, q * side))

    # A narrow dorsal crest and bright flecks along the gill plates.
    for s in range(116, 329, 6):
        n = 4 + 7 * math.sin((s - 116) / 213 * math.pi)
        face.append((s, n, '+' if s % 5 else '*', .79))
    for side in (-1, 1):
        for j in range(10):
            v = j / 9
            face.append((68 + 14 * math.sin(v * math.pi), side * (20 + v * 24), ':', .51))
        for j in range(9):
            q = j / 8
            face.append((11 - q * 35, side * (13 + 20 * q + 7 * q * q), '.' if j > 4 else ':',
                         .66 - .41 * q))
    return skin, fins, face


SKIN, FINS, DETAILS = anatomy()


class Koi:
    def __init__(self, variant, font):
        self.variant = variant
        self.font = font
        self.glyphs = {}
        self.skin = [(s, n, self.glyph(char, value, flecks(s, n, variant)))
                     for s, n, char, value in SKIN]
        self.fins = [(s, n, self.glyph(char, value, .25), flex)
                     for s, n, char, value, flex in FINS]
        self.details = [(s, n, self.glyph(char, value, .05))
                        for s, n, char, value in DETAILS]
        self.eye = font.render('o', True, (191, 135, 69) if variant == 0 else (191, 181, 151))
        self.glint = font.render('.', True, (255, 229, 178))

    def glyph(self, char, value, patch):
        v = round(clamp(value) * 20)
        p = round(clamp(patch) * 7)
        key = (char, v, p)
        if key not in self.glyphs:
            color = ink(PALETTES[self.variant], v / 20)
            if self.variant == 1:
                color = mix(color, ink(PALETTES[0], v / 20), p / 7 * .68)
            else:
                color = mix(color, (106, 37, 13), p / 7 * .48)
            self.glyphs[key] = self.font.render(char, True, color)
        return self.glyphs[key]

    def orbit(self, phase):
        angle = phase - 1.13 + self.variant * math.pi
        radius = RADIUS + 13 * math.sin(2 * phase + .5)
        return angle, radius

    def pose(self, phase, s, heading, radius):
        """Traveling body wave in the radial direction of the swimming path."""
        bend = heading - s / (RADIUS + 15)
        q = clamp(s / 540)
        sway = (.7 + 33 * q ** 1.8) * math.sin(6 * phase - s * .024 + self.variant * .7)
        radial = radius + sway
        return (CENTER[0] + radial * math.cos(bend),
                CENTER[1] + radial * math.sin(bend))

    def draw(self, canvas, phase):
        # Derive the cross section from the animated spine tangent.
        heading, radius = self.orbit(phase)
        spine = {}
        x, y = self.pose(phase, -26, heading, radius)
        for s in range(-26, 547):
            x2, y2 = self.pose(phase, s + 1, heading, radius)
            length = math.hypot(x2 - x, y2 - y)
            spine[s] = (x, y, -(y2 - y) / length, (x2 - x) / length)
            x, y = x2, y2

        def point(s, n):
            x, y, nx, ny = spine[round(s)]
            return x + n * nx, y + n * ny

        def place(s, n, glyph):
            x, y = point(s, n)
            return glyph, (round(x - glyph.get_width() / 2), round(y - glyph.get_height() / 2))

        flutter = 6 * phase + self.variant
        blits = [place(s, n + 7 * flex * math.sin(flutter - s * .023), glyph)
                 for s, n, glyph, flex in self.fins]
        blits.extend(place(s, n, glyph) for s, n, glyph in self.skin)
        blits.extend(place(s, n, glyph) for s, n, glyph in self.details)
        for side in (-1, 1):
            blits.append(place(34, side * 33, self.eye))
            blits.append(place(29, side * 34, self.glint))
        canvas.blits(blits, doreturn=False)

    def water(self, canvas, glow, phase):
        """Soft light near the shoulders, with particulate wake behind the tail."""
        heading, radius = self.orbit(phase)
        palette = PALETTES[self.variant]
        for j in range(98):
            q = j / 98
            noise = math.sin(j * 64.7 + self.variant * 10)
            bend = heading - 1.73 - q * .84
            spread = (19 + q * 51) * noise
            r = radius + spread + 13 * math.sin(3 * phase - q * 7 + j * .23)
            x = CENTER[0] + r * math.cos(bend)
            y = CENTER[1] + r * math.sin(bend)
            level = (.08 + .19 * (1 - q) ** 2) * (.73 + .27 * math.sin(5 * phase + j))
            color = mix((4, 9, 12), palette[2], level)
            pygame.draw.circle(canvas, color, (int(x), int(y)), 1 if j % 13 else 2)
        if glow is not None:
            for s, gain in ((53, .85), (111, 1), (174, .74), (234, .42)):
                x, y = self.pose(phase, s, heading, radius)
                glow.add(x, y, gain, self.variant)


class Glow:
    SCALE = 6

    def __init__(self):
        self.surface = pygame.Surface((WIDTH // self.SCALE, HEIGHT // self.SCALE))
        self.stamps = {}
        for variant, color in enumerate(((22, 12, 3), (17, 15, 10))):
            for gain in (.85, 1, .74, .42):
                stamp = pygame.Surface((60, 60))
                for y in range(60):
                    for x in range(60):
                        amount = math.exp(-((x - 29.5) ** 2 + (y - 29.5) ** 2) / 76)
                        stamp.set_at((x, y), tuple(round(channel * gain * amount) for channel in color))
                self.stamps[variant, gain] = stamp
        self.full = pygame.Surface((WIDTH, HEIGHT))

    def add(self, x, y, gain, variant):
        self.surface.blit(self.stamps[variant, gain],
                          (round(x / self.SCALE) - 30, round(y / self.SCALE) - 30),
                          special_flags=pygame.BLEND_RGB_ADD)

    def composite(self, target):
        pygame.transform.smoothscale(self.surface, target.get_size(), self.full)
        target.blit(self.full, (0, 0), special_flags=pygame.BLEND_RGB_ADD)


class Scene:
    def __init__(self):
        self.canvas = pygame.Surface((WIDTH, HEIGHT))
        font = pygame.font.SysFont('consolas,couriernew,monospace', 10, bold=True)
        self.fish = (Koi(0, font), Koi(1, font))
        self.glow = Glow()
        self.show_glow = True
        self.show_branding = True
        self.water = self.background()
        self.labels = self.branding()
        rng = random.Random(356)
        self.particles = [(rng.randrange(WIDTH), rng.randrange(82, HEIGHT - 85),
                           rng.random() * TAU, rng.random()) for _ in range(180)]

    def background(self):
        surface = pygame.Surface((120, 124))
        for y in range(surface.get_height()):
            for x in range(surface.get_width()):
                distance = ((x - 60) / 46) ** 2 + ((y - 61) / 52) ** 2
                light = math.exp(-distance)
                surface.set_at((x, y), (2 + int(4 * light), 5 + int(10 * light),
                                       8 + int(13 * light)))
        return pygame.transform.smoothscale(surface, (WIDTH, HEIGHT))

    def branding(self):
        overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        font = pygame.font.SysFont('consolas,couriernew,monospace', 15)
        for text, y, align_right, color in (
            ('PYTHONWSUMY / CREATIVE CODING', 34, False, (127, 135, 133)),
            ('003 / GOLDEN KOI', 34, True, (109, 116, 112)),
            ('main.py · PYTHON / ASCII ART', HEIGHT - 55, False, (105, 114, 112)),
            ('@pythonwsumy', HEIGHT - 55, True, (119, 120, 108)),
        ):
            label = font.render(text, True, color)
            x = WIDTH - 42 - label.get_width() if align_right else 42
            overlay.blit(label, (x, y))
        for y in (63, HEIGHT - 74):
            pygame.draw.line(overlay, (30, 42, 45), (42, y), (WIDTH - 42, y))
        return overlay

    def render(self, seconds):
        phase = (seconds % LOOP_SECONDS) * TAU / LOOP_SECONDS
        self.canvas.blit(self.water, (0, 0))
        for x, y, seed, depth in self.particles:
            x += 12 * math.sin(phase + seed)
            y += 16 * math.cos(phase + seed * 2)
            brightness = .11 + .28 * depth * (.7 + .3 * math.sin(3 * phase + seed))
            color = mix((4, 9, 14), (105, 118, 110), brightness)
            pygame.draw.circle(self.canvas, color, (round(x), round(y)), 2 if depth > .98 else 1)
        active_glow = self.glow if self.show_glow else None
        if active_glow:
            active_glow.surface.fill((0, 0, 0))
        for koi in self.fish:
            koi.water(self.canvas, active_glow, phase)
        if active_glow:
            active_glow.composite(self.canvas)
        for koi in self.fish:
            koi.draw(self.canvas, phase)
        if self.show_branding:
            self.canvas.blit(self.labels, (0, 0))
        return self.canvas


def main():
    pygame.init()
    try:
        desktop_w, desktop_h = pygame.display.get_desktop_sizes()[0]
        scale = min(1, (desktop_w - 65) / WIDTH, (desktop_h - 110) / HEIGHT)
        screen = pygame.display.set_mode((round(WIDTH * scale), round(HEIGHT * scale)), pygame.RESIZABLE)
        pygame.display.set_caption('Golden Koi — The Endless Flow')
        scene = Scene()
        clock = pygame.time.Clock()
        elapsed = 0.0
        previous = perf_counter()
        paused = False
        running = True
        last_frame = None
        scaled = None

        while running:
            now = perf_counter()
            if not paused:
                elapsed += now - previous
            previous = now
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    running = False
                elif event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_ESCAPE:
                        running = False
                    elif event.key == pygame.K_SPACE:
                        paused = not paused
                    elif event.key == pygame.K_h:
                        scene.show_branding = not scene.show_branding
                    elif event.key == pygame.K_g:
                        scene.show_glow = not scene.show_glow
            if not running:
                break

            sw, sh = screen.get_size()
            index = int(elapsed * 60)
            state = (index, sw, sh, scene.show_glow, scene.show_branding)
            if state != last_frame:
                image = scene.render(index / 60)
                factor = min(sw / WIDTH, sh / HEIGHT)
                size = (max(1, round(WIDTH * factor)), max(1, round(HEIGHT * factor)))
                if size != image.get_size():
                    if scaled is None or scaled.get_size() != size:
                        scaled = pygame.Surface(size)
                    image = pygame.transform.smoothscale(image, size, scaled)
                screen.fill((2, 5, 8))
                screen.blit(image, ((sw - size[0]) // 2, (sh - size[1]) // 2))
                pygame.display.flip()
                last_frame = state
            clock.tick(60)
    finally:
        pygame.quit()


if __name__ == '__main__':
    main()
