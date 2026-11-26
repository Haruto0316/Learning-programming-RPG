"""1280×720 の論理面に、ゲーム画面とオリジナルのドット絵を描画する。"""

import os
import re
import textwrap
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import TYPE_CHECKING

import pygame

from core.game import ENEMY_MAX_HP, MAX_HP, MAX_MP, Scene
from editor.buffer import CodeBuffer
from learning.lessons import Lesson
from ui.journal import Page
from ui.spell_input import BUTTONS, OUTPUT_AREA, OUTPUT_LINES, PREVIEW_AREA, PREVIEW_LINES, result_rows
from world.map_data import World

if TYPE_CHECKING:
    from ui.app import App

LOGICAL_SIZE = (1280, 720)
INK = "#eaf1e1"
MUTED = "#a5bcb9"
GOLD = "#eed48d"
BG = "#122531"
PANEL = "#142e37"
LINE = "#335655"
TEAL = "#72ccaa"
TILE = 44
ORIGIN = (112, 90)
CODE_TOKEN = re.compile(r"""(#[^\n]*|"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'|\b(?:print|cast|int|float|str)\b|\b\d+(?:\.\d+)?\b)""")
CODE_RUN = re.compile(r"[ -~]+|[^ -~]+")
CODE_AREA = pygame.Rect(478, 173, 667, 233)
EXAM_CODE_AREA = pygame.Rect(478, 205, 667, 201)
CODE_X, CODE_TOP_INSET = 528, 9
CODE_Y = CODE_AREA.top + CODE_TOP_INSET
CODE_WIDTH = 608
CODE_ROW_HEIGHT = 24
CODE_COLUMNS = 62
BATTLE_MENU = (112, 450, 333)
LEARNING_BUTTONS = (
    (478, 625, 135, 44, pygame.K_F5, "F5 判定"),
    (622, 625, 135, 44, pygame.K_F1, "F1 ヒント"),
)


@dataclass(frozen=True)
class ClickTarget:
    rect: pygame.Rect
    key: int
    index: int | None = None


def click_context(app: "App") -> tuple:
    scene = app.game.scene
    if scene == Scene.LEARNING:
        journal = app.journal
        step = app.game.learning.topics[journal.lesson.id].step
        return scene, app.confirmation, journal.page, journal.index, step, journal.searching, journal.entries(app.game)
    return scene, app.confirmation, app.active_editor.active


def editor_bounds(scene: Scene) -> pygame.Rect:
    return EXAM_CODE_AREA if scene == Scene.LEARNING else CODE_AREA


def menu_row(x: int, y: int, width: int, index: int) -> pygame.Rect:
    return pygame.Rect(x, y + index * 55, width, 46)

MAGE = (
    "....oo......", "...oggo.....", "...oggggo...", "..oggggggo..",
    ".oooooooooo.", "...osssso...", "...ososo....", "....osso....",
    "...oggggo..t", "..ogwggoo..t", "..ogggggo..t", "..ogggggoggt",
    "...oooooo..t", "...oo..oo..t",
)
MAGE_BACK = (
    "....oo......", "...oggo.....", "...oggggo...", "..oggggggo..",
    ".oooooooooo.", "...oggggo...", "...oggggo...", "....oooo....",
    "t..oggggo...", "t.ogggggo...", "t.ogggggo...", "tgogggggo...",
    "t..oooooo...", "t..oo..oo...",
)
MAGE_RIGHT = (
    "...oo.......", "...ogoo.....", "..oggggo....", "..oggggggo..",
    "..ooooooooo.", "...ogssso...", "...ogosso...", "....ossso...",
    "....oggo..t.", "...ogwgoo.t.", "...oggggoog.", "...oggggo.t.",
    "....oooo..t.", "....oo.o..t.",
)
SLIME = (
    "............", "....oooo....", "...oggggo...", "..ogwggggo..",
    ".ogwggggggo.", ".ogogggoggo.", "oggggggggggo", "oggggggggggo",
    ".oooooooooo.",
)


def japanese_font() -> str | None:
    fonts = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
    for name in ("BIZ-UDGothicR.ttc", "msgothic.ttc", "YuGothM.ttc"):
        path = fonts / name
        if path.is_file():
            return str(path)
    return pygame.font.match_font("notosanscjkjp,meiryo,hiraginosans")


def sprite(pattern: tuple[str, ...], shade: str) -> pygame.Surface:
    surface = pygame.Surface((len(pattern[0]), len(pattern)), pygame.SRCALPHA)
    palette = {"o": "#142232", "g": shade, "w": "#e9f5dc", "s": "#f4be8c", "t": "#b68257"}
    for y, row in enumerate(pattern):
        for x, pixel in enumerate(row):
            if pixel in palette:
                surface.set_at((x, y), palette[pixel])
    return surface


class View:
    def __init__(self, world: World) -> None:
        self.surface = pygame.Surface(LOGICAL_SIZE)
        self.editor_caret = (528, 180)
        self.click_targets: list[ClickTarget] = []
        self.drawn_context: tuple = ()
        self.editor_buffer: CodeBuffer | None = None
        self.editor_row = 0
        self.editor_column = 0
        self.font_path = japanese_font()
        self.monospace_path = pygame.font.match_font("consolas,dejavusansmono,liberationmono")
        player, npc, slime = sprite(MAGE, "#69c3bb"), sprite(MAGE, "#e4a06f"), sprite(SLIME, "#a8bd5b")
        back = sprite(MAGE_BACK, "#69c3bb")
        right = sprite(MAGE_RIGHT, "#69c3bb")
        self.player_sprites = {
            (0, 1): pygame.transform.scale_by(player, 3),
            (0, -1): pygame.transform.scale_by(back, 3),
            (1, 0): pygame.transform.scale_by(right, 3),
            (-1, 0): pygame.transform.scale_by(pygame.transform.flip(right, True, False), 3),
        }
        self.npc = pygame.transform.scale_by(npc, 3)
        self.hero = pygame.transform.scale_by(player, 11)
        self.slime = pygame.transform.scale_by(slime, 13)
        self.map_surface = self.build_map(world)

    @lru_cache(maxsize=12)
    def font(self, size: int) -> pygame.font.Font:
        return pygame.font.Font(self.font_path, size)

    @lru_cache(maxsize=192)
    def label(self, value: str, size: int, color: str) -> pygame.Surface:
        return self.font(size).render(value, True, color)

    def text(self, value: str, x: int, y: int, size: int = 24, color: str = INK) -> None:
        self.surface.blit(self.label(value, size, color), (x, y))

    @lru_cache(maxsize=8)
    def monospace(self, size: int) -> pygame.font.Font:
        return pygame.font.Font(self.monospace_path, size)

    @lru_cache(maxsize=512)
    def code_width(self, value: str, size: int = 19) -> int:
        return sum((self.monospace(size) if part.isascii() else self.font(size)).size(part)[0]
                   for part in CODE_RUN.findall(value))

    @lru_cache(maxsize=192)
    def code_label(self, value: str, size: int, color: str) -> pygame.Surface:
        return self.monospace(size).render(value, True, color)

    def code_text(self, value: str, x: int, y: int, size: int = 19, color: str = INK) -> None:
        for part in CODE_RUN.findall(value):
            label = self.code_label(part, size, color) if part.isascii() else self.label(part, size, color)
            self.surface.blit(label, (x, y))
            x += label.get_width()

    def panel(self, box: pygame.Rect | tuple[int, int, int, int], color: str = PANEL) -> None:
        pygame.draw.rect(self.surface, color, box, border_radius=10)
        pygame.draw.rect(self.surface, LINE, box, 1, border_radius=10)

    def hit_target(self, app: "App", point: tuple[int, int]) -> ClickTarget | None:
        if self.drawn_context != click_context(app):
            return None
        return next((target for target in reversed(self.click_targets) if target.rect.collidepoint(point)), None)

    def button(self, box: tuple[int, int, int, int], label: str, key: int, *,
               index: int | None = None, primary: bool = False) -> None:
        rect = pygame.Rect(box)
        self.click_targets.append(ClickTarget(rect, key, index))
        self.panel(rect, "#254844" if primary else PANEL)
        caption = self.label(label, 17, GOLD if primary else INK)
        self.surface.blit(caption, caption.get_rect(center=rect.center))

    def menu(self, options: tuple[str, ...], selected: int, x: int, y: int, width: int, *, code: bool = False) -> None:
        draw = self.code_text if code else self.text
        for index, label in enumerate(options):
            row = menu_row(x, y, width, index)
            self.click_targets.append(ClickTarget(row, pygame.K_RETURN, index))
            row_y = row.y
            active = index == selected
            self.panel(row, "#254844" if active else PANEL)
            if active:
                pygame.draw.rect(self.surface, GOLD, (x + 1, row_y + 8, 4, 30), border_radius=2)
            draw(label, x + 20, row_y + 10, 23, GOLD if active else INK)

    def heading(self, title: str, subtitle: str) -> None:
        self.text(title, 112, 24, 30)
        self.text(subtitle, 895, 32, 20, MUTED)
        pygame.draw.line(self.surface, LINE, (112, 67), (1168, 67))

    def title(self, app: "App") -> None:
        self.text("CODE GRIMOIRE", 112, 137, 67, GOLD)
        self.text("コードの魔導書", 116, 216, 35)
        pygame.draw.line(self.surface, LINE, (116, 284), (540, 284))
        self.menu(app.options(Scene.TITLE), app.selection, 112, 318, 412)
        self.text("クリックで決定    ↑ ↓ / W S 選択    Enter 決定", 112, 589, 18, MUTED)

        art = (878, 340)
        for radius in (136, 187, 224):
            pygame.draw.circle(self.surface, LINE, art, radius, 1)
        for x, y in ((878, 116), (1102, 340), (878, 564), (654, 340), (991, 227), (765, 453)):
            pygame.draw.polygon(self.surface, GOLD, [(x, y - 6), (x + 4, y), (x, y + 6), (x - 4, y)])
        pygame.draw.polygon(self.surface, TEAL, [(878, 167), (1051, 340), (878, 513), (705, 340)], 2)
        self.surface.blit(self.hero, self.hero.get_rect(center=art))

    def build_map(self, world: World) -> pygame.Surface:
        board = pygame.Surface((len(world.tiles[0]) * TILE, len(world.tiles) * TILE))
        for y, row in enumerate(world.tiles):
            for x, char in enumerate(row):
                left, top = x * TILE, y * TILE
                color = "#355e50" if (x + y) % 2 else "#375f51"
                pygame.draw.rect(board, color, (left, top, TILE, TILE))
                if char == "T":
                    pygame.draw.rect(board, "#5a4a3a", (left + 18, top + 29, 9, 11))
                    pygame.draw.polygon(board, "#25463d", [(left + 22, top + 3), (left + 5, top + 34), (left + 39, top + 34)])
                    pygame.draw.polygon(board, "#65936a", [(left + 22, top + 5), (left + 9, top + 26), (left + 34, top + 26)])
                elif char == "#":
                    pygame.draw.rect(board, "#2a3e3c", (left, top, TILE, TILE))
                    pygame.draw.rect(board, "#4b6760", (left + 2, top + 4, 40, 31), border_radius=3)
                    pygame.draw.line(board, "#789184", (left + 4, top + 7), (left + 39, top + 7), 2)
                elif char == "~":
                    pygame.draw.rect(board, "#315f74", (left, top, TILE, TILE))
                    pygame.draw.line(board, "#6398a1", (left + 5, top + 14), (left + 27, top + 14), 2)
                    pygame.draw.line(board, "#6398a1", (left + 19, top + 30), (left + 39, top + 30), 2)
                elif (x * 3 + y * 7) % 5 == 0:
                    pygame.draw.rect(board, "#779668", (left + 7, top + 29, 4, 8))
                    pygame.draw.rect(board, "#779668", (left + 13, top + 33, 4, 4))
        return board

    def field(self, app: "App") -> None:
        game = app.game
        self.heading(game.world.name, f"HP {game.player.hp}/{MAX_HP}    MP {game.player.mp}/{MAX_MP}")
        self.surface.blit(self.map_surface, ORIGIN)

        tx, ty = game.world.encounter
        cx, cy = ORIGIN[0] + tx * TILE + TILE // 2, ORIGIN[1] + ty * TILE + TILE // 2
        pygame.draw.circle(self.surface, "#283e45", (cx, cy), 20)
        color = TEAL if game.won_battle else GOLD
        pygame.draw.circle(self.surface, color, (cx, cy), 17, 2)
        mark = "✓" if game.won_battle else "!"
        self.surface.blit(self.label(mark, 22, color), self.label(mark, 22, color).get_rect(center=(cx, cy)))

        player_sprite = self.player_sprites[game.player.facing]
        for position, art in ((game.world.npc.position, self.npc), (game.player.position, player_sprite)):
            x, y = position
            self.surface.blit(art, (ORIGIN[0] + x * TILE + 4, ORIGIN[1] + y * TILE))
        nx, ny = game.world.npc.position
        name = self.label(game.world.npc.name, 16, GOLD)
        tag = name.get_rect(midbottom=(ORIGIN[0] + nx * TILE + TILE // 2, ORIGIN[1] + ny * TILE))
        pygame.draw.rect(self.surface, "#283e45", tag.inflate(12, 4), border_radius=4)
        self.surface.blit(name, tag)
        if game.scene != Scene.FIELD:
            return
        if game.world.near_npc(game.player.position):
            self.button((112, 672, 195, 34), "E  ミラと話す", pygame.K_e, primary=True)
            npc_box = pygame.Rect(ORIGIN[0] + nx * TILE, ORIGIN[1] + ny * TILE, TILE, TILE)
            self.click_targets.append(ClickTarget(npc_box.union(tag), pygame.K_e))
        elif game.met_npc and game.learning.level == 0:
            self.text("魔導書を開いて「はじめての火花」に挑戦しよう。", 112, 678, 20, GOLD)
        elif game.won_battle:
            self.text("魔導書から復習や詠唱の練習ができます。", 112, 678, 20, TEAL)
        elif game.met_npc:
            self.text("東の結界（！）へ向かおう。", 112, 678, 20, MUTED)
        else:
            self.text("記録係のミラに話しかけよう。", 112, 678, 20, MUTED)
        self.text("矢印 / WASD 移動", 736, 678, 18, MUTED)
        self.button((905, 672, 117, 34), "G 魔導書", pygame.K_g)
        self.button((1030, 672, 138, 34), "Esc メニュー", pygame.K_ESCAPE)

    def dialogue(self, app: "App") -> None:
        game = app.game
        self.panel((112, 488, 1056, 164), "#162b36")
        self.text(game.world.npc.name, 139, 510, 23, GOLD)
        self.text(game.dialogue[game.dialogue_index], 139, 555, 25)
        self.button((971, 603, 168, 35), "Enter / E 次へ", pygame.K_RETURN, primary=True)

    def bar(self, label: str, value: int, limit: int, x: int, y: int, color: str) -> None:
        self.text(f"{label}  {value} / {limit}", x, y, 20)
        pygame.draw.rect(self.surface, "#293e42", (x, y + 30, 244, 11), border_radius=4)
        if value:
            pygame.draw.rect(self.surface, color, (x, y + 30, 244 * value // limit, 11), border_radius=4)

    def battle(self, app: "App") -> None:
        game = app.game
        battle = game.battle
        assert battle is not None
        self.heading("東の結界", f"ターン {battle.turn}")
        if app.editor.active and game.scene == Scene.BATTLE:
            self.spell_editor(app)
            return
        self.panel((112, 90, 1056, 344), "#19343c")
        self.text("見習い魔法使い", 156, 118, 25)
        self.text("結界スライム", 872, 118, 25)
        self.bar("HP", game.player.hp, MAX_HP, 156, 164, "#9dc581")
        self.bar("MP", game.player.mp, MAX_MP, 156, 222, "#83bbb6")
        self.bar("HP", battle.enemy_hp, ENEMY_MAX_HP, 872, 164, "#d5b477")
        pygame.draw.ellipse(self.surface, "#27494a", (286, 372, 233, 35))
        pygame.draw.ellipse(self.surface, "#27494a", (748, 372, 233, 35))
        self.surface.blit(self.hero, self.hero.get_rect(midbottom=(402, 387)))
        self.surface.blit(self.slime, self.slime.get_rect(midbottom=(864, 388)))

        self.menu(app.options(Scene.BATTLE), app.selection, *BATTLE_MENU)
        self.panel((469, 450, 699, 211))
        for index, message in enumerate(battle.messages):
            self.text(message, 495, 475 + index * 39, 22)
        self.text("杖は1戦3回。敵HPを半分まで削れます。残りは魔法で削りましょう。", 495, 618, 17, MUTED)
        self.text("クリックで決定    ↑ ↓ / W S 選択    Enter 決定", 112, 679, 18, MUTED)
        self.button((1030, 672, 138, 34), "G 魔導書", pygame.K_g)
        if game.scene == Scene.RESULT:
            self.modal(game.result, "フィールドへ")

    def spell_editor(self, app: "App") -> None:
        game = app.game
        battle = game.battle
        assert battle is not None
        editor = app.editor
        self.panel((112, 90, 326, 579))
        self.text("見習い魔法使い", 133, 111, 22, GOLD)
        self.bar("HP", game.player.hp, MAX_HP, 133, 147, "#9dc581")
        self.bar("MP", game.player.mp, MAX_MP, 133, 195, "#83bbb6")
        self.text("結界スライム", 133, 251, 22)
        self.bar("HP", battle.enemy_hp, ENEMY_MAX_HP, 133, 286, "#d5b477")
        pygame.draw.line(self.surface, LINE, (133, 346), (415, 346))
        self.code_text('print("fire")', 133, 370, 21, TEAL)
        self.text("fire と出力すると火花が発動。", 133, 407, 17, MUTED)
        self.text("Python の print() は値を表示します。", 133, 430, 16, MUTED)
        self.code_text("power = 10", 133, 470, 20, TEAL)
        self.code_text('cast("fire", power)', 133, 495, 20, TEAL)
        self.text("cast() はゲーム専用の関数です。", 133, 526, 17, MUTED)
        if game.learning.level < 2:
            self.text("F1  魔導書で解放条件を確認", 133, 551, 16, GOLD)
        for index, message in enumerate(battle.messages):
            self.text(message, 133, 574 + index * 31, 15)

        self.panel((455, 90, 713, 579))
        self.text("詠唱コード", 478, 110, 25, GOLD)
        saved = editor.saved.name if editor.saved is not None else "空き"
        self.text(f"保存枠 {editor.slot + 1} / 3  {saved}", 478, 146, 18, MUTED)
        self.button((908, 104, 112, 33), "F1 魔導書", pygame.K_F1)
        self.button((1032, 104, 113, 33), "Esc 戻る", pygame.K_ESCAPE)
        self.code_area(app)

        if editor.preview:
            self.saved_preview(app)
        else:
            self.spell_status(app)

        for x, y, width, height, key, text in BUTTONS:
            self.button((x, y, width, height), text, key, primary=key == pygame.K_F5)

    def saved_preview(self, app: "App") -> None:
        self.panel(PREVIEW_AREA, "#122531")
        editor = app.editor
        self.text(f"保存枠 {editor.slot + 1} のコード", 493, 429, 18, GOLD)
        rows = editor.preview_rows()
        if not rows:
            self.text("この枠には保存されたコードがありません。", 493, 466, 18, MUTED)
            return
        start = editor.preview_offset
        end = min(start + PREVIEW_LINES, len(rows))
        if len(rows) > PREVIEW_LINES:
            self.text(f"{start + 1}–{end} / {len(rows)}", 892, 432, 15, MUTED)
            self.button((1003, 425, 63, 29), "PgUp", pygame.K_PAGEUP)
            self.button((1071, 425, 63, 29), "PgDn", pygame.K_PAGEDOWN)
        for index, (number, line) in enumerate(rows[start:end]):
            y = 461 + index * 22
            self.text(number, 493, y, 16, MUTED)
            printable = "".join(char if char.isprintable() else " " for char in line)
            self.code_text(printable, 535, y, 17)

    def spell_status(self, app: "App") -> None:
        editor = app.active_editor
        self.panel(PREVIEW_AREA, "#122531")
        if editor.last_run_source is None:
            self.text(editor.message or "コードを入力して F5 を押します。", 493, 432, 18)
            if not editor.message:
                self.text("Ctrl+V 貼り付け    Ctrl+Z 元に戻す", 493, 458, 18, MUTED)
            return

        pygame.draw.line(self.surface, LINE, (OUTPUT_AREA.left, 430), (OUTPUT_AREA.left, 594))
        self.text("判定" if app.game.scene == Scene.LEARNING else "実行結果", 493, 431, 18, GOLD)
        if editor.error:
            diagnostic = editor.error
            location = f"{diagnostic.line}行目  " if diagnostic.line is not None else ""
            self.text(location + diagnostic.kind, 493, 458, 18, "#f0ad92")
            y = self.paragraph(diagnostic.message, 493, 482, 21, 16)
            self.paragraph(diagnostic.hint, 493, y + 3, 21, 16, MUTED)
        else:
            y = 458
            if app.game.scene == Scene.LEARNING:
                self.text("不正解", 493, y, 18, "#f0ad92")
                y += 26
            self.paragraph(editor.message, 493, y, 21, 16)

        self.text("出力結果" if editor.last_run_source == editor.code.text else "前回の出力結果", 858, 431, 18, GOLD)
        rows = result_rows(editor.output)
        if not rows:
            self.text("（出力なし）", 858, 460, 16, MUTED)
            return
        start = editor.output_offset
        end = min(start + OUTPUT_LINES, len(rows))
        for index, line in enumerate(rows[start:end]):
            y = 458 + index * 21
            if line:
                self.code_text(line, 858, y, 16)
            else:
                self.text("（空行）", 858, y, 15, MUTED)
        if len(rows) > OUTPUT_LINES:
            self.text(f"{start + 1}–{end} / {len(rows)}", 858, 584, 14, MUTED)
            self.button((1003, 576, 63, 27), "PgUp", pygame.K_PAGEUP)
            self.button((1071, 576, 63, 27), "PgDn", pygame.K_PAGEDOWN)

    def code_position(self, code: CodeBuffer, point: tuple[int, int], dragging: bool, bounds: pygame.Rect) -> int:
        """表示中の行と文字のピクセル幅から、最も近い挿入位置を探す。"""
        x, y = point
        rows = code.text.split("\n")
        first_row = self.editor_row if self.editor_buffer is code else 0
        first_column = self.editor_column if self.editor_buffer is code else 0
        visible_rows = (bounds.height - CODE_TOP_INSET) // CODE_ROW_HEIGHT
        relative_row = (y - bounds.top - CODE_TOP_INSET) // CODE_ROW_HEIGHT
        if dragging and y < bounds.top:
            relative_row = -1
        elif dragging and y >= bounds.bottom:
            relative_row = visible_rows
        else:
            relative_row = max(0, min(visible_rows - 1, relative_row))
        index = max(0, min(first_row + relative_row, len(rows) - 1))
        row = rows[index]
        start = sum(len(previous) + 1 for previous in rows[:index])
        column = min(first_column, len(row))
        visible = row[column:column + CODE_COLUMNS]
        previous_width = 0
        for end in range(1, len(visible) + 1):
            width = self.code_width(visible[:end])
            if (x - CODE_X) * 2 < previous_width + width:
                return start + column + end - 1
            previous_width = width
        return start + column + len(visible)

    def code_area(self, app: "App") -> None:
        editor = app.active_editor
        code = editor.code
        bounds = editor_bounds(app.game.scene)
        visible_rows = (bounds.height - CODE_TOP_INSET) // CODE_ROW_HEIGHT
        self.panel(bounds, "#101e2b")
        if self.editor_buffer is not code:
            self.editor_buffer = code
            self.editor_row = self.editor_column = 0
        caret_line = code.text.count("\n", 0, code.caret)
        line_start, _ = code.current_line()
        caret_column = code.caret - line_start
        self.editor_row = max(caret_line - visible_rows + 1, min(self.editor_row, caret_line))
        self.editor_column = min(self.editor_column, caret_column)
        prefix_start = max(self.editor_column, caret_column - CODE_COLUMNS)
        prefix = code.text[line_start + prefix_start:code.caret]
        if self.code_width(prefix) >= CODE_WIDTH - 4 or prefix_start > self.editor_column:
            self.editor_column = max(self.editor_column, caret_column - 30)
        first_row, first_column = self.editor_row, self.editor_column
        start, end = code.selection
        row_offset = 0
        for index, row in enumerate(code.text.split("\n")):
            if index >= first_row + visible_rows:
                break
            if index >= first_row:
                y = bounds.top + CODE_TOP_INSET + (index - first_row) * CODE_ROW_HEIGHT
                error_row = (editor.error is not None and editor.error.line == index + 1
                             and editor.last_run_source == code.text)
                if error_row or index == caret_line:
                    pygame.draw.rect(self.surface, "#533c3c" if error_row else "#1a333f", (485, y - 1, 652, 23))
                self.text(str(index + 1), 492, y, 16, "#f0ad92" if error_row else MUTED)
                old_clip = self.surface.get_clip()
                self.surface.set_clip((CODE_X, y - 1, CODE_WIDTH, CODE_ROW_HEIGHT))
                visible = row[first_column:first_column + CODE_COLUMNS]
                first_selected = max(start - row_offset - first_column, 0)
                last_selected = min(end - row_offset - first_column, len(visible))
                newline_selected = start <= row_offset + len(row) < end and first_column + len(visible) >= len(row)
                if last_selected > first_selected or newline_selected:
                    left = self.code_width(visible[:first_selected])
                    width = self.code_width(visible[first_selected:last_selected])
                    pygame.draw.rect(self.surface, "#365763", (CODE_X + left, y, width + (8 if newline_selected else 0), 20))
                token_start = 0
                for part_index, part in enumerate(CODE_TOKEN.split(visible)):
                    color = INK
                    if part_index % 2:
                        color = MUTED if part.startswith("#") else GOLD if part.startswith(('"', "'")) else TEAL
                    if part:
                        self.code_text(part, CODE_X + self.code_width(visible[:token_start]), y, 19, color)
                        token_start += len(part)
                if index == caret_line:
                    x = CODE_X + self.code_width(visible[:caret_column - first_column])
                    self.editor_caret = (min(x, CODE_X + CODE_WIDTH - 2), y)
                    if editor.composition:
                        self.code_text(editor.composition, x, y, 19, TEAL)
                    else:
                        pygame.draw.line(self.surface, GOLD, (x, y), (x, y + 20))
                self.surface.set_clip(old_clip)
            row_offset += len(row) + 1

    def paragraph(self, value: str, x: int, y: int, characters: int, size: int, color: str = INK) -> int:
        for line in textwrap.wrap(value, characters):
            self.text(line, x, y, size, color)
            y += size + 7
        return y

    def journal(self, app: "App") -> None:
        journal = app.journal
        game = app.game
        lesson = journal.lesson
        topic = game.learning.topics[lesson.id]
        self.heading("魔導書", "学習と復習")
        self.panel((112, 90, 326, 579))
        self.panel((455, 90, 713, 579))

        if journal.page == Page.INDEX:
            self.journal_index(app)
            return

        self.text(lesson.title, 132, 114, 24, GOLD)
        self.text(lesson.category, 132, 156, 17, MUTED)
        y = self.paragraph(f"目標  {lesson.goal}", 132, 205, 15, 18)
        self.paragraph(f"解放条件  {lesson.requirements}", 132, y + 16, 15, 18, MUTED)
        self.button((132, 618, 161, 35), "Esc 一覧に戻る", pygame.K_ESCAPE)

        if journal.page == Page.CODE:
            self.text("復習課題" if journal.review else "実践試験", 478, 112, 25, GOLD)
            self.text("問題", 478, 149, 17, GOLD)
            self.paragraph(journal.task.prompt, 535, 147, 32, 18)
            if journal.hint_level:
                self.text(f"ヒント {journal.hint_level} / 4", 132, 350, 18, GOLD)
                self.paragraph(journal.task.hints[journal.hint_level - 1], 132, 384, 16, 16)
            self.code_area(app)
            self.spell_status(app)
            for x, top, width, height, key, label in LEARNING_BUTTONS:
                self.button((x, top, width, height), label, key, primary=key == pygame.K_F5)
        elif journal.page == Page.SAMPLE:
            self.text("説明とサンプル", 478, 113, 25, GOLD)
            y = 163
            for note in lesson.notes:
                y = self.paragraph(note, 478, y, 38, 17) + 6
            self.lesson_example(lesson, max(385, y + 6))
            if journal.feedback:
                self.text(journal.feedback, 478, 548, 18, GOLD)
            self.button((478, 582, 310, 40), "F5 / Enter サンプルを実行", pygame.K_F5, primary=True)
        elif journal.page == Page.QUESTION:
            question = lesson.questions[topic.step - 1]
            self.text(f"練習問題  {topic.step} / {len(lesson.questions)}", 478, 112, 25, GOLD)
            self.paragraph(question.prompt, 478, 164, 35, 20)
            self.menu(tuple(question.options), journal.choice, 478, 254, 667, code=True)
            if journal.feedback:
                self.paragraph(journal.feedback, 478, 430, 36, 18, GOLD)
            if journal.hint_level:
                self.paragraph(f"ヒント  {question.hint}", 478, 484, 36, 18)
            if journal.sample_output:
                self.text(journal.sample_output, 478, 557, 18, TEAL)
            self.text("クリックで回答    ↑ ↓ / W S 選択    Enter 決定", 478, 622, 17, MUTED)
            self.button((1007, 609, 138, 39), "F1 ヒント", pygame.K_F1)
        elif journal.page == Page.SUCCESS:
            self.text("合格", 478, 114, 32, GOLD)
            self.paragraph(journal.feedback, 478, 184, 35, 21)
            self.text("出力結果", 478, 268, 19, MUTED)
            if journal.editor.output:
                self.code_examples(journal.editor.output.rstrip("\n"), 305)
            else:
                self.text("（出力なし）", 478, 305, 16, MUTED)
            self.paragraph(journal.recommended(game), 478, 468, 32, 21, TEAL)
            self.button((478, 609, 207, 41), "Enter 一覧に戻る", pygame.K_RETURN, primary=True)

    def code_examples(self, source: str, y: int) -> None:
        for index, line in enumerate(source.split("\n")[:4]):
            self.text(str(index + 1), 493, y + index * 27, 16, MUTED)
            printable = "".join(char if char.isprintable() else " " for char in line)
            self.code_text(printable[:29] + ("…" if len(printable) > 29 else ""), 532, y + index * 27, 20, TEAL)

    def lesson_example(self, lesson: Lesson, y: int) -> None:
        self.panel((478, y, 667, 108), "#101e2b")
        pygame.draw.line(self.surface, LINE, (867, y + 10), (867, y + 98))
        self.text("コード例", 492, y + 9, 16, MUTED)
        self.text("画面に出る内容", 884, y + 9, 16, MUTED)
        for index, line in enumerate(lesson.sample.splitlines()):
            top = y + 33 + index * 22
            self.text(str(index + 1), 493, top, 15, MUTED)
            self.code_text(line, 527, top, 17, TEAL)
        for index, line in enumerate(lesson.sample_output.splitlines()):
            self.code_text(line, 884, y + 33 + index * 22, 17)

    def journal_index(self, app: "App") -> None:
        journal = app.journal
        game = app.game
        entries = journal.entries(game)
        filter_name = "お気に入り" if journal.favorites_only else "すべて"
        self.text(f"レッスン  {filter_name}", 132, 113, 20, GOLD)
        for position, index in enumerate(entries):
            lesson = journal.lessons[index]
            topic = game.learning.topics[lesson.id]
            y = 151 + position * 80
            rect = pygame.Rect(131, y, 287, 70)
            self.click_targets.append(ClickTarget(rect, pygame.K_RETURN, index))
            self.panel(rect, "#254844" if index == journal.index else PANEL)
            self.text(("★ " if topic.favorite else "") + lesson.title, 145, y + 10, 20)
            self.text(f"{lesson.category}   {game.learning.state(lesson, game.met_npc)}", 145, y + 41, 16, MUTED)
        self.paragraph(journal.recommended(game), 131, 343, 15, 18, TEAL)
        if app.journal_parent == Scene.FIELD and game.won_battle and game.learning.level:
            self.button((132, 395, 170, 32), "T 詠唱の練習戦", pygame.K_t)
        self.text("クリックで開く    ↑ ↓ / W S 移動", 132, 542, 16, MUTED)
        if entries:
            self.button((131, 570, 136, 34), "F お気に入り", pygame.K_f)
        self.button((278, 570, 140, 34), "Tab 絞り込み", pygame.K_TAB)
        self.button((131, 611, 136, 34), "/ 検索", pygame.K_SLASH)
        self.button((278, 611, 140, 34), "Esc 戻る", pygame.K_ESCAPE)
        if journal.searching or journal.query:
            query = journal.query or "入力してください"
            self.panel((478, 101, 667, 42), "#101e2b")
            self.text(f"検索  {query}" + (" ▏" if journal.searching else ""), 490, 111, 16, TEAL)
            if journal.searching:
                self.button((1033, 105, 106, 33), "検索を確定", pygame.K_RETURN)
        if not entries:
            self.text("条件に合う項目がありません。", 478, 170, 22, MUTED)
            return

        lesson = journal.lesson
        topic = game.learning.topics[lesson.id]
        self.text(lesson.title, 478, 157, 26, GOLD)
        y = self.paragraph(lesson.goal, 478, 202, 33, 21)
        self.paragraph(f"解放条件  {lesson.requirements}", 478, y + 12, 35, 18, MUTED)
        if game.learning.available(lesson, game.met_npc):
            y = 277
            for note in lesson.notes:
                y = self.paragraph(note, 478, y, 38, 16) + 4
            self.lesson_example(lesson, max(456, y + 4))
        else:
            self.text("未習得  解放条件を満たすとレッスンを開けます。", 478, 309, 20, MUTED)
        if topic.attempts:
            accuracy = topic.correct * 100 // topic.attempts
            minutes = topic.elapsed_ms // 60000
            self.text(f"挑戦 {topic.attempts}回   正答率 {accuracy}%", 132, 435, 16, MUTED)
            self.text(f"ヒント {topic.hints}回   学習 {minutes}分", 132, 460, 16, MUTED)
        if topic.errors:
            common = max(topic.errors, key=topic.errors.get)
            self.text("よく出たエラー", 132, 489, 16, MUTED)
            self.text(common, 132, 512, 15, MUTED)
        if journal.feedback:
            self.text(journal.feedback, 478, 632, 18, GOLD)
        if topic.learned:
            self.button((1007, 619, 138, 35), "R 復習課題", pygame.K_r)

    def modal(self, title: str, confirm: str, *, cancel: bool = False) -> None:
        self.click_targets.clear()
        veil = pygame.Surface(LOGICAL_SIZE, pygame.SRCALPHA)
        veil.fill((7, 16, 24, 174))
        self.surface.blit(veil, (0, 0))
        self.panel((275, 255, 730, 201), "#162b36")
        self.text(title, 306, 297, 30, GOLD)
        self.button((306, 370, 215, 45), f"Enter {confirm}", pygame.K_RETURN, primary=True)
        if cancel:
            self.button((536, 370, 215, 45), "Esc キャンセル", pygame.K_ESCAPE)

    def draw(self, app: "App") -> pygame.Surface:
        self.surface.fill(BG)
        self.click_targets.clear()
        self.drawn_context = click_context(app)
        scene = app.game.scene
        if scene == Scene.TITLE:
            self.title(app)
        elif scene in (Scene.FIELD, Scene.DIALOGUE):
            self.field(app)
            if scene == Scene.DIALOGUE:
                self.dialogue(app)
        elif scene in (Scene.BATTLE, Scene.RESULT):
            self.battle(app)
        elif scene == Scene.LEARNING:
            self.journal(app)
        else:
            is_settings = scene == Scene.SETTINGS
            self.heading("設定" if is_settings else "旅のメニュー", "Code Grimoire")
            self.menu(app.options(scene), app.selection, 112, 134, 594)
            self.text("クリックで決定    ↑ ↓ / W S 選択    Enter 決定", 112, 427, 18, MUTED)
            if is_settings:
                for index in (1, 2):
                    y = menu_row(112, 134, 594, index).y + 6
                    self.button((603, y, 41, 34), "−", pygame.K_LEFT, index=index)
                    self.button((651, y, 41, 34), "＋", pygame.K_RIGHT, index=index)
                self.text("← → / A D で選択中の項目を変更", 112, 464, 20, MUTED)
            else:
                self.button((112, 469, 142, 34), "Esc 戻る", pygame.K_ESCAPE)
        if app.notice:
            self.panel((100, 604 if scene == Scene.FIELD else 634, 1080, 56), "#162b36")
            self.text(app.notice, 118, 616 if scene == Scene.FIELD else 646, 22, GOLD)
        if app.confirmation:
            title = "ゲームを終了しますか？" if app.confirmation == "quit" else "タイトルに戻りますか？"
            self.modal(title, "決定", cancel=True)
        return self.surface
