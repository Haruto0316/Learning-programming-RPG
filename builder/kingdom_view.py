"""王国の復旧で書いた座標・画面の関数を使う Pygame の見本。"""

import sys

import pygame

from combat import damage
from kingdom_story import restoration_message
from npc import NPC
from outcome import battle_result
from presentation import title
from spell_damage import spell_damage
from world_motion import next_position
from world_scene import next_scene

TILE = 54
STEPS = {pygame.K_UP: (0, -1), pygame.K_DOWN: (0, 1), pygame.K_LEFT: (-1, 0), pygame.K_RIGHT: (1, 0)}
GUIDE_SPOT, GATE_SPOT = (2, 3), (8, 3)


def tile_at(x, y):
    """マスの座標を、描く場所のピクセル座標に変える。"""
    return pygame.Rect(70 + x * TILE, 110 + y * TILE, TILE, TILE)


def draw(screen, font, scene, position, guide, hero, enemy, restored):
    screen.fill("#172936")

    def label(text, x, y):
        screen.blit(font.render(text, True, "#f1e5ce"), (x, y))

    label(title(), 70, 41)
    if scene == "title":
        label("Enter  王都を歩く", 70, 121)
    elif scene == "talk":
        label(guide.name, 70, 125)
        label(guide.line, 70, 170)
        label("Enter  広場へ", 70, 237)
    elif scene == "battle":
        label(f"自分 HP {hero}     魔物 HP {enemy}", 70, 125)
        pygame.draw.rect(screen, "#435b70", (70, 185, hero * 10, 20))
        pygame.draw.rect(screen, "#9a4b4e", (70, 222, enemy * 10, 20))
        label("Enter  火花を使う     Esc  広場へ", 70, 285)
    else:
        for y in range(6):
            for x in range(10):
                color = "#476b54" if restored else "#374653"
                pygame.draw.rect(screen, color, tile_at(x, y).inflate(-2, -2))
        pygame.draw.rect(screen, "#6d5746", tile_at(4, 2).inflate(-5, -5))
        pygame.draw.circle(screen, "#b8d4a0", tile_at(*GUIDE_SPOT).center, 13)
        # 時間を元にして、目印の大きさを少しずつ変える。
        radius = 11 + pygame.time.get_ticks() // 180 % 3
        pygame.draw.circle(screen, "#e9c278" if restored else "#ba8188", tile_at(*GATE_SPOT).center, radius)
        pygame.draw.circle(screen, "#f4ebcf", tile_at(position["x"], position["y"]).center, 14)
        label("矢印で移動  ／  目印の上で Enter", 70, 469)
        if restored:
            label(restoration_message(), 70, 512)


def run(*, smoke=False):
    pygame.init()
    screen = pygame.display.set_mode((680, 568))
    pygame.display.set_caption("レイナ王国の復旧")
    font = pygame.font.SysFont(("Yu Gothic", "Meiryo", "Noto Sans CJK JP"), 23)
    clock = pygame.time.Clock()
    guide = NPC("記録係ミラ", "広場を通り、門の前の魔物を退けよう。")
    scene, position = "title", {"x": 1, "y": 3}
    hero, enemy = 20, 16
    restored = False
    if smoke:
        pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN))
    try:
        while True:
            # 入力を読み、値と画面を変えてから描く。
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    return
                if event.type != pygame.KEYDOWN:
                    continue
                key = event.key
                if key == pygame.K_ESCAPE:
                    if scene in ("talk", "battle"):
                        scene = next_scene(scene, "back")
                    else:
                        return
                elif scene == "field" and key in STEPS:
                    position = next_position(position["x"], position["y"], *STEPS[key])
                elif key == pygame.K_RETURN:
                    if scene == "title":
                        scene = next_scene(scene, "enter")
                    elif scene == "talk":
                        scene = next_scene(scene, "back")
                    elif scene == "field":
                        point = position["x"], position["y"]
                        if point == GUIDE_SPOT:
                            scene = next_scene(scene, "talk")
                        elif point == GATE_SPOT and not restored:
                            hero, enemy = 20, 16
                            scene = next_scene(scene, "battle")
                    elif scene == "battle":
                        enemy = spell_damage(enemy, 8)
                        if enemy:
                            hero = damage(hero, 3)
                        outcome = battle_result(hero, enemy)
                        if outcome != "ongoing":
                            restored = outcome == "victory"
                            scene = next_scene(scene, "back")
            draw(screen, font, scene, position, guide, hero, enemy, restored)
            pygame.display.flip()
            if smoke:
                assert scene == "field"
                return
            clock.tick(60)
    finally:
        pygame.quit()


if __name__ == "__main__":
    run(smoke="--smoke-test" in sys.argv)
