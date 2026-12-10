"""攻撃と討伐を、短いアニメーションとして描く。"""

import math

import pygame

CAST_OUTPUT_MS = 1200

PHASE_MS = {"staff": 220, "fire": 260, "water": 260, "wind": 260,
            "counter": 200, "block": 210, "defeat": 470, "summon": 325}
COLORS = {
    "staff": ("#ffdf91", "#fff3d1"),
    "fire": ("#ff7746", "#ffe788"),
    "water": ("#55c8ef", "#e0faff"),
    "wind": ("#66d6a8", "#e0ffe8"),
    "counter": ("#ed827e", "#ffe2d0"),
    "block": ("#72ccaa", "#c6f6e3"),
    "defeat": ("#eabd64", "#fff2c1"),
    "summon": ("#ddae69", "#fff2c1"),
}


def active_effect(effects: tuple[str, ...], elapsed_ms: int) -> tuple[str, float] | None:
    phase = active_phase(effects, elapsed_ms)
    return (phase[1], phase[2]) if phase else None


def active_phase(effects: tuple[str, ...], elapsed_ms: int) -> tuple[int, str, float] | None:
    for index, kind in enumerate(effects):
        duration = PHASE_MS[kind]
        if elapsed_ms < duration:
            return index, kind, elapsed_ms / duration
        elapsed_ms -= duration
    return None


def draw_effect(surface: pygame.Surface, kind: str, progress: float, source: tuple[int, int],
                target: tuple[int, int], scale: float) -> None:
    color, bright = COLORS[kind]
    x, y = target
    width = max(1, round(3 * scale))

    def ring(radius: float, shade: str = color) -> None:
        pygame.draw.circle(surface, shade, (x, y), max(1, round(radius * scale)), width)

    if kind == "summon":
        ring(17 + 28 * progress)
        ring(10 + 18 * progress, bright)
        return
    if kind == "block":
        ring(22 + 32 * progress)
        ring(15 + 20 * progress, bright)
        return

    if kind in ("fire", "water", "wind") and progress < 0.58:
        travel = progress / 0.58
        source_x, source_y = source
        x = round(source_x + (x - source_x) * travel)
        y = round(source_y + (y - source_y) * travel - 26 * scale * math.sin(math.pi * travel))
        for index in range(4, 0, -1):
            tail = (round(x - index * 10 * scale), round(y + index * 2 * scale))
            pygame.draw.circle(surface, color, tail, max(1, round((6 - index) * scale)))
        pygame.draw.circle(surface, color, (x, y), max(1, round(11 * scale)))
        pygame.draw.circle(surface, bright, (x, y), max(1, round(6 * scale)))
        return

    impact = (progress - 0.58) / 0.42 if kind in ("fire", "water", "wind") else progress
    if kind == "fire":
        ring(17 + 31 * impact)
        if impact < 0.65:
            flicker = math.sin(impact * math.pi) * 18
            for offset in (-19, 0, 19):
                height = (30 if offset == 0 else 21) + flicker
                base = x + offset * scale
                points = ((round(base - 10 * scale), round(y + 10 * scale)),
                          (round(base + 4 * scale), round(y - height * scale)),
                          (round(base + 10 * scale), round(y + 10 * scale)))
                pygame.draw.polygon(surface, bright if offset == 0 else color, points)
    elif kind == "water":
        ring(12 + 36 * impact)
        ring(6 + 23 * impact, bright)
    elif kind in ("staff", "wind"):
        for rise in (0, 14) if kind == "wind" else (0,):
            radius = (26 + 18 * impact) * scale
            box = pygame.Rect(0, 0, max(2, round(2 * radius)), max(2, round(2 * radius)))
            box.center = (round(x - 5 * scale), round(y - rise * scale))
            pygame.draw.arc(surface, bright, box, -0.6, 2.2, width)
    elif kind == "counter":
        ring(13 + 32 * impact)
    elif kind == "defeat" and impact < 0.65:
        ring(17 + 67 * impact, bright)

    distance = (12 + (75 if kind == "defeat" else 39) * impact) * scale
    for index in range(10 if kind == "defeat" else 6):
        angle = index * 2.39996
        dx, dy = math.cos(angle), math.sin(angle)
        dot = (round(x + dx * distance), round(y + dy * distance - impact * 12 * scale))
        length = (10 if kind == "defeat" else 6) * (1 - impact) * scale
        tail = (round(dot[0] - dx * length), round(dot[1] - dy * length))
        pygame.draw.line(surface, bright if index % 2 == 0 else color, tail, dot, width)
