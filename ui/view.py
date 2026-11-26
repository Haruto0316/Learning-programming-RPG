"""1280×720 の論理面に、ゲーム画面とオリジナルのドット絵を描画する。"""

import os
import re
import textwrap
from functools import lru_cache
from pathlib import Path
from typing import TYPE_CHECKING

import pygame

from core.game import ENEMY_MAX_HP, MAX_HP, MAX_MP, Scene
from editor.buffer import CodeBuffer
from ui.journal import Page
from ui.spell_input import BUTTONS, PREVIEW_AREA, PREVIEW_LINES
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
CODE_X, CODE_Y = 528, 182
CODE_WIDTH = 608
CODE_ROW_HEIGHT = 24
CODE_ROWS = 9
CODE_COLUMNS = 62
LEARNING_BUTTONS = (
    (478, 625, 135, 44, pygame.K_F5, "F5 判定"),
    (622, 625, 135, 44, pygame.K_F1, "F1 ヒント"),
)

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

    def menu(self, options: tuple[str, ...], selected: int, x: int, y: int, width: int, *, code: bool = False) -> None:
        draw = self.code_text if code else self.text
        for index, label in enumerate(options):
            row_y = y + index * 55
            active = index == selected
            self.panel((x, row_y, width, 46), "#254844" if active else PANEL)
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
        self.text("↑ ↓ / W S 選択    Enter 決定", 112, 589, 20, MUTED)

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
        if game.world.near_npc(game.player.position):
            self.text("E / Enter  ミラと話す", 112, 678, 20, GOLD)
        elif game.met_npc and game.learning.level == 0:
            self.text("魔導書を開いて「はじめての火花」に挑戦しよう。", 112, 678, 20, GOLD)
        elif game.won_battle:
            self.text("魔導書から復習や詠唱の練習ができます。", 112, 678, 20, TEAL)
        elif game.met_npc:
            self.text("東の結界（！）へ向かおう。", 112, 678, 20, MUTED)
        else:
            self.text("記録係のミラに話しかけよう。", 112, 678, 20, MUTED)
        self.text("矢印 / WASD 移動    G 魔導書    Esc メニュー", 756, 678, 18, MUTED)

    def dialogue(self, app: "App") -> None:
        game = app.game
        self.panel((112, 488, 1056, 164), "#162b36")
        self.text(game.world.npc.name, 139, 510, 23, GOLD)
        self.text(game.dialogue[game.dialogue_index], 139, 555, 25)
        self.text("Enter / E 次へ", 979, 610, 18, MUTED)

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
        self.panel((112, 90, 1056, 365), "#19343c")
        self.text("見習い魔法使い", 156, 118, 25)
        self.text("結界スライム", 872, 118, 25)
        self.bar("HP", game.player.hp, MAX_HP, 156, 164, "#9dc581")
        self.bar("MP", game.player.mp, MAX_MP, 156, 222, "#83bbb6")
        self.bar("HP", battle.enemy_hp, ENEMY_MAX_HP, 872, 164, "#d5b477")
        pygame.draw.ellipse(self.surface, "#27494a", (286, 372, 233, 35))
        pygame.draw.ellipse(self.surface, "#27494a", (748, 372, 233, 35))
        self.surface.blit(self.hero, self.hero.get_rect(midbottom=(402, 387)))
        self.surface.blit(self.slime, self.slime.get_rect(midbottom=(864, 388)))

        self.menu(app.options(Scene.BATTLE), app.selection, 112, 477, 333)
        self.panel((469, 477, 699, 156))
        for index, message in enumerate(battle.messages):
            self.text(message, 495, 501 + index * 39, 22)
        self.text("↑ ↓ / W S 選択    Enter 決定    G 魔導書", 112, 665, 20, MUTED)
        if game.scene == Scene.RESULT:
            self.modal(game.result, "Enter  フィールドへ")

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
        self.code_text('print("Fire")', 133, 370, 21, TEAL)
        self.text("Fire と出力すると火花が発動。", 133, 407, 17, MUTED)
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
        self.text("F1 魔導書    Esc 戻る", 938, 114, 18, MUTED)
        self.code_area(app)

        if editor.preview:
            self.saved_preview(app)
        else:
            self.spell_status(app)

        for x, y, width, height, key, text in BUTTONS:
            self.panel((x, y, width, height), "#254844" if key == pygame.K_F5 else PANEL)
            self.text(text, x + 12, y + 11, 18, GOLD if key == pygame.K_F5 else INK)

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
            self.text(f"PgUp / PgDn  {start + 1}–{end} / {len(rows)}", 864, 432, 15, MUTED)
        for index, (number, line) in enumerate(rows[start:end]):
            y = 461 + index * 22
            self.text(number, 493, y, 16, MUTED)
            printable = "".join(char if char.isprintable() else " " for char in line)
            self.code_text(printable, 535, y, 17)

    def spell_status(self, app: "App") -> None:
        editor = app.active_editor
        self.panel(PREVIEW_AREA, "#122531")
        status = []
        if editor.error:
            diagnostic = editor.error
            prefix = f"{diagnostic.line}行目  " if diagnostic.line is not None else ""
            status.extend([prefix + diagnostic.kind, diagnostic.message, diagnostic.hint])
        elif editor.message:
            status.append(editor.message)
        if editor.output:
            printable = "".join(char if char.isprintable() or char == "\n" else " " for char in editor.output)
            status.append("出力")
            status.extend(printable.rstrip("\n").split("\n"))
        if not status:
            status = ["コードを入力して F5 で実行します。", "Ctrl+V 貼り付け    Ctrl+Z 元に戻す"]
        visible = [line for paragraph in status for line in (textwrap.wrap(paragraph, 34) or [""])]
        if len(visible) > 6:
            visible = visible[:5] + ["…"]
        for index, line in enumerate(visible):
            self.text(line, 493, 432 + index * 26, 18, "#f0ad92" if editor.error and index == 0 else INK)

    def code_position(self, code: CodeBuffer, point: tuple[int, int], dragging: bool) -> int:
        """表示中の行と文字のピクセル幅から、最も近い挿入位置を探す。"""
        x, y = point
        rows = code.text.split("\n")
        first_row = self.editor_row if self.editor_buffer is code else 0
        first_column = self.editor_column if self.editor_buffer is code else 0
        relative_row = (y - CODE_Y) // CODE_ROW_HEIGHT
        if dragging and y < CODE_AREA.top:
            relative_row = -1
        elif dragging and y >= CODE_AREA.bottom:
            relative_row = CODE_ROWS
        else:
            relative_row = max(0, min(CODE_ROWS - 1, relative_row))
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
        self.panel(CODE_AREA, "#101e2b")
        if self.editor_buffer is not code:
            self.editor_buffer = code
            self.editor_row = self.editor_column = 0
        caret_line = code.text.count("\n", 0, code.caret)
        line_start, _ = code.current_line()
        caret_column = code.caret - line_start
        self.editor_row = max(caret_line - CODE_ROWS + 1, min(self.editor_row, caret_line))
        self.editor_column = min(self.editor_column, caret_column)
        prefix_start = max(self.editor_column, caret_column - CODE_COLUMNS)
        prefix = code.text[line_start + prefix_start:code.caret]
        if self.code_width(prefix) >= CODE_WIDTH - 4 or prefix_start > self.editor_column:
            self.editor_column = max(self.editor_column, caret_column - 30)
        first_row, first_column = self.editor_row, self.editor_column
        start, end = code.selection
        row_offset = 0
        for index, row in enumerate(code.text.split("\n")):
            if index >= first_row + CODE_ROWS:
                break
            if index >= first_row:
                y = CODE_Y + (index - first_row) * CODE_ROW_HEIGHT
                error_row = editor.error is not None and editor.error.line == index + 1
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
        self.paragraph(f"前提  {lesson.requirements}", 132, y + 16, 15, 18, MUTED)
        self.text("Esc 一覧に戻る", 132, 626, 18, MUTED)

        if journal.page == Page.CODE:
            self.text("復習課題" if journal.review else "実践試験", 478, 112, 25, GOLD)
            self.text("自分でコードを書いて判定します。", 478, 145, 18, MUTED)
            y = self.paragraph(journal.task.prompt, 132, 350, 15, 18)
            if journal.hint_level:
                self.text(f"ヒント {journal.hint_level} / 4", 132, y + 20, 18, GOLD)
                self.paragraph(journal.task.hints[journal.hint_level - 1], 132, y + 52, 16, 16)
            self.code_area(app)
            self.spell_status(app)
            for x, top, width, height, key, label in LEARNING_BUTTONS:
                self.panel((x, top, width, height), "#254844" if key == pygame.K_F5 else PANEL)
                self.text(label, x + 12, top + 11, 18, GOLD if key == pygame.K_F5 else INK)
        elif journal.page == Page.SAMPLE:
            self.text("説明とサンプル", 478, 113, 25, GOLD)
            y = 163
            for note in lesson.notes:
                y = self.paragraph(note, 478, y, 35, 18) + 8
            self.panel((478, 393, 667, 153), "#101e2b")
            self.code_examples(lesson.sample, 410)
            self.text(journal.feedback or "F5 / Enter  サンプルを実行", 478, 594, 19, GOLD)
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
            self.text("↑ ↓ / W S 選択    Enter 決定    F1 ヒント", 478, 621, 18, MUTED)
        elif journal.page == Page.SUCCESS:
            self.text("合格", 478, 114, 32, GOLD)
            self.paragraph(journal.feedback, 478, 184, 35, 21)
            if journal.editor.output:
                self.text("出力", 478, 268, 19, MUTED)
                self.code_examples(journal.editor.output.rstrip("\n"), 305)
            self.paragraph(journal.recommended(game), 478, 468, 32, 21, TEAL)
            self.text("Enter  一覧に戻る", 478, 622, 20, MUTED)

    def code_examples(self, source: str, y: int) -> None:
        for index, line in enumerate(source.split("\n")[:4]):
            self.text(str(index + 1), 493, y + index * 27, 16, MUTED)
            printable = "".join(char if char.isprintable() else " " for char in line)
            self.code_text(printable[:29] + ("…" if len(printable) > 29 else ""), 532, y + index * 27, 20, TEAL)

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
            self.panel((131, y, 287, 70), "#254844" if index == journal.index else PANEL)
            self.text(("★ " if topic.favorite else "") + lesson.title, 145, y + 10, 20)
            self.text(f"{lesson.category}   {game.learning.state(lesson, game.met_npc)}", 145, y + 41, 16, MUTED)
        self.paragraph(journal.recommended(game), 131, 343, 15, 18, TEAL)
        if app.journal_parent == Scene.FIELD and game.won_battle and game.learning.level:
            self.text("T  詠唱の練習戦", 132, 404, 18, GOLD)
        self.text("↑ ↓ / W S 移動   Enter 開く", 132, 545, 17, MUTED)
        self.text("F お気に入り   Tab 絞り込み", 132, 578, 17, MUTED)
        self.text("/ 検索   Esc 戻る", 132, 611, 17, MUTED)
        if journal.searching or journal.query:
            query = journal.query or "入力してください"
            self.panel((478, 101, 667, 42), "#101e2b")
            self.text(f"検索  {query}" + (" ▏" if journal.searching else ""), 490, 111, 16, TEAL)
        if not entries:
            self.text("条件に合う項目がありません。", 478, 170, 22, MUTED)
            return

        lesson = journal.lesson
        topic = game.learning.topics[lesson.id]
        self.text(lesson.title, 478, 157, 26, GOLD)
        y = self.paragraph(lesson.goal, 478, 202, 33, 21)
        self.paragraph(f"前提  {lesson.requirements}", 478, y + 12, 35, 18, MUTED)
        if game.learning.available(lesson, game.met_npc):
            y = 289
            for note in lesson.notes:
                y = self.paragraph(note, 478, y, 35, 17) + 6
            self.code_examples(lesson.sample, 482)
        else:
            self.text("未習得  前提を満たすとレッスンを開けます。", 478, 309, 20, MUTED)
        if topic.attempts:
            accuracy = topic.correct * 100 // topic.attempts
            minutes = topic.elapsed_ms // 60000
            self.text(f"判定 {topic.attempts}回   正答率 {accuracy}%   ヒント {topic.hints}回   学習 {minutes}分", 478, 578, 16, MUTED)
        if topic.errors:
            common = max(topic.errors, key=topic.errors.get)
            self.text(f"よく出たエラー  {common}", 478, 603, 16, MUTED)
        if journal.feedback or topic.learned:
            self.text(journal.feedback or "R  復習課題", 478, 632, 18, GOLD)

    def modal(self, title: str, instructions: str) -> None:
        veil = pygame.Surface(LOGICAL_SIZE, pygame.SRCALPHA)
        veil.fill((7, 16, 24, 174))
        self.surface.blit(veil, (0, 0))
        self.panel((275, 255, 730, 201), "#162b36")
        self.text(title, 306, 297, 30, GOLD)
        self.text(instructions, 306, 374, 21, MUTED)

    def draw(self, app: "App") -> pygame.Surface:
        self.surface.fill(BG)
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
            self.text("↑ ↓ / W S 選択    Enter 決定    Esc 戻る", 112, 427, 20, MUTED)
            if is_settings:
                self.text("← → / A D で選択中の項目を変更", 112, 464, 20, MUTED)
        if app.notice:
            self.panel((100, 604 if scene == Scene.FIELD else 634, 1080, 56), "#162b36")
            self.text(app.notice, 118, 616 if scene == Scene.FIELD else 646, 22, GOLD)
        if app.confirmation:
            title = "ゲームを終了しますか？" if app.confirmation == "quit" else "タイトルに戻りますか？"
            self.modal(title, "Enter 決定    Esc キャンセル")
        return self.surface
