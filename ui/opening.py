"""ニューゲームの物語と、最初に試す短いPythonの見本。"""

from functools import lru_cache

import pygame

STORY = (
    ("魔法のある暮らし", ("レイナ王国では、魔法が暮らしを支えていました。",
                       "水をくみ、灯りをともし、畑を育て、人々は平和に暮らしていました。")),
    ("魔王軍の襲来", ("そんなある日、北の空が赤く染まり、魔王軍が王国に攻め込みました。",
                    "王国を守る魔法使いたちは、城門の前に集まりました。")),
    ("変えられた呪文", ("魔王が放った呪いで、今までの呪文は力を失いました。",
                    "魔法を使うには、プログラムで命令を書くしかなくなりました。")),
    ("止まった復興", ("魔法に頼っていた王国は戦うすべを失い、魔王軍を追い返せませんでした。",
                   "瓦礫をどかす魔法も使えず、壊れた町の復興は進みませんでした。")),
    ("勇者の決意", ("そんな中、ひとりの見習いが古い本を開き、独学でプログラミングを始めました。",
                  "魔法を取り戻し、魔王を倒す。そう決めて、夜が明ける前に旅支度を始めました。")),
    ("最初の一行", ("旅の第一歩は、画面にひとこと出す小さなプログラムです。",
                  "勇者と一緒に、初めての命令を動かしてみましょう。")),
)

EXAMPLE = 'print("おはよう")\nprint(2 + 3)\nprint("旅に出よう")'
TUTORIAL_STEP_MS = 470


def house(canvas: pygame.Surface, x: int, y: int, wall: str, roof: str, broken: bool) -> None:
    pygame.draw.rect(canvas, wall, (x, y, 32, 22))
    pygame.draw.polygon(canvas, roof, ((x - 5, y), (x + 16, y - 15), (x + 37, y)))
    if broken:
        pygame.draw.polygon(canvas, "#43323a", ((x + 10, y + 12), (x + 13, y - 4), (x + 25, y - 8), (x + 22, y + 8)))
    else:
        pygame.draw.rect(canvas, "#efc975", (x + 5, y + 5, 5, 6))
    pygame.draw.rect(canvas, "#263438", (x + 20, y + 9, 7, 13))


@lru_cache(maxsize=len(STORY))
def illustration(page: int) -> pygame.Surface:
    canvas = pygame.Surface((352, 114))
    palettes = (
        ("#224b5d", "#91c4a3", "#57896d"), ("#472c46", "#ba6c62", "#56425a"),
        ("#241c43", "#69558c", "#3c3157"), ("#4b3d50", "#9a7571", "#624f57"),
        ("#172a42", "#465776", "#30435b"), ("#2e5264", "#e5ae7a", "#698a76"),
    )
    top, horizon, land = palettes[page]
    high, low = pygame.Color(top), pygame.Color(horizon)
    for y in range(114):
        pygame.draw.line(canvas, high.lerp(low, min(1, y / 89)), (0, y), (351, y))
    sun = "#f2d394" if page in (0, 5) else "#de8e77" if page == 1 else "#c4b9df"
    pygame.draw.circle(canvas, sun, (252 if page < 4 else 288, 31), 13)
    pygame.draw.polygon(canvas, land, ((0, 75), (51, 41), (100, 69), (151, 47),
                                      (204, 71), (271, 48), (351, 78), (351, 114), (0, 114)))
    pygame.draw.rect(canvas, land, (0, 85, 352, 29))
    if page in (0, 1, 3):
        for x, y in ((24, 66), (62, 73), (222, 67), (292, 73)):
            house(canvas, x, y, "#af8269" if page != 3 else "#7c6161", "#594254", page == 3)
        for x, height in ((119, 38), (147, 52), (175, 38)):
            pygame.draw.rect(canvas, "#c0a58c" if page == 0 else "#796574", (x, 90 - height, 21, height))
            pygame.draw.polygon(canvas, "#384c62", ((x - 3, 92 - height), (x + 10, 77 - height), (x + 24, 92 - height)))
        if page == 0:
            pygame.draw.polygon(canvas, "#679f9e", ((95, 94), (121, 94), (92, 113), (18, 113)))
            for x, y in ((47, 59), (77, 60), (240, 54), (315, 64)):
                pygame.draw.circle(canvas, "#f9de92", (x, y), 2)
        elif page == 1:
            for x in (12, 43, 82, 207, 269, 325):
                pygame.draw.line(canvas, "#28243a", (x, 102), (x + 1, 61), 2)
                pygame.draw.polygon(canvas, "#df776e", ((x + 1, 61), (x + 18, 65), (x + 2, 72)))
        else:
            for x, y in ((25, 99), (97, 101), (192, 98), (284, 102)):
                pygame.draw.polygon(canvas, "#b18b77", ((x - 8, y + 5), (x, y - 3), (x + 13, y + 4)))
    elif page == 2:
        pygame.draw.circle(canvas, "#ac86db", (176, 50), 37, 1)
        pygame.draw.circle(canvas, "#d8a1dd", (176, 50), 27, 1)
        pygame.draw.polygon(canvas, "#272039", ((124, 98), (150, 49), (153, 17), (167, 31),
                                                (185, 31), (200, 17), (202, 48), (228, 98)))
        for x in (166, 183):
            pygame.draw.rect(canvas, "#f6a0a6", (x, 44, 4, 2))
        for x, y in ((79, 43), (112, 56), (239, 44), (273, 31)):
            pygame.draw.line(canvas, "#d8a1dd", (x - 5, y), (x + 5, y), 1)
            pygame.draw.line(canvas, "#d8a1dd", (x, y - 5), (x, y + 5), 1)
    else:
        pygame.draw.polygon(canvas, "#243345", ((44, 114), (68, 43), (108, 35), (114, 64), (134, 114)))
        pygame.draw.circle(canvas, "#b69483", (102, 51), 8)
        pygame.draw.polygon(canvas, "#3f7977", ((83, 49), (88, 37), (104, 35), (116, 50)))
        pygame.draw.rect(canvas, "#644d53", (109, 82, 147, 7))
        pygame.draw.polygon(canvas, "#ffe0a1", ((134, 73), (153, 71), (175, 76), (193, 70),
                                               (213, 72), (215, 82), (175, 85), (134, 81)))
        pygame.draw.line(canvas, "#b78c68", (175, 76), (175, 84), 1)
        for x, y in ((153, 61), (177, 52), (199, 61), (212, 43)):
            pygame.draw.circle(canvas, "#ffe0a1", (x, y), 2)
    return pygame.transform.scale(canvas, (1056, 342))
