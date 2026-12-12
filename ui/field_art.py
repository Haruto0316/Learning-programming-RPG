"""地形と同じ座標から、章ごとの背景をマップ移動時に一度だけ描く。"""

from functools import lru_cache
from random import Random
from typing import NamedTuple

import pygame
from pygame import draw

from world.map_data import World


class Palette(NamedTuple):
    ground: str
    road: str
    leaf: str
    roof: str
    accent: str
    water: str


PALETTES = {
    "village": Palette("#90c959", "#f5d897", "#529831", "#ab6686", "#ffbb46", "#329bce"),
    "dawn-town": Palette("#b4ca62", "#ffdfa0", "#9ab133", "#ce5a42", "#ffbd46", "#42b2c0"),
    "paper-town": Palette("#c39559", "#f2cd8a", "#ce5e35", "#565279", "#ff7346", "#538cb2"),
    "grove-town": Palette("#6bab58", "#e3bf74", "#268150", "#bd6442", "#fde579", "#2e9ba0"),
    "canal": Palette("#76be84", "#f0d6a6", "#278562", "#308da9", "#f08248", "#208cc1"),
    "crystal-town": Palette("#99cccb", "#d6edef", "#4d98a1", "#8478bf", "#83f5fd", "#438bd3"),
    "forge": Palette("#a3785b", "#deb27d", "#bb6732", "#97483e", "#ffa53f", "#bf462c"),
    "wind-town": Palette("#95ca96", "#f3dfad", "#4a997e", "#5573b8", "#ffe39b", "#4296bf"),
    "star-town": Palette("#396575", "#8299a4", "#23605f", "#585796", "#ffe38b", "#235999"),
    "harbor-town": Palette("#7db599", "#ecd4a0", "#337f72", "#365fa0", "#ef6245", "#227eae"),
    "archive": Palette("#936f52", "#9f3e3b", "#714533", "#674338", "#ffcf6a", "#387a94"),
    "ice": Palette("#a2cbdf", "#e4f5fa", "#5487b8", "#4984b0", "#affffe", "#3276a8"),
    "grove": Palette("#478749", "#b9ac60", "#277344", "#785445", "#d5f482", "#298c92"),
    "workshop": Palette("#795955", "#af805b", "#885534", "#5e4142", "#ffb84d", "#24a1a4"),
    "tower": Palette("#888fc1", "#c8cced", "#685fa0", "#625b93", "#9af4fb", "#5562a8"),
    "garden": Palette("#306859", "#78a48c", "#187061", "#3c6274", "#ffdd78", "#1b89a0"),
    "echo": Palette("#456182", "#594c8c", "#425678", "#333656", "#80e9f5", "#326d97"),
    "records": Palette("#58487c", "#9273ac", "#8858c2", "#443660", "#e1baff", "#4635a2"),
    "citadel": Palette("#adad59", "#e5c586", "#ae7435", "#766357", "#ffce6e", "#318499"),
    "castle": Palette("#493a50", "#902843", "#76394e", "#453347", "#ff8849", "#e94926"),
}
ROOMS = {"archive", "echo", "tower", "records", "workshop", "castle"}
RUGS = {"archive", "echo", "castle"}
WATER = "~R"
HOUSES = "BCHMS"
U = 22  # 1マス。最後に整数倍に拡大する。


@lru_cache(maxsize=512)
def shade(color: str, change: int) -> tuple[int, int, int]:
    r, g, b, _ = pygame.Color(color)
    return tuple(max(0, min(255, c + delta)) for c, delta in (
        (r, change), (g, int(change * .86)), (b, int(change * .61))))


def star(s, x, y, color):
    draw.line(s, color, (x - 2, y), (x + 2, y))
    draw.line(s, color, (x, y - 3), (x, y + 3))
    s.set_at((x, y), "#ffffff")


class Landscape:
    def __init__(self, world: World):
        self.world = world
        self.theme = world.theme
        self.p = PALETTES.get(world.theme, PALETTES["village"])
        self.rng = Random(world.id)
        self.width, self.height = len(world.tiles[0]), len(world.tiles)
        self.s = pygame.Surface((self.width * U, self.height * U))

    def tile(self, x, y):
        if 0 <= x < self.width and 0 <= y < self.height:
            return self.world.tiles[y][x]
        return " "

    def render(self, tile_size: int) -> pygame.Surface:
        self.terrain()
        self.roads()
        for y, row in enumerate(self.world.tiles):
            for x, c in enumerate(row):
                if c in WATER or self.bridge(x, y):
                    self.pool(x, y)
        # 手前の木の枝や軒が奥のものに重なるように並べる。
        for y, row in enumerate(self.world.tiles):
            for x, c in enumerate(row):
                left, top = x * U, y * U
                if c in HOUSES:
                    if c not in (self.tile(x - 1, y), self.tile(x, y - 1)):
                        w = h = 1
                        while self.tile(x + w, y) == c:
                            w += 1
                        while self.tile(x, y + h) == c:
                            h += 1
                        self.house(left, top, w * U, h * U, c)
                elif c in "PT":
                    self.tree(left, top)
                elif c == "#":
                    self.barrier(x, y)
                elif c in "FDLAW":
                    self.prop(left, top, c)
                elif self.bridge(x, y):
                    self.planks(left, top)
        return pygame.transform.scale(self.s, (self.width * tile_size, self.height * tile_size))

    def terrain(self):
        s, p, rng = self.s, self.p, self.rng
        g = p.ground
        s.fill(g)
        width, height = s.get_size()
        if self.theme in ROOMS:
            wood = self.theme in ("archive", "workshop")
            w, h = (33, 6) if wood else (22, 11)
            for y in range(0, height, h):
                for x in range(-w if y // h % 2 else -w // 2, width, w):
                    s.fill(shade(g, -17), (x, y, w, h))
                    s.fill(shade(g, rng.randrange(-5, 6)), (x, y, w - 1, h - 1))
                    s.fill(shade(g, 13), (x + 1, y, w - 3, 1))
                    s.fill(shade(g, -9), (x + 2, y + 2, rng.randint(2, w - 5), 1))
            if self.theme in ("castle", "workshop", "echo"):
                for cx, cy in ((121, 77), (264, 143), (418, 209)):
                    ink = shade(g, 28)
                    for r in (38, 33, 18):
                        draw.circle(s, ink, (cx, cy), r, 1)
                    for sign in (-1, 1):
                        draw.polygon(s, ink, [(cx, cy - 32 * sign), (cx + 28, cy + 16 * sign),
                                              (cx - 28, cy + 16 * sign)], 1)
                    for dx, dy in ((0, 33), (0, -33), (33, 0), (-33, 0)):
                        star(s, cx + dx, cy + dy, p.accent)
            if not wood:
                for x in range(33, width, 66):
                    for y in range(33, height, 66):
                        draw.lines(s, shade(g, 22), True, [(x, y - 8), (x + 8, y), (x, y + 8), (x - 8, y)])
                        star(s, x, y, p.accent)
            return

        for _ in range(580):
            x, y = rng.randrange(width), rng.randrange(height)
            tint = shade(g, rng.choice((-8, -5, 5, 9)))
            for i in range(4):
                draw.ellipse(s, tint, (x + rng.randint(-8, 8), y + rng.randint(-6, 6), 16, 8))
        for _ in range(4600):
            x, y = rng.randrange(width), rng.randrange(height)
            s.fill(shade(g, rng.choice((-16, -9, 15, 21))), (x, y, rng.randint(1, 3), 1))
        for _ in range(540):
            x, y = rng.randrange(width), rng.randrange(height)
            if self.theme == "ice":
                if rng.random() < .10:
                    star(s, x, y, "#f5ffff")
                continue
            for dx, dy in ((-2, -1), (0, 0), (2, -1)):
                s.fill(shade(g, -32), (x + dx, y + dy, 2, 2))
                s.fill(shade(g, 25), (x + dx, y + dy, 1, 1))
            if rng.random() < .18:
                color = rng.choice(("#fffcef", "#ffcc5a", "#ffaaad", "#dfbaff"))
                for dx, dy in ((-2, -2), (1, -4), (3, -1)):
                    draw.circle(s, color, (x + dx, y + dy), 2)
                    s.set_at((x + dx, y + dy), "#dc8132")
        if self.theme != "ice":
            for _ in range(115):
                a, b = rng.randrange(width), rng.randrange(height)
                for dx, dy in ((-3, 0), (2, 0), (0, -2)):
                    draw.ellipse(s, shade(g, -37), (a + dx, b + dy, 6, 4))
                    draw.ellipse(s, shade(g, -17), (a + dx, b + dy, 5, 3))
                    s.fill(shade(g, 27), (a + dx + 1, b + dy, 2, 1))
        if self.theme in ("garden", "star-town", "grove"):
            for _ in range(86):
                star(s, rng.randrange(width), rng.randrange(height), p.accent)

    def roads(self):
        s, p, rng = self.s, self.p, self.rng
        paths = []
        if self.theme == "village":
            paths = [
                [(3, 11), (5, 11), (5, 9), (8, 9), (8, 10), (12, 10), (12, 4), (19, 4), (19, 6), (22, 6)],
                [(19, 4), (19, 3), (22, 3)], [(12, 9), (22, 9), (22, 6)],
                [(12, 4), (12, 3), (5, 3), (5, 4)], [(7, 3), (7, 4)],
                [(8, 9), (8, 7), (9, 7), (9, 6), (10, 6)],
                [(5, 9), (2, 9), (2, 10)], [(5, 9), (5, 8)],
            ]
        else:
            if self.theme == "grove":
                paths.append([(1, 6), (14, 6), (14, 7), (16, 7), (16, 6), (22, 6)])
            else:
                paths.append([(1, 6), (22 if len(self.world.exits) > 1 or self.theme in RUGS else 20, 6)])
            if any(portal.position == (22, 3) for portal in self.world.exits):
                paths.append([(22, 6), (22, 3)])
            if self.world.encounter is None:
                paths.extend([[(x, 6), (x, y)] for x, y in
                              [*(person.position for person in self.world.people), *self.world.campfires]])
                if self.theme == "canal":
                    paths.extend([[(4, 4), (6, 4)], [(12, 4), (20, 4)], [(18, 4), (18, 6)],
                                  [(12, 8), (20, 8)], [(20, 8), (20, 11), (17, 11)]])
                else:
                    paths.append([(5, 4), (18, 4)])
                    if self.theme == "forge":
                        paths.extend([[(9, 4), (9, 6)], [(11, 8), (7, 8), (7, 11), (17, 11)]])
                    elif self.theme == "crystal-town":
                        paths.append([(11, 7), (12, 7), (12, 9), (13, 9), (13, 11), (15, 11)])
                    else:
                        paths.extend([[(6, 4), (6, 6)], [(17, 4), (17, 6)]])
                        if self.theme in ("paper-town", "star-town"):
                            paths.append([(11, 8), (7, 8), (7, 11), (9, 11)])
                        else:
                            paths.append([(11, 8), (9, 8), (9, 11), (6, 11)])
            elif self.theme not in RUGS:
                for guardian in self.world.guardians:
                    x, y = guardian.position
                    if all(self.tile(x, i) == "." for i in range(min(6, y), max(6, y) + 1)):
                        paths.append([(x, 6), (x, y)])

        for radius, color in [(10, shade(p.ground, -21)), (9, shade(p.road, -26)), (8, p.road)]:
            for path in paths:
                points = [(x * U + 11, y * U + 11) for x, y in path]
                draw.lines(s, color, False, points, radius * 2)
                for point in points:
                    draw.circle(s, color, point, radius)
        if self.theme in RUGS:
            for y in (134, 152):
                s.fill(p.accent, (U, y, s.get_width() - 2 * U, 1))
            for x in range(33, s.get_width() - U, U):
                draw.lines(s, shade(p.road, 37), True, [(x, 137), (x + 8, 143), (x, 149), (x - 8, 143)])
        else:
            for path in paths:
                for (x, y), (xx, yy) in zip(path, path[1:]):
                    for _ in range((abs(x - xx) + abs(y - yy)) * 29):
                        dx, dy = rng.randint(-10, 10), rng.randint(-10, 10)
                        a = rng.randint(min(x, xx) * U, max(x, xx) * U) + 11 + dx
                        b = rng.randint(min(y, yy) * U, max(y, yy) * U) + 11 + dy
                        s.fill(shade(p.road, rng.choice((-21, -10, 12, 21))), (a, b, 2, 1))

    def river_edge(self, x, y):
        return (self.theme in ("village", "canal", "harbor-town")
                and y == self.height - 1 and 0 <= x < self.width)

    def bridge(self, x, y):
        return self.tile(x, y) == "." and self.tile(x, y - 1) in WATER and self.tile(x, y + 1) in WATER

    def pool(self, x, y):
        s, p, rng = self.s, self.p, self.rng
        a, b = x * U, y * U
        hot = self.theme == "castle"
        for d, color in enumerate((shade(p.ground, -64), shade(p.water, -34), shade(p.water, 46), p.water)):
            # 隣同士の水面はつなぎ、外側にだけ土手を描く。
            left, top, right, bottom = [
                0 if self.tile(i, j) in WATER or self.bridge(i, j) or self.river_edge(i, j) else d
                for i, j in ((x - 1, y), (x, y - 1), (x + 1, y), (x, y + 1))]
            draw.rect(s, color, (a + left, b + top, U - left - right, U - top - bottom),
                      border_top_left_radius=4 if left and top else 0,
                      border_top_right_radius=4 if right and top else 0,
                      border_bottom_left_radius=4 if left and bottom else 0,
                      border_bottom_right_radius=4 if right and bottom else 0)
        for u in range(3, U - 3, 2):
            for edge, v, horizontal in ((top, 2, True), (bottom, U - 3, True),
                                        (left, 2, False), (right, U - 3, False)):
                if edge and rng.random() < .6:
                    dx, dy = (u, v) if horizontal else (v, u)
                    s.fill(shade(p.water, rng.choice((20, 67, 95))), (a + dx, b + dy, 2, 2))
        for i in range(20):
            tint = rng.choice((-15, -6, 12, 23))
            color = ("#ffdf53" if hot else "#a1edff") if i == 1 else shade(p.water, tint)
            s.fill(color, (a + rng.randint(3, 16), b + rng.randint(3, 18), rng.randint(1, 5), 1))

    def planks(self, x, y):
        s = self.s
        for dx in range(0, U, 5):
            w = min(5, U - dx)
            s.fill("#5a352f", (x + dx, y, w, U))
            s.fill("#b37842", (x + dx, y, w - 1, U))
            s.fill("#db9e5a", (x + dx, y, 1, U))
        for dy in (1, 19):
            s.fill("#4e302c", (x, y + dy, U, 2))
            s.fill("#f4bf72", (x, y + dy - 1, U, 1))
            s.fill("#593c30", (x, y + dy - 2, 4, 4))
            s.fill("#e9b169", (x, y + dy - 2, 3, 2))

    def tree(self, x, y):
        s, rng, p = self.s, self.rng, self.p
        cx, cy = x + rng.randint(9, 13), y + rng.randint(4, 8)
        draw.ellipse(s, shade(p.ground, -43), (cx - 8, y + 14, 20, 8))
        s.fill("#442f2a", (cx - 3, y + 9, 6, 12))
        s.fill("#976039", (cx - 2, y + 11, 2, 10))
        tint = rng.randint(-10, 9)
        leaf = p.leaf
        for dx, dy, radius in ((0, 1, 11), (6, 2, 6), (-6, 2, 6), (0, -5, 8)):
            draw.circle(s, shade(leaf, -66), (cx + dx, cy + dy), radius)
        for dx, dy, r in ((1, 4, 7), (6, 1, 6), (-6, 2, 6), (3, -3, 7), (-3, -3, 7), (0, -7, 6)):
            a, b = cx + dx, cy + dy
            base = tint - dx - dy * 3
            for i, light in enumerate((-37, -16, 3, 23)):
                draw.circle(s, shade(leaf, base + light), (a - i // 2, b - i), r - i)
            for _ in range(16):
                u, v = rng.randint(-4, 3), rng.randint(-5, 2)
                s.fill(shade(leaf, base - v * 5 + rng.choice((-20, 1, 29))), (a + u, b + v, 2, 1))
        for _ in range(26):
            a, b = rng.randint(-9, 8), rng.randint(-10, 8)
            if a*a + b*b < 108:
                s.fill(shade(leaf, tint - 34 - b * 3), (cx + a, cy + b, 2, 2))
                s.fill(shade(leaf, tint + 22 - b * 3), (cx + a - 1, cy + b - 1, 2, 1))
        if self.theme in ("garden", "star-town"):
            star(s, cx - 3, cy - 4, p.accent)

    def house(self, x, y, w, h, kind):
        s, p, rng = self.s, self.p, self.rng
        shop, tower = kind in "MS", kind == "C"
        roof = p.accent if shop else p.roof
        if tower:
            roof = "#548535" if self.theme == "village" else p.roof
        elif not shop and (x // U + y // U) % 3 == 0 and y > 2 * U:
            roof = "#c47845" if self.theme != "star-town" else "#43768c"
        wood = "#653c30"
        bottom, mid = y + h, x + w // 2
        wall = "#b1b6ba" if tower else "#e9bf89" if shop else "#f3d9ac"
        if self.theme == "star-town":
            wall = "#a396aa"
        line = "#363040"
        eave = bottom - (min(32, h // 2) if tower else 22)
        draw.polygon(s, shade(p.ground, -52),
                     [(x + 6, eave), (x + w - 3, y + 9 if not tower else eave - 4),
                      (x + w + 3, eave + 1), (x + w + 3, bottom + 2), (x + 6, bottom + 2)])
        s.fill(line, (x + 2, eave, w - 4, bottom - eave))
        s.fill(wall, (x + 3, eave, w - 6, bottom - eave - 3))
        for i in range(eave + 1, bottom - 2, 4):
            s.fill(shade(wall, -29), (x + 3, i, w - 6, 1))
            for j in range(x + 5 + (i // 4 % 2) * 5, x + w - 7, 10):
                s.fill(shade(wall, -35), (j, i, 1, 4))
                s.fill(shade(wall, 12), (j + 1, i + 1, 4, 1))
        for a in (x + 3, x + w - 6):
            s.fill(wood, (a, eave, 3, bottom - eave))
            s.fill("#bd8052", (a, eave, 1, bottom - eave))
        for offset in range(19, w // 2 - 9, 17):
            for a in (mid - offset, mid + offset):
                b = bottom - (24 if tower else 16)
                draw.rect(s, line, (a - 6, b, 12, 12), border_top_left_radius=5, border_top_right_radius=5)
                light = "#79e2ed" if tower else "#ffdb75"
                for dx in (-4, 1):
                    for dy in (2, 6):
                        s.fill(light, (a + dx, b + dy, 3, 3))
                        s.fill("#fff6c2", (a + dx, b + dy, 1, 2))
                s.fill(wood, (a - 7, b + 10, 14, 2))
                if not tower:
                    for dx in range(-5, 6, 2):
                        draw.circle(s, "#417638", (a + dx, b + 10), 2)
                        s.fill(rng.choice(("#ff7c6a", "#fff4af")), (a + dx, b + 8, 2, 2))
        draw.rect(s, wood, (mid - 8, bottom - 17, 16, 17), border_top_left_radius=6, border_top_right_radius=6)
        s.fill("#261f29", (mid - 6, bottom - 14, 12, 14))
        s.fill("#9b5536", (mid - 5, bottom - 13, 3, 13))
        s.fill("#ffdb80", (mid - 4, bottom - 7, 2, 2))
        s.fill("#dad1a8", (mid - 8, bottom - 1, 16, 2))
        s.fill(shade(wall, -69), (x + 3, eave, w - 6, 3))
        # 瓦を一段ごとにずらし、ひさしと棟に光を入れる。
        for i in range(eave - y + 1):
            inset = int((1 - i / (eave - y)) * (w * .34 if tower else 6))
            a, length = x + inset, w - 2 * inset
            s.fill(line, (a, y + i, length, 1))
            band = (12, 3, -11, -38)[i % 4]
            s.fill(shade(roof, band), (a + 1, y + i, length - 2, 1))
            for j in range(a + 2 + i // 4 % 2 * 2, a + length - 2, 5):
                s.set_at((j, y + i), shade(roof, band - 24))
                s.set_at((j + 1, y + i), shade(roof, band + 22))
            for j in (a + 1, a + length - 3):
                s.fill(shade(roof, 36), (j, y + i, 2, 1))
        s.fill(line, (x, eave, w, 2))
        if not tower:
            s.fill(line, (x + 5, y - 2, w - 10, 4))
            s.fill(shade(roof, 32), (x + 6, y - 1, w - 12, 2))
            s.fill(wood, (x + 12, y - 5, 8, 12))
            s.fill("#ac6045", (x + 13, y - 4, 5, 10))
            s.fill("#462d32", (x + 11, y - 6, 10, 3))
        else:
            draw.circle(s, line, (mid, eave - 10), 8)
            draw.circle(s, "#ffe39d", (mid, eave - 10), 6)
            draw.lines(s, line, False, [(mid, eave - 14), (mid, eave - 10), (mid + 3, eave - 9)])
        if shop:
            for j in range(-3, 4):
                a = mid + j * 5 - 2
                draw.rect(s, "#fff2cb" if j % 2 else "#c24436", (a, eave - 4, 5, 9), border_radius=1)
            self.prop(x + w - 22, bottom - 19, "D")

    def prop(self, x, y, kind):
        s, p, rng = self.s, self.p, self.rng
        if kind == "F":
            for dy in (8, 14):
                s.fill("#55392e", (x, y + dy, U, 4))
                s.fill("#d59850", (x, y + dy, U, 2))
            for a in (x + 3, x + 14):
                s.fill("#58352a", (a, y + 4, 5, 17))
                s.fill("#b77a41", (a + 1, y + 3, 3, 16))
                s.fill("#f2c379", (a + 1, y + 3, 2, 12))
        elif kind == "A":
            s.fill("#915a35", (x, y, U, U))
            for i in (1, 12):
                s.fill("#c78a4f", (x + i, y, 8, U))
                for j in (2, 9, 16):
                    draw.circle(s, "#5f421f", (x + i + 4, y + j + 2), 4)
                    draw.circle(s, "#529633", (x + i + 4, y + j), 4)
                    s.fill("#c9ec66", (x + i + 1, y + j - 2, 3, 2))
                    s.fill("#ff942e", (x + i + 4, y + j, 3, 3))
        elif kind == "W":
            for dy, color in ((10, "#49362e"), (7, "#89694b"), (4, "#543f34"), (2, "#e5c693")):
                draw.ellipse(s, color, (x + 1, y + dy, 20, 12))
            draw.ellipse(s, "#353744", (x + 4, y + 4, 14, 8))
            s.fill(p.water, (x + 7, y + 9, 7, 1))
        elif kind == "D":
            s.fill("#503127", (x + 1, y + 3, 20, 18))
            for j in (4, 8, 12, 16):
                s.fill("#bb7736", (x + 2, y + j, 18, 3))
                s.fill("#f4bf6c", (x + 3, y + j, 16, 1))
            color = rng.choice(("#e34723", "#f9ad33", "#6fa73b"))
            for i in range(5, 20, 4):
                for j in (3, 6):
                    draw.circle(s, color, (x + i, y + j), 2)
                    s.set_at((x + i, y + j - 1), "#ffeb89")
        elif kind == "L":
            s.fill("#473039", (x + 9, y + 2, 4, 19))
            s.fill("#473039", (x + 5, y + 18, 12, 3))
            draw.circle(s, "#652c38", (x + 11, y + 3), 7)
            draw.circle(s, p.accent, (x + 11, y + 3), 5)
            s.fill("#fff2a6", (x + 9, y, 3, 6))
            s.fill("#382938", (x + 5, y - 4, 12, 2))

    def barrier(self, col, row):
        s, p, rng = self.s, self.p, self.rng
        x, y = col * U, row * U
        border = col in (0, self.width - 1) or row in (0, self.height - 1)
        if self.theme in ("archive", "echo"):
            s.fill(shade(p.roof, -41), (x, y, U, U))
            for dy in (0, 10):
                for dx in range(2, U - 2, 3):
                    h = rng.randint(5, 8)
                    color = rng.choice(("#b34e3a", "#44888c", "#7b6698", "#bd894e", "#7a9865"))
                    s.fill(color, (x + dx, y + dy + 9 - h, 3, h))
                    s.fill(shade(color, -38), (x + dx, y + dy + 9 - h, 1, h))
                    s.fill(p.accent, (x + dx + 1, y + dy + 7, 2, 1))
                s.fill(shade(p.roof, 20), (x, y + dy, U, 2))
                s.fill(shade(p.roof, 70), (x, y + dy, U, 1))
            if border and (row + col) % 5 == 0:
                self.prop(x, y + 2, "L")
            return
        if self.theme in ("ice", "records", "crystal-town"):
            draw.ellipse(s, shade(p.ground, -54), (x, y + 12, U, 10))
            for a, b, h in ((x + 6, y + 17, 15), (x + 12, y + 19, rng.randint(18, 28)), (x + 17, y + 20, 12)):
                draw.polygon(s, shade(p.leaf, -30), [(a - 5, b), (a - 5, b - h + 6), (a, b - h),
                                                     (a + 5, b - h + 6), (a + 4, b)])
                draw.polygon(s, p.accent, [(a - 4, b - 2), (a - 4, b - h + 6), (a, b - h + 1)])
                draw.polygon(s, p.leaf, [(a, b), (a, b - h + 2), (a + 4, b - h + 6), (a + 3, b)])
                s.fill("#ffffff", (a - 2, b - h + 5, 1, 5))
            return
        if self.theme in ROOMS or self.theme in ("forge", "citadel", "garden") and not border:
            s.fill(shade(p.roof, -33), (x, y, U, U))
            for j in range(4):
                for i in (0, 11):
                    a, b = x + i, y + j * 5
                    s.fill(shade(p.roof, rng.randint(-4, 12)), (a, b, 10, 4))
                    s.fill(shade(p.roof, 36), (a, b, 10, 1))
            s.fill(shade(p.roof, 49), (x, y, U, 3))
            if not border or (row + col) % 4 == 0:
                if self.theme == "workshop":
                    for radius, color in ((9, "#392e35"), (7, "#d99450"), (4, "#875236"), (2, p.accent)):
                        draw.circle(s, color, (x + 11, y + 10), radius)
                    for dx, dy in ((0, 7), (0, -7), (7, 0), (-7, 0)):
                        s.fill("#f6c77a", (x + 10 + dx, y + 9 + dy, 2, 2))
                elif self.theme == "castle" and not border:
                    draw.ellipse(s, "#211d31", (x + 2, y + 10, 18, 10))
                    s.fill("#c0834a", (x + 3, y + 10, 16, 3))
                    draw.polygon(s, "#f35522", [(x + 4, y + 10), (x + 3, y), (x + 7, y + 4),
                                                (x + 12, y - 8), (x + 17, y + 1), (x + 16, y + 10)])
                    draw.polygon(s, "#ffdf62", [(x + 7, y + 10), (x + 11, y + 1), (x + 14, y + 10)])
                elif self.theme == "castle":
                    draw.polygon(s, "#932333", [(x + 4, y + 2), (x + 18, y + 2),
                                               (x + 18, y + 16), (x + 11, y + 21), (x + 4, y + 16)])
                    star(s, x + 11, y + 10, p.accent)
                elif self.theme == "tower":
                    draw.ellipse(s, "#40365f", (x + 2, y + 10, 18, 11))
                    for i in range(4):
                        draw.ellipse(s, shade(p.ground, 12 * i), (x + 2 + i, y + 9 - i * 3, 18 - i * 2, 8))
                    star(s, x + 11, y + 1, p.accent)
                else:
                    self.prop(x, y, "L")
            return
        if self.river_edge(col, row):
            # 川はマップ端で終わる。渡れる橋は実際の通路だけに描く。
            self.pool(col, row)
        elif row == 0 and self.theme not in ("grove", "grove-town", "garden", "star-town"):
            s.fill("#6e4933", (x, y, U, U))
            for i in range(0, U, 4):
                height = rng.randint(10, 19)
                s.fill("#95613d", (x + i, y, 3, height))
                s.fill("#c59455", (x + i, y + 3, 1, height - 5))
                draw.circle(s, shade(p.leaf, rng.randint(-10, 25)), (x + i, y), rng.randint(5, 9))
            if col % 4 == 0:
                self.tree(x, y)
        else:
            self.tree(x, y)
