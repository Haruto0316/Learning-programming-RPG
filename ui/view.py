"""1280×720 の論理面に、ゲーム画面とオリジナルのドット絵を描画する。"""

import os
import re
import textwrap
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import TYPE_CHECKING

import pygame

from builder.missions import FALLBACKS, MISSIONS, SPELL_DAMAGE_INDEX
from core.adventure import BOSS_GEAR, EQUIPMENT_SLOTS, ITEMS, ITEM_EFFECTS
from core.game import Battle, Scene
from core.skills import SKILLS
from editor.buffer import CodeBuffer
from learning.api_source import API_SOURCES
from learning.code_index import ATTACK_EXAMPLES, ENTRIES, PAGE_SIZE, SECTIONS
from learning.lessons import Lesson
from learning.problem_references import problem_notes
from learning.side_quests import QUEST_STAGES, QUEST_TOWNS, QUESTS
from magic.spells import ADVANTAGE, CHAPTER_REWARDS, COUNTER, ELEMENT_NAMES
from ui.battle_effects import CAST_OUTPUT_MS, active_effect, active_phase, draw_effect
from ui.battle_lesson import Page
from ui.boss_art import CHAPTER_BOSSES
from ui.field_art import Landscape
from ui.lesson_preview import STEPS, preview_source
from ui.opening import EXAMPLE, STORY, TUTORIAL_STEP_MS, illustration
from ui.spell_input import BUTTONS, OUTPUT_AREA, OUTPUT_LINES, PREVIEW_AREA, PREVIEW_LINES, printable_output, result_rows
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
ELEMENT_COLORS = {"fire": "#ff8c82", "water": "#8ec9ff", "wind": "#83df9c"}
ELEMENT_TOKENS = {**{label: ELEMENT_COLORS[key] for key, label in ELEMENT_NAMES.items()}, **ELEMENT_COLORS}
ELEMENT_PATTERN = re.compile(r"(火|水|風|\bfire\b|\bwater\b|\bwind\b)")
TILE = 44
ORIGIN = (112, 90)
CODE_TOKEN = re.compile(r"""(#[^\n]*|"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'|\b(?:print|cast|int|float|str|range|for|in|while|break|continue|try|except|assert)\b|\b\d+(?:\.\d+)?\b)""")
CODE_RUN = re.compile(r"[ -~]+|[^ -~]+")
CODE_AREA = pygame.Rect(478, 173, 667, 233)
BATTLE_TRIAL_CODE_AREA = pygame.Rect(478, 221, 667, 185)
QUEST_CODE_AREA = pygame.Rect(478, 244, 667, 162)
EXAM_CODE_AREA = pygame.Rect(478, 277, 667, 129)
EXAM_HINT_TOP, EXAM_HINT_ROW_HEIGHT = 214, 16
API_SOURCE_ROWS, API_SOURCE_WIDTH = 14, 950
CODE_X, CODE_TOP_INSET = 528, 9
CODE_Y = CODE_AREA.top + CODE_TOP_INSET
CODE_WIDTH = 608
CODE_ROW_HEIGHT = 24
CODE_COLUMNS = 62
BATTLE_MENU = (112, 450, 333)
DIALOGUE_BOX = pygame.Rect(112, 464, 1056, 188)
DIALOGUE_FONT = 22
DIALOGUE_LINES = 3
LEARNING_BUTTONS = (
    (478, 625, 135, 44, pygame.K_F5, "F5 判定"),
    (622, 625, 148, 44, pygame.K_F1, "F1 次のヒント"),
    (779, 625, 148, 44, pygame.K_F2, "F2 前のヒント"),
    (936, 625, 145, 44, pygame.K_F9, "F9 リセット"),
)


@dataclass(frozen=True)
class ClickTarget:
    rect: pygame.Rect
    key: int
    index: int | None = None
    modifiers: int = 0


def click_context(app: "App") -> tuple:
    scene = app.game.scene
    if scene == Scene.BATTLE_LESSON:
        journal = app.battle_lesson
        step = app.game.learning.topics[journal.lesson.id].step
        return scene, app.confirmation, journal.page, journal.index, step, journal.hint_level
    if scene == Scene.BUILDER:
        return scene, app.confirmation, app.builder.index, app.builder.editor.active
    if scene == Scene.INVENTORY:
        return scene, app.confirmation, app.inventory_page
    return scene, app.confirmation, app.active_editor.active


def exam_hint_height(app: "App") -> int:
    journal = app.battle_lesson
    if journal.page != Page.CODE or not journal.hint_level or not journal.task.context:
        return 0
    return 16 + len(journal.task.context.splitlines()) * EXAM_HINT_ROW_HEIGHT


def editor_bounds(app: "App") -> pygame.Rect:
    if app.game.scene == Scene.BATTLE_LESSON:
        height = exam_hint_height(app)
        top = max(EXAM_CODE_AREA.top, EXAM_HINT_TOP + height + 6)
        return pygame.Rect(EXAM_CODE_AREA.left, top, EXAM_CODE_AREA.width, EXAM_CODE_AREA.bottom - top)
    if app.game.scene == Scene.BATTLE and app.game.battle and app.game.battle.trial:
        return BATTLE_TRIAL_CODE_AREA
    if app.game.scene == Scene.CODE_QUEST:
        return QUEST_CODE_AREA
    return CODE_AREA


def menu_row(x: int, y: int, width: int, index: int, *, step: int = 55) -> pygame.Rect:
    return pygame.Rect(x, y + index * step, width, step - 9)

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
DEMON_SCOUT = (
    "...o......o...", "..oho....oho..", "..ohho..ohho..", ".ooggooooggoo.",
    "oo.oggggggo.oo", "ogooegeegooogo", "odgogddggogddo", "oddoodddoodddo",
    "o.ooogwgooo..o", "....ogdgo.....", "...oddooodo...", "...oo....oo...",
)
DEMON_SENTINEL = (
    "..oo......oo..", ".oho......oho.", ".ohhoooooohho.", "..oggggggggo..",
    ".oodgegegdgoo.", "ogogdddggdoggo", "odooogwgoooodo", "odoodgwgdooddo",
    "oh.odddgdo.odo", "oh..odddo..oho", "oo..odo.d..oo.", "....ooo.ooo...",
)
DEMON_MAGE = (
    "...o.......o..", "...oho...oho..", "....ohhoohho..", "....oggwggo...",
    "...ooeeoeoo...", "...oddddddo...", "..ooodgdooo...", ".oogdgwdgdoo..",
    "oheodgggdddo..", ".hooogggdddo..", ".ho.ddgdddo...", ".hoooooooo....",
)
DEMON_KNIGHT = (
    "oo............oo", "oho..........oho", ".ohho..oo..ohho.", "..ohhoohhoohho..",
    "...ogggwwgggo...", ".oooddeeeeddooo.", "odggoddddddoggdo", "ogwgdodddodgwgdo",
    "oddoodgwwgdooodo", "odooddgwwgddoodo", "ohoooggddggoooho", "oho.ogddddgo.oho",
    "oo..oddooood..oo", "....odo..odo....", "...oooo..oooo...",
)
# 魔王の翼、角、鎧を中心の1列で左右対称にする。
DEMON_LORD = tuple(row + row[-2::-1] for row in (
    "..............o.........o",
    "...oo........owo...o...of",
    "..ofko.......oho..ofo..ow",
    ".ohorroo.....ofko.oko.ohf",
    ".oforoRroo...okhkoofkokwk",
    "okorrooRRroo.ookhhkkhkhhf",
    "oRokromorRRroofofkfofhfok",
    "oromrrrooorrorkoookhkkohR",
    "ooomorroooookkkhkokkbbbkf",
    ".oorrorromookhfkoobbbpppk",
    ".oromorromoobkkoobpfkkbbk",
    ".orommorrmoopobboorrwfroo",
    ".oommmoromobfoboobooorokb",
    "..omooomooowhkoookbobookp",
    "..ooomorokohkbfkkohkokokb",
    "..omomookfkkwbpbhfohkkohk",
    "..omoookwhhfkppbbkhokhhhR",
    "..oookkhkkkbbblpbokhkkorf",
    ".ooookkbpppppbbbhfokhorfw",
    ".oorobpbbbbbboohkppokborf",
    ".orobbboookhkoobblppokbok",
    ".orooomobpbboorobbpbbohkk",
    ".oo.omobhkkhooroobbbokffh",
    ".o.omrohkbbkoormokkkhobok",
    "...orrkpbppboormrofkkhkkR",
    "..ororkbblpboorrmoooforok",
    "..ooobokbbbooromrohkoorrk",
    "..o.ohkhkhkoormrokppbkorf",
    "....ofokokoromrohfblbkorh",
    "...oo.o.oorrmmrobhkkkbooR",
    "...o....orrmorokbppbbooro",
    ".......oromoookhkbbbkormo",
    "......ooomoo.ohkkhhkkoomo",
    ".....o..oo..okffkkbbbo.o.",
    "...........ooooooooooo...",
))
DEMON_PALETTE = {
    "o": "#100e20", "b": "#272039", "p": "#57426e", "l": "#ad8ec3",
    "m": "#521638", "r": "#a01d40", "R": "#fb3546", "f": "#ff8946",
    "k": "#995332", "h": "#ffcd68", "w": "#fff7cb",
}


GARDEN_SPIRIT = (
    "...oo..oo.....", "..oggo.ogo....", "..ogogoogo....", "...oggggo..oo.",
    "..ogwgwgogoogo", ".oggggggggggo.", "oggggogggggo..", ".oooggggggo...",
    "...oggooggo..", "...ooo..ooo...",
)


def japanese_font() -> str | None:
    fonts = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
    for name in ("BIZ-UDGothicR.ttc", "msgothic.ttc", "YuGothM.ttc"):
        path = fonts / name
        if path.is_file():
            return str(path)
    return pygame.font.match_font("notosanscjkjp,meiryo,hiraginosans")


def sprite(pattern: tuple[str, ...], shade: str | dict[str, str]) -> pygame.Surface:
    surface = pygame.Surface((len(pattern[0]), len(pattern)), pygame.SRCALPHA)
    palette = shade if isinstance(shade, dict) else {
        "o": "#142232", "g": shade, "w": "#e9f5dc", "s": "#f4be8c", "t": "#b68257",
        "d": pygame.Color(shade).lerp(pygame.Color("#1c162c"), 0.56), "h": "#eac38e", "e": "#ff9a56"}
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
        self.editor_location: tuple[str, int, int] | None = None
        self.editor_row = 0
        self.editor_column = 0
        self.font_path = japanese_font()
        self.monospace_path = pygame.font.match_font("consolas,dejavusansmono,liberationmono")
        player, npc = sprite(MAGE, "#69c3bb"), sprite(MAGE, "#e4a06f")
        back = sprite(MAGE_BACK, "#69c3bb")
        right = sprite(MAGE_RIGHT, "#69c3bb")
        self.player_sprites = {
            (0, 1): pygame.transform.scale_by(player, 3),
            (0, -1): pygame.transform.scale_by(back, 3),
            (1, 0): pygame.transform.scale_by(right, 3),
            (-1, 0): pygame.transform.scale_by(pygame.transform.flip(right, True, False), 3),
        }
        self.npc = pygame.transform.scale_by(npc, 3)
        self.merchant = pygame.transform.scale_by(sprite(MAGE, "#c7a85f"), 3)
        self.resident = pygame.transform.scale_by(sprite(MAGE, "#a995c9"), 3)
        self.hero = pygame.transform.scale_by(player, 11)
        forms = {
            "village": (DEMON_SCOUT, "#9e70ad"), "archive": (DEMON_SENTINEL, "#a796b3"),
            "grove": (DEMON_SCOUT, "#78a086"), "workshop": (DEMON_SENTINEL, "#cc8464"),
            "ice": (DEMON_MAGE, "#89a9e0"), "tower": (DEMON_SCOUT, "#b39fe3"),
            "garden": (DEMON_MAGE, "#c9977d"), "echo": (DEMON_MAGE, "#7badaa"),
            "records": (DEMON_MAGE, "#acbaff"), "citadel": (DEMON_SENTINEL, "#b8a67e"),
            "castle": (DEMON_SENTINEL, "#b66687"),
        }
        self.battle_sprites = {theme: pygame.transform.scale_by(sprite(form, shade), 11)
                               for theme, (form, shade) in forms.items()}
        self.boss_sprites = {theme: pygame.transform.scale_by(sprite(pattern, colors), 7)
                             for theme, (pattern, colors) in CHAPTER_BOSSES.items()}
        self.boss_sprites["village"] = pygame.transform.scale_by(sprite(DEMON_KNIGHT, forms["village"][1]), 13)
        self.boss_sprites["castle"] = pygame.transform.scale_by(sprite(DEMON_LORD, DEMON_PALETTE), 6)
        self.small_hero = pygame.transform.scale_by(self.hero, 0.36)
        self.small_battle_sprites = {theme: pygame.transform.scale_by(art, 0.36)
                                     for theme, art in self.battle_sprites.items()}
        self.small_boss_sprites = {theme: pygame.transform.scale_by(art, 0.36)
                                   for theme, art in self.boss_sprites.items()}
        self.summon_spirit = pygame.transform.scale_by(sprite(GARDEN_SPIRIT, "#e7a976"), 4)
        self.field_monsters = {theme: pygame.transform.scale(art, (28, 24))
                               for theme, art in self.battle_sprites.items()}
        self.field_bosses = {theme: pygame.transform.scale(art, (34, 27))
                             for theme, art in self.boss_sprites.items()}
        self.field_book = pygame.Surface((28, 20), pygame.SRCALPHA)
        pygame.draw.polygon(self.field_book, GOLD, [(0, 0), (13, 3), (27, 0), (27, 16), (13, 19), (0, 16)])
        pygame.draw.line(self.field_book, LINE, (13, 3), (13, 18), 2)
        self.map_surface = self.build_map(world)
        self.map_world_id = world.id

    @lru_cache(maxsize=12)
    def font(self, size: int) -> pygame.font.Font:
        return pygame.font.Font(self.font_path, size)

    @lru_cache(maxsize=192)
    def label(self, value: str, size: int, color: str) -> pygame.Surface:
        return self.font(size).render(value, True, color)

    def text(self, value: str, x: int, y: int, size: int = 24, color: str = INK) -> None:
        self.surface.blit(self.label(value, size, color), (x, y))

    @lru_cache(maxsize=64)
    def wrapped_lines(self, value: str, width: int, size: int) -> tuple[str, ...]:
        font = self.font(size)
        lines = []
        for paragraph in value.split("\n"):
            line = ""
            for part in re.findall(r"[!-~]+|.", paragraph):
                if line and font.size(line + part)[0] > width:
                    lines.append(line.rstrip())
                    line = ""
                if not line and part.isspace():
                    continue
                if font.size(part)[0] > width:
                    for char in part:
                        if font.size(line + char)[0] > width:
                            lines.append(line)
                            line = ""
                        line += char
                else:
                    line += part
            lines.append(line.rstrip())
        return tuple(lines)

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
               index: int | None = None, primary: bool = False, modifiers: int = 0) -> None:
        rect = pygame.Rect(box)
        self.click_targets.append(ClickTarget(rect, key, index, modifiers))
        self.panel(rect, "#254844" if primary else PANEL)
        caption = self.label(label, 17, GOLD if primary else INK)
        self.surface.blit(caption, caption.get_rect(center=rect.center))

    def menu(self, options: tuple[str, ...], selected: int, x: int, y: int, width: int, *,
             code: bool = False, step: int = 55) -> None:
        draw = self.code_text if code else self.text
        for index, label in enumerate(options):
            row = menu_row(x, y, width, index, step=step)
            self.click_targets.append(ClickTarget(row, pygame.K_RETURN, index))
            row_y = row.y
            active = index == selected
            self.panel(row, "#254844" if active else PANEL)
            if active:
                pygame.draw.rect(self.surface, GOLD, (x + 1, row_y + 8, 4, row.height - 16), border_radius=2)
            draw(label, x + 20, row_y + (7 if step < 55 else 10), 22 if step < 55 else 23, GOLD if active else INK)

    def heading(self, title: str, subtitle: str) -> None:
        self.text(title, 112, 24, 30)
        self.text(subtitle, 895, 32, 20, MUTED)
        pygame.draw.line(self.surface, LINE, (112, 67), (1168, 67))

    def objective(self, app: "App") -> None:
        self.panel((112, 55, 1056, 32), "#19343c")
        self.text("目的", 124, 59, 20, GOLD)
        self.text(app.game.objective(), 186, 59, 20, INK)

    def title(self, app: "App") -> None:
        self.text("CODE GRIMOIRE", 112, 137, 67, GOLD)
        self.text("コードの魔導書", 116, 216, 35)
        pygame.draw.line(self.surface, LINE, (116, 307), (540, 307))
        self.menu(app.options(Scene.TITLE), app.selection, 112, 318, 412)
        self.text("クリックで決定    ↑ ↓ / W S 選択    Enter 決定", 112, 610, 18, MUTED)
        detail = "くわしく" if app.settings.detailed_explanations else "やさしく"
        self.button((112, 262, 285, 36), f"F2 説明の詳しさ  {detail}", pygame.K_F2)
        if app.dev_mode:
            self.text("開発者モード", 112, 82, 24, GOLD)

        art = (878, 340)
        for radius in (136, 187, 224):
            pygame.draw.circle(self.surface, LINE, art, radius, 1)
        for x, y in ((878, 116), (1102, 340), (878, 564), (654, 340), (991, 227), (765, 453)):
            pygame.draw.polygon(self.surface, GOLD, [(x, y - 6), (x + 4, y), (x, y + 6), (x - 4, y)])
        pygame.draw.polygon(self.surface, TEAL, [(878, 167), (1051, 340), (878, 513), (705, 340)], 2)
        self.surface.blit(self.hero, self.hero.get_rect(center=art))

    def intro(self, app: "App") -> None:
        page = app.opening_page
        title, lines = STORY[page]
        self.heading("レイナ王国の物語", f"{page + 1} / {len(STORY)}")
        self.surface.blit(illustration(page), (112, 90))
        self.panel((112, 448, 1056, 166))
        self.text(title, 137, 465, 25, GOLD)
        y = 507
        for line in lines:
            y = self.paragraph(line, 137, y, 46, 20) + 3
        if page:
            self.button((112, 638, 136, 42), "← 前の場面", pygame.K_LEFT)
        self.button((264, 638, 210, 42), "Esc 物語をスキップ", pygame.K_ESCAPE)
        label = "Enter コードを試す" if page == len(STORY) - 1 else "Enter 次の場面"
        self.button((939, 638, 229, 42), label, pygame.K_RETURN, primary=True)

    def restoration_ending(self) -> None:
        self.veil()
        self.panel((100, 60, 1080, 621), "#162b36")
        self.text("レイナ王国の復旧", 127, 77, 28, GOLD)
        self.surface.blit(illustration(0), (112, 116))
        self.text("王国に灯りが戻った日", 134, 477, 25, GOLD)
        self.text("魔王軍の襲来で止まっていた井戸や街灯が、勇者の書いたコードでもう一度動き出しました。", 134, 521, 20)
        self.text("水が畑に届き、家々には灯りがともります。レイナ王国に、襲来前の暮らしが戻りました。", 134, 552, 20)
        self.button((933, 617, 211, 42), "Enter 復旧画面へ", pygame.K_RETURN, primary=True)

    def element_text(self, value: str, x: int, y: int, size: int, fallback: str = INK) -> None:
        for part in ELEMENT_PATTERN.split(value):
            if part:
                self.text(part, x, y, size, ELEMENT_TOKENS.get(part, fallback))
                x += self.label(part, size, INK).get_width()

    def tutorial(self, app: "App") -> None:
        editor = app.tutorial_editor
        self.heading("最初のプログラム", "コードを試す")
        self.panel((112, 90, 326, 579))
        self.panel((455, 90, 713, 579))
        self.text("プログラムでできること", 134, 115, 20, GOLD)
        y = 156
        for sentence in (
            "コンピューターに「何をするか」を伝えるのがプログラムです。",
            "たとえば、画面に文字を出したり、計算したりできます。",
            "右のコードを実行すると、上に書いた命令から順番に動きます。",
            "print() のかっこの中を変えて、もう一度実行してみましょう。",
        ):
            y = self.paragraph(sentence, 134, y, 16, 18) + 14
        self.paragraph("分からない言葉や記号があったら、右上の図鑑を開いて調べましょう。", 134, y + 8, 16, 18, GOLD)
        self.text("実行するコード", 478, 110, 25, GOLD)
        pygame.draw.rect(self.surface, GOLD, (920, 98, 231, 47), 2, border_radius=8)
        self.button((927, 104, 217, 35), "F11 コード図鑑", pygame.K_F11, primary=True)
        self.text("F5で実行すると、下に答えが出ます。", 478, 147, 17, MUTED)
        self.code_area(app)
        self.spell_status(app)
        self.button((478, 625, 122, 44), "F5 実行", pygame.K_F5, primary=True)
        self.button((609, 625, 147, 44), "F8 見本に戻す", pygame.K_F8)
        self.button((765, 625, 162, 44), "Esc メニューへ" if app.tutorial_parent == Scene.PAUSE else "Esc スキップ", pygame.K_ESCAPE)
        if editor.last_run_source is not None and editor.error is None:
            self.button((936, 625, 209, 44), "F10 見直しを終える" if app.tutorial_parent == Scene.PAUSE else "F10 旅を始める", pygame.K_F10)

    def build_map(self, world: World) -> pygame.Surface:
        return Landscape(world).render(TILE)

    def field_encounter(self, position: tuple[int, int], art: pygame.Surface, label: str,
                        color: str, *, boss: bool = False, sealed: bool = False) -> None:
        x, y = (ORIGIN[0] + position[0] * TILE + TILE // 2, ORIGIN[1] + position[1] * TILE + TILE // 2)
        if boss:
            shield = [(x - 20, y - 20), (x + 20, y - 20), (x + 20, y + 10), (x, y + 21), (x - 20, y + 10)]
            pygame.draw.polygon(self.surface, BG, shield)
            pygame.draw.polygon(self.surface, color, shield, 2)
        else:
            pygame.draw.circle(self.surface, BG, (x, y), 19)
            pygame.draw.circle(self.surface, color, (x, y), 18, 2)
        self.surface.blit(art, art.get_rect(midbottom=(x, y + 10)))
        if boss and sealed:
            pygame.draw.rect(self.surface, color, (x + 10, y - 18, 9, 10), 2, border_radius=3)
            pygame.draw.rect(self.surface, color, (x + 8, y - 13, 13, 9), border_radius=2)
        elif boss:
            pygame.draw.polygon(self.surface, color, [(x - 9, y - 18), (x - 4, y - 15), (x, y - 20),
                                                      (x + 4, y - 15), (x + 9, y - 18), (x + 7, y - 12), (x - 7, y - 12)])
        if label:
            tag = self.label(label, 16 if label == "BOSS" else 13, color)
            box = tag.get_rect(midbottom=(x, y + 20))
            pygame.draw.rect(self.surface, BG, box.inflate(6, 0), border_radius=3)
            self.surface.blit(tag, box)

    def field(self, app: "App") -> None:
        game = app.game
        if self.map_world_id != game.world.id:
            self.map_surface = self.build_map(game.world)
            self.map_world_id = game.world.id
        mp = "∞" if game.debug_infinite_mp else f"{game.player.mp}/{game.adventure.max_mp}"
        self.heading(game.world.name, f"HP {game.player.hp}/{game.adventure.max_hp}    MP {mp}")
        self.objective(app)
        self.surface.blit(self.map_surface, ORIGIN)

        guardians = game.remaining_guardians
        training = game.training_guardian
        monster = self.field_monsters.get(game.world.theme, self.field_monsters["village"])
        for guardian in guardians:
            practice = guardian == training
            self.field_encounter(guardian.position, monster, "練習" if practice else "", TEAL if practice else GOLD)
        study = game.study_position
        if study is not None:
            self.field_encounter(study, self.field_book, "練習", TEAL)

        if game.world.encounter is not None:
            sealed = bool(guardians) and not game.area_cleared
            color = MUTED if sealed else ELEMENT_COLORS["fire"]
            if game.area_cleared:
                color = GOLD if game.can_rematch else TEAL
            boss = self.field_bosses.get(game.world.theme, self.field_bosses["village"])
            label = "BOSS" if not game.area_cleared or game.can_rematch else "撃破"
            self.field_encounter(game.world.encounter, boss, label, color, boss=True, sealed=sealed)
            if game.can_rematch:
                bx, by = game.world.encounter
                tag = self.label("再挑戦", 15, GOLD)
                box = tag.get_rect(midbottom=(ORIGIN[0] + bx * TILE + TILE // 2, ORIGIN[1] + by * TILE))
                pygame.draw.rect(self.surface, BG, box.inflate(8, 2), border_radius=4)
                self.surface.blit(tag, box)
        for link in game.world.exits:
            if link.destination not in game.worlds:
                continue
            x = ORIGIN[0] + link.position[0] * TILE
            y = ORIGIN[1] + link.position[1] * TILE
            pygame.draw.rect(self.surface, "#25455d", (x + 2, y + 2, TILE - 4, TILE - 4), border_radius=6)
            self.text("↔", x + 10, y + 9, 21, GOLD)
            destination = self.label(game.worlds[link.destination].name, 15, GOLD)
            left = min(x, ORIGIN[0] + self.map_surface.get_width() - destination.get_width() - 5)
            box = destination.get_rect(bottomleft=(left, y))
            pygame.draw.rect(self.surface, BG, box.inflate(10, 3), border_radius=4)
            self.surface.blit(destination, box)

        for fx, fy in game.world.campfires:
            tile = pygame.Rect(ORIGIN[0] + fx * TILE, ORIGIN[1] + fy * TILE, TILE, TILE)
            x, y = tile.center
            pygame.draw.circle(self.surface, "#513d35", (x, y + 2), 18)
            pygame.draw.line(self.surface, "#a77a55", (x - 11, y + 9), (x + 11, y + 15), 5)
            pygame.draw.line(self.surface, "#b77b58", (x - 11, y + 15), (x + 11, y + 9), 5)
            pygame.draw.polygon(self.surface, "#ef9257", [(x - 10, y + 9), (x - 8, y - 5),
                                (x - 3, y - 1), (x + 1, y - 14), (x + 10, y + 1), (x + 8, y + 9)])
            pygame.draw.polygon(self.surface, GOLD, [(x - 5, y + 8), (x + 1, y - 5), (x + 5, y + 8)])
            tag = self.label("焚火", 15, GOLD)
            tag_box = tag.get_rect(midbottom=(x, tile.top + 1))
            pygame.draw.rect(self.surface, BG, tag_box.inflate(10, 3), border_radius=4)
            self.surface.blit(tag, tag_box)
            px, py = game.player.position
            if game.scene == Scene.FIELD and abs(px - fx) + abs(py - fy) <= 1:
                self.click_targets.append(ClickTarget(tile.union(tag_box), pygame.K_c))

        px, py = game.player.position
        self.surface.blit(self.player_sprites[game.player.facing], (ORIGIN[0] + px * TILE + 4, ORIGIN[1] + py * TILE))
        nearby = game.world.nearby_people(game.player.position)
        nameplates = []
        for index, person in enumerate(game.world.people):
            nx, ny = person.position
            x, y = ORIGIN[0] + nx * TILE, ORIGIN[1] + ny * TILE
            art = self.merchant if person.merchant else self.npc if index == 0 else self.resident
            self.surface.blit(art, (x + 4, y))
            prefix = "店  " if person.merchant else "依頼  " if person.quest_board else ""
            name = self.label(prefix + person.name, 16, GOLD)
            tag = name.get_rect(midbottom=(x + TILE // 2, y))
            for other, _ in nameplates:
                if tag.inflate(36, 0).colliderect(other):
                    gap = (other.width + tag.width) // 2 + 20 - abs(other.centerx - tag.centerx)
                    shift = (gap + 1) // 2 * (1 if tag.centerx > other.centerx else -1)
                    tag.x += shift
                    other.x -= shift
            nameplates.append((tag, name))
        for index, (tag, name) in enumerate(nameplates):
            person = game.world.people[index]
            nx, ny = person.position
            x, y = ORIGIN[0] + nx * TILE, ORIGIN[1] + ny * TILE
            pygame.draw.rect(self.surface, "#283e45", tag.inflate(12, 4), border_radius=4)
            self.surface.blit(name, tag)
            if game.scene == Scene.FIELD and person in nearby:
                self.click_targets.append(ClickTarget(pygame.Rect(x, y, TILE, TILE).union(tag), pygame.K_e, index))
        if game.scene != Scene.FIELD:
            return
        if nearby:
            self.button((112, 672, 195, 34), "E  店を利用" if all(person.merchant for person in nearby) else "E  話す",
                        pygame.K_e, primary=True)
        elif game.world.near_campfire(game.player.position):
            self.button((112, 672, 195, 34), "C 焚火で休む", pygame.K_c, primary=True)
        self.text("矢印 / WASD 移動", 544 if app.dev_mode else 736, 678, 18, MUTED)
        if app.dev_mode:
            self.button((715, 672, 182, 34), "F12 開発者モード", pygame.K_F12)
        self.button((1030, 672, 138, 34), "Esc メニュー", pygame.K_ESCAPE)

    def dialogue_pages(self, message: str) -> tuple[tuple[str, ...], ...]:
        lines = self.wrapped_lines(message, DIALOGUE_BOX.width - 54, DIALOGUE_FONT)
        return tuple(lines[start:start + DIALOGUE_LINES] for start in range(0, len(lines), DIALOGUE_LINES))

    def dialogue(self, app: "App") -> None:
        game = app.game
        pages = self.dialogue_pages(game.dialogue[game.dialogue_index])
        self.panel(DIALOGUE_BOX, "#162b36")
        self.click_targets.append(ClickTarget(DIALOGUE_BOX, pygame.K_RETURN))
        self.text((game.speaker or game.world.npc).name, 139, 481, 23, GOLD)
        for index, line in enumerate(pages[app.dialogue_page]):
            self.text(line, 139, 518 + index * 28, DIALOGUE_FONT)
        if len(pages) > 1:
            self.text(f"{app.dialogue_page + 1} / {len(pages)}", 139, 620, 17, MUTED)
        accepting = (game.speaker and game.speaker.quest_board and game.dialogue_index + 1 == len(game.dialogue)
                     and app.dialogue_page + 1 == len(pages))
        label = "クリック / Enter 依頼へ" if accepting else "クリック / Enter 次へ"
        self.button((913, 608, 226, 35), label, pygame.K_RETURN, primary=True)

    def bar(self, label: str, value: int, limit: int, x: int, y: int, color: str, *, unlimited: bool = False) -> None:
        count = "∞" if unlimited else f"{value} / {limit}"
        self.text(f"{label}  {count}", x, y, 20)
        if unlimited:
            value = limit
        pygame.draw.rect(self.surface, "#293e42", (x, y + 30, 244, 11), border_radius=4)
        if value:
            pygame.draw.rect(self.surface, color, (x, y + 30, 244 * value // limit, 11), border_radius=4)

    def analysis_prompt(self, x: int, y: int) -> None:
        self.text("未分析の敵", x, y, 22, MUTED)
        self.code_text("print(enemy)", x, y + 36, 20, TEAL)
        self.text("コードを書いて F5 で調べる", x, y + 65, 16, MUTED)

    def combat_art(self, app: "App", hero_x: int, enemy_x: int, floor: int, *, small: bool = False) -> None:
        battle = app.game.battle
        assert battle is not None
        phase = active_phase(battle.effects, battle.effect_ms)
        index, kind, progress = phase if phase else (-1, "", 0.0)
        theme = app.game.world.theme
        scale = 0.36 if small else 1.0
        hero = self.small_hero if small else self.hero
        monsters = self.small_battle_sprites if small else self.battle_sprites
        bosses = self.small_boss_sprites if small else self.boss_sprites
        primary_art = bosses if battle.is_boss else monsters
        enemy = primary_art.get(theme, primary_art["village"])
        enemy_positions = {1: enemy_x, 2: enemy_x + (70 if small else 254)}
        effect_target = battle.effect_targets[index] if phase and index < len(battle.effect_targets) else battle.active_target
        if kind == "staff":
            hero_x += round(67 * scale * min(progress, 1 - progress) * 2)
        if kind == "counter":
            hero_x -= round(11 * scale * (1 - progress))
        self.surface.blit(hero, hero.get_rect(midbottom=(hero_x, floor)))
        opponents = [(1, enemy)]
        if battle.companion is not None:
            opponents.append((2, monsters["village"]))
        pending_defeats = set()
        if phase:
            pending_defeats = {target for effect, target in zip(battle.effects[index:], battle.effect_targets[index:])
                               if effect == "defeat"}
        for target, art in opponents:
            if battle.target_hp(target) <= 0 and target not in pending_defeats and not (phase and target == effect_target):
                continue
            if kind == "defeat" and target == effect_target:
                art = art.copy()
                art.set_alpha(round(255 * (1 - progress)))
            self.surface.blit(art, art.get_rect(midbottom=(enemy_positions[target], floor)))
        if phase:
            source = hero_x + round(35 * scale), floor - hero.get_height() // 2
            target = enemy_positions[effect_target], floor - enemy.get_height() // 2
            if kind in ("counter", "block"):
                target = hero_x, source[1]
            elif kind == "summon":
                spirit = self.summon_spirit
                rise = round(12 * scale * (1 - progress))
                target = (source[0] + round(25 * scale), floor - spirit.get_height() // 2 + rise)
                self.surface.blit(spirit, spirit.get_rect(center=target))
            draw_effect(self.surface, kind, progress, source, target, scale)

    def group_enemy_status(self, battle: Battle, positions: tuple[tuple[int, int], ...]) -> None:
        for target, (opponent, (x, y)) in enumerate(zip((battle.enemy, battle.companion), positions), 1):
            assert opponent is not None
            hp = battle.target_hp(target)
            name = f"敵{target}  {opponent.name}" if battle.analyzed else f"敵{target}  未分析"
            self.text(name, x, y, 16, GOLD)
            if not hp:
                self.text("撃破済み", x, y + 20, 15, MUTED)
            elif battle.analyzed:
                element = ELEMENT_NAMES[battle.target_element(target)]
                self.element_text(f"HP {hp}/{opponent.hp}   属性 {element}", x, y + 20, 15)

    def attack_output_rows(self, output: str, width: int, size: int, limit: int) -> tuple[str, ...]:
        rows = self.wrapped_lines(printable_output(output).removesuffix("\n"), width, size)
        if len(rows) > limit:
            rows = (*rows[:limit - 1], "…")
        return tuple(row or "（空行）" for row in rows)

    def attack_output(self, output: str, x: int, y: int, width: int) -> None:
        rows = self.attack_output_rows(output, width - 26, 17, 3)
        self.panel((x, y, width, 34 + 21 * len(rows)), "#102b37")
        self.text("print() の出力", x + 13, y + 4, 16, GOLD)
        for index, row in enumerate(rows):
            self.text(row, x + 13, y + 27 + index * 21, 17)

    def boss_offer(self, app: "App") -> None:
        game = app.game
        enemy = game.battle.enemy
        rematch = game.can_rematch
        self.heading(game.world.name, "BOSS  再挑戦" if rematch else "BOSS  戦闘の前に")
        self.panel((112, 96, 1056, 192), "#19343c")
        art = self.boss_sprites.get(game.world.theme, self.boss_sprites["village"])
        art = pygame.transform.scale_by(art, 0.8)
        self.surface.blit(art, art.get_rect(center=(246, 190)))
        self.text(enemy.name, 395, 127, 26, GOLD)
        for i, line in enumerate(self.wrapped_lines(enemy.greeting, 630, 23)):
            self.text(line, 395, 177 + 33 * i, 23)
        self.text("3回制で再挑戦して、装備を手に入れよう" if rematch else "試練の解答回数を選ぼう", 114, 313, 26, GOLD)
        self.text("BOSSの残りHPが 75%・50%・25% になると、攻撃が止まって問題が1問ずつ出ます。", 114, 361, 21)
        self.text("試練中はMPを使いません。2回間違えるとヒントを見るか選べます。", 114, 396, 20, TEAL)
        self.menu(app.options(Scene.BOSS_OFFER), app.selection, 112, 460, 412, step=64)
        self.panel((548, 450, 620, 151))
        if not rematch and app.selection == 0:
            self.text("自分のペースで考えたい人へ", 571, 468, 21, GOLD)
            self.text("何度間違えても、正解するまで攻撃されません。", 571, 505, 18)
            self.text("勝利すると、いつものクリア報酬をもらえます。", 571, 548, 19, TEAL)
        else:
            reward = BOSS_GEAR[game.world.id]
            slot = "胴体" if reward.slot == "armor" else "武器"
            self.text(f"特別報酬　{reward.name}（{slot}）", 571, 468, 23, GOLD)
            self.text(reward.effect, 571, 510, 20, TEAL)
            note = ("再挑戦の報酬はこの装備だけです。負けてもまた挑めます。" if rematch else
                    "同じ部位を装備中なら、勝利後に上位品へ切り替わります。")
            self.text(note, 571, 553, 17, MUTED)
        self.text("3回制では、1問につき3回間違えると通常の2倍の攻撃を受けます。", 112, 609, 19, MUTED)
        self.text("↑ ↓ / W S 選択　 Enter / クリックで決定", 112, 668, 18, MUTED)
        self.button((994, 656, 174, 39), "Esc 引き返す", pygame.K_ESCAPE)

    def battle(self, app: "App") -> None:
        game = app.game
        battle = game.battle
        assert battle is not None
        self.heading("東の結界" if game.world == game.home else game.world.name, f"ターン {battle.turn}")
        offset = BATTLE_TRIAL_CODE_AREA.top - CODE_AREA.top if battle.trial else 0
        if battle.trial:
            self.panel((112, 55, 1056, 77), "#254844")
            title = battle.gate_status if battle.at_gate else f"盾を外すコード問題  {battle.trial_index + 1}/{len(battle.trials)}"
            self.text(title, 130, 61, 20, GOLD)
            expected = battle.trial.expected_result(battle.element if battle.analyzed else None)
            self.expected_result(expected, 1144, 62)
            for index, line in enumerate(self.wrapped_lines(battle.trial.prompt, 1020, 20)):
                self.element_text(line, 130, 88 + index * 21, 20)
        else:
            self.objective(app)
        if app.editor.active and game.scene == Scene.BATTLE:
            self.spell_editor(app, offset)
            return
        self.panel((112, 90 + offset, 1056, 344 - offset), "#19343c")
        self.text("見習い魔法使い", 156, 118 + offset, 25)
        enemy_x = 910 if battle.is_boss else 890 if battle.trial else 872
        self.bar("HP", game.player.hp, game.adventure.max_hp, 156, 164 + offset, "#9dc581")
        self.bar("MP", game.player.mp, game.adventure.max_mp, 156, 222 + offset, "#83bbb6", unlimited=game.debug_infinite_mp)
        if battle.companion is not None:
            status_y = 148 if battle.trial else 120
            self.group_enemy_status(battle, ((674, status_y), (928, status_y)))
            if not battle.analyzed:
                self.code_text("print(enemy) で2体を調べる", 674, status_y + 22, 17, TEAL)
        elif battle.analyzed:
            self.text(battle.enemy.name, enemy_x, 118 + offset, 25)
            self.bar("HP", battle.enemy_hp, battle.enemy.hp, enemy_x, 164 + offset, "#d5b477")
            self.element_text(f"属性  {ELEMENT_NAMES[battle.element]}", enemy_x, 224 + offset, 18, MUTED)
        else:
            self.analysis_prompt(enemy_x, 118 + offset)
        if battle.ward:
            self.text("反撃を1回防げます", enemy_x, 250 + offset, 18, TEAL)
        hero_center, enemy_center = ((465, 737) if battle.companion is not None else
                                     (482, 748) if battle.is_boss else
                                     (478, 792) if battle.trial else (402, 864))
        pygame.draw.ellipse(self.surface, "#27494a", (hero_center - 116, 372, 233, 35))
        pygame.draw.ellipse(self.surface, "#27494a", (enemy_center - 116, 372, 233, 35))
        if battle.companion is not None:
            pygame.draw.ellipse(self.surface, "#27494a", (enemy_center + 254 - 96, 372, 193, 35))
        self.combat_art(app, hero_center, enemy_center, 388)
        effect = active_effect(battle.effects, battle.effect_ms)
        if battle.spell_output and (effect or game.scene == Scene.BATTLE and battle.effect_ms < CAST_OUTPUT_MS):
            if battle.is_boss:
                self.attack_output(battle.spell_output, 139, 271 + offset, 259)
            else:
                self.attack_output(battle.spell_output, 450, 145 + offset, 376)

        self.menu(app.options(Scene.BATTLE), app.selection, *BATTLE_MENU)
        self.panel((469, 450, 699, 211))
        for index, message in enumerate(battle.messages):
            self.element_text(message, 495, 475 + index * 39, 22)
        hint = ("「コード問題を解く」で答えを書き、F5で実行します。" if battle.trial else
                "BOSS戦では杖で攻撃できません。cast() で魔法を使おう。" if battle.is_boss else
                "杖は1戦3回。敵HPを半分まで削れます。残りは魔法で削りましょう。")
        if battle.at_gate:
            hint = "「試練に答える」でコードを書こう。試練中は敵も動きません。"
        self.text(hint, 495, 618, 17, MUTED)
        self.text("↑ ↓ / W S 選択    Enter 決定", 112, 679, 18, MUTED)
        if not battle.at_gate:
            self.button((469, 672, 224, 34), f"H 薬草で回復（{game.adventure.herbs}個）", pygame.K_h)
        self.button((704, 672, 161, 34), "F4 属性相性表", pygame.K_F4)
        self.button((876, 672, 142, 34), "F11 コード図鑑", pygame.K_F11)
        self.button((1026, 672, 142, 34), "F3 過去の解答", pygame.K_F3)
        if game.scene == Scene.RESULT:
            if effect:
                self.click_targets.clear()
                return
            details = [game.result_quest, "報酬  スキルポイント +1"] if game.result_quest else []
            if battle.bonus:
                details.append(f"3回制の特別報酬　{battle.bonus}")
            elif game.result_won and battle.is_boss and game.can_rematch:
                details.append("金色の BOSS で3回制に再挑戦して装備を手に入れよう！")
            if not game.result_won and battle.messages and "強攻撃" in battle.messages[0]:
                details.append(battle.messages[0])
            if battle.last_spell_damage is not None:
                details.insert(0, f"最終ダメージ  {battle.last_spell_damage}")
            if game.result_quest and game.world != game.home:
                details.append(f"保存枠が1つ増えました（全{game.spell_slot_count}枠）")
            if game.result_quest:
                chapter = "prologue" if game.world == game.home else game.world.id
                town = next((game.worlds.get(town_id) for town_id, (gate, _) in QUEST_TOWNS.items()
                             if gate == chapter), None)
                if town is not None:
                    details.append(f"街のサブクエスト解放  {town.name}")
            if game.result_unlocks:
                unlocked = "  ".join(f"{ELEMENT_NAMES[element]}（{element}）" for element in game.result_unlocks)
                details.extend(("新しい属性を解放しました！", unlocked))
            if battle.spell_output:
                details.append("print() の出力")
                details.extend(self.attack_output_rows(battle.spell_output, 660, 22, 3))
            self.modal(game.result, "フィールドへ", details=tuple(details))

    def battle_spell_sidebar(self, app: "App", offset: int) -> None:
        game = app.game
        battle = game.battle
        assert battle is not None
        self.panel((112, 90 + offset, 326, 579 - offset))
        if battle.trial:
            self.bar("HP", game.player.hp, game.adventure.max_hp, 133, 148, "#9dc581")
            self.bar("MP", game.player.mp, game.adventure.max_mp, 133, 193, "#83bbb6", unlimited=game.debug_infinite_mp)
            if battle.companion is not None:
                self.group_enemy_status(battle, ((133, 237), (133, 277)))
                if not battle.analyzed:
                    self.code_text("print(enemy) で分析", 243, 258, 14, MUTED)
                self.code_text('cast("fire", 10, 1)   3つ目は敵の番号', 133, 314, 14, TEAL)
                self.reference_notes(problem_notes("\n".join(battle.trial.guide)), 334)
            elif battle.analyzed:
                self.text(battle.enemy.name, 133, 238, 14)
                self.text(f"HP  {battle.enemy_hp} / {battle.enemy.hp}", 133, 256, 14, MUTED)
                self.element_text(f"属性  {ELEMENT_NAMES[battle.element]}", 270, 256, 14, MUTED)
            else:
                self.code_text("print(enemy) で敵を調べる", 133, 245, 14, MUTED)
            if battle.companion is None:
                self.reference_notes(problem_notes("\n".join(battle.trial.guide)), 276)
        else:
            self.battle_spell_status(app, offset)
        if battle.trial and battle.show_hint:
            self.panel((128, 411, 294, 136), "#102b37")
            self.text("書き始めの例", 140, 414, 17, GOLD)
            self.button((325, 412, 89, 23), "F1 閉じる", pygame.K_F1)
            for index, example in enumerate(battle.trial.guide):
                self.code_text(str(index + 1), 139, 435 + index * 14, 12, MUTED)
                size = 13
                while size > 10 and self.code_width(example, size) > 256:
                    size -= 1
                self.code_text(example, 158, 435 + index * 14, size, TEAL)
        elif battle.trial and battle.hint_available:
            self.button((128, 447 + offset, 174, 34), "F1 ヒント", pygame.K_F1)
        elif battle.at_gate:
            self.text("2回間違えるとヒントを選べます", 133, 504, 16, MUTED)

        top = 551 if battle.trial else 447
        self.panel((127, top, 295, 103), "#102b37")
        self.text("戦闘アクション", 216, top + 5, 16, GOLD)
        self.combat_art(app, 177, 303 if battle.companion else 369, top + 95, small=True)
        if battle.trial:
            return

        effect = active_effect(battle.effects, battle.effect_ms)
        if battle.spell_output and (effect or battle.effect_ms < CAST_OUTPUT_MS):
            self.attack_output(battle.spell_output, 127, 553, 295)
            return
        if battle.ward:
            self.text("反撃を1回防げます", 133, 554, 16, TEAL)
        elif not battle.analyzed:
            self.text("敵を調べると有利な属性が分かります。", 133, 554, 16, MUTED)
        else:
            strong = ELEMENT_NAMES[COUNTER[battle.element]]
            weak = ELEMENT_NAMES[ADVANTAGE[battle.element]]
            self.element_text(f"有利  {strong} ×1.5     不利  {weak} ×0.5", 133, 554, 16)
        if battle.companion is not None:
            self.code_text('cast("fire", 14, 2)  →  敵2へ', 133, 577, 16, TEAL)
        else:
            self.code_text('cast("fire", 14)', 133, 577, 16, TEAL)
            self.text("火の魔法の例", 298, 577, 15, MUTED)
        lines = [line for message in battle.messages for line in self.wrapped_lines(message, 288, 15)]
        for index, line in enumerate(lines[:3]):
            self.text(line, 133, 599 + index * 18, 15)

    def battle_spell_status(self, app: "App", offset: int) -> None:
        game = app.game
        battle = game.battle
        assert battle is not None
        self.text("見習い魔法使い", 133, 111 + offset, 22, GOLD)
        self.bar("HP", game.player.hp, game.adventure.max_hp, 133, 147 + offset, "#9dc581")
        self.bar("MP", game.player.mp, game.adventure.max_mp, 133, 195 + offset, "#83bbb6", unlimited=game.debug_infinite_mp)
        if battle.companion is not None:
            self.group_enemy_status(battle, ((133, 250), (133, 291)))
            if not battle.analyzed:
                self.code_text("print(enemy) で2体を分析", 133, 332, 16, TEAL)
        elif battle.analyzed:
            self.text(battle.enemy.name, 133, 251 + offset, 22)
            self.bar("HP", battle.enemy_hp, battle.enemy.hp, 133, 286 + offset, "#d5b477")
            self.element_text(f"属性  {ELEMENT_NAMES[battle.element]}", 133, 334 + offset, 17, MUTED)
        else:
            self.analysis_prompt(133, 251 + offset)
        pygame.draw.line(self.surface, LINE, (133, 358 + offset), (415, 358 + offset))
        self.text("使える魔法属性", 133, 370 + offset, 18, GOLD)
        for index, element in enumerate(game.unlocked_elements):
            x, y = 133 + index % 2 * 143, 398 + offset + index // 2 * 23
            self.text(ELEMENT_NAMES[element], x, y, 17, ELEMENT_COLORS[element])
            self.code_text(element, x + 28, y, 17, ELEMENT_COLORS[element])

    def spell_editor(self, app: "App", offset: int = 0) -> None:
        editor = app.active_editor
        in_battle = app.game.scene == Scene.BATTLE
        if in_battle:
            self.battle_spell_sidebar(app, offset)
        else:
            self.panel((112, 90, 326, 579))
            self.text("保存枠は戦闘と共通", 134, 117, 21, GOLD)
            for index, detail in enumerate(("F6  選択中の枠に保存", "F7 枠を開く ／ ← → 前後の枠", "F8  保存したコードを呼び出す")):
                self.text(detail, 134, 161 + index * 38, 17)
            self.text("書きかけのコードも保存できます。", 134, 301, 17, MUTED)
            self.text("詠唱は戦闘で行います。", 134, 330, 17, MUTED)

        self.panel((455, 90 + offset, 713, 579 - offset))
        title = "コードエディター"
        if in_battle:
            title = "コード問題" if app.game.battle.trial else "詠唱コード"
        self.text(title, 478, 110 + offset, 25, GOLD)
        saved = editor.saved.name if editor.saved is not None else "空き"
        self.text(f"保存枠 {editor.slot + 1} / {app.game.spell_slot_count}  {saved}", 478, 146 + offset, 18, MUTED)
        if in_battle:
            self.text(editor.estimate_label(app.game), 838, 146 + offset, 17, GOLD)
        self.button((609 if in_battle else 700, 104 + offset, 124, 33), "F11 図鑑", pygame.K_F11)
        if in_battle:
            self.button((740, 104 + offset, 156, 33), "F4 属性相性表", pygame.K_F4)
        self.button((902, 104 + offset, 124, 33), "F3 過去の解答", pygame.K_F3)
        self.button((1032, 104 + offset, 113, 33), "Esc 戻る", pygame.K_ESCAPE)
        self.code_area(app)

        if editor.preview:
            self.saved_preview(app)
        else:
            self.spell_status(app)

        if in_battle and not editor.preview:
            self.text(editor.mp_advice(app.game), 485, 605, 15, TEAL)

        for x, y, width, height, key, text in BUTTONS:
            if in_battle or key != pygame.K_F5:
                left = x if in_battle else x - 128
                primary = key == (pygame.K_F5 if in_battle else pygame.K_F6)
                self.button((left, y, width, height), text, key, primary=primary)

    def saved_preview(self, app: "App") -> None:
        self.panel(PREVIEW_AREA, "#122531")
        editor = app.active_editor
        self.text(f"保存枠 {editor.slot + 1} のコード", 493, 429, 18, GOLD)
        self.button((672, 424, 101, 30), "← 前の枠", pygame.K_F7, modifiers=pygame.KMOD_SHIFT)
        self.button((779, 424, 101, 30), "次の枠 →", pygame.K_F7)
        self.button((886, 424, 111, 30), "F12 ガイド", pygame.K_F12)
        rows = editor.preview_rows()
        if not rows:
            self.text("この枠には保存されたコードがありません。", 493, 466, 18, MUTED)
            return
        start = editor.preview_offset
        end = min(start + PREVIEW_LINES, len(rows))
        if len(rows) > PREVIEW_LINES:
            self.button((1003, 425, 63, 29), "PgUp", pygame.K_PAGEUP)
            self.button((1071, 425, 63, 29), "PgDn", pygame.K_PAGEDOWN)
            self.text(f"{start + 1}–{end} / {len(rows)}", 1052, 589, 14, MUTED)
        for index, (number, line) in enumerate(rows[start:end]):
            y = 461 + index * 22
            self.text(number, 493, y, 16, MUTED)
            printable = "".join(char if char.isprintable() else " " for char in line)
            self.code_text(printable, 535, y, 17)

    def code_quest(self, app: "App") -> None:
        board = app.code_quests
        game = app.game
        self.heading(f"サブクエスト  {game.world.name}", game.speaker.name if game.speaker else "")
        self.panel((112, 90, 326, 579))
        self.panel((455, 90, 713, 579))
        cleared = board.cleared(game)
        self.text(f"街のコード依頼    {cleared} / {len(board.tasks)}", 132, 111, 20, GOLD)
        for index, task in enumerate(board.tasks):
            row = pygame.Rect(130, 145 + index * 43, 290, 39)
            current = index == board.index
            self.panel(row, "#254844" if current else PANEL)
            status = "達成" if index < cleared else "挑戦できる" if index == cleared else "前の依頼が必要"
            self.text(f"{index + 1}　{task.title}", 139, row.y + 2, 16, GOLD if current else INK)
            self.text(f"{QUEST_STAGES[index]}　／　{status}", 141, row.y + 21, 13, MUTED)
            if index <= cleared:
                self.click_targets.append(ClickTarget(row, pygame.K_F3, index))

        task = board.task
        y = self.reference_notes(task.references, 278)
        self.button((875, 105, 126, 34), "F11 図鑑", pygame.K_F11)
        self.button((1013, 105, 131, 34), "Esc 戻る", pygame.K_ESCAPE)
        if board.practice:
            self.quest_practice(app)
            return
        inputs, output = task.cases[0]
        self.text("ゲームが用意する値", 134, y + 6, 15, GOLD)
        self.text("代入は不要です。値を変えてF5で試します。", 134, y + 25, 14)
        y += 43
        if len(task.cases) > 1:
            next_inputs, _ = task.cases[1]
            for name, first in inputs.items():
                if name in next_inputs and first != next_inputs[name]:
                    example = f"{name}  1回目 {first!r} → 2回目 {next_inputs[name]!r}"
                    if self.code_width(example, 14) <= 280:
                        self.code_text(example, 134, y, 14, TEAL)
                        y += 22
                        break
        self.text(f"テスト1で入っている値（全{len(task.cases)}件）", 134, y + 6, 15, GOLD)
        y += 27
        for name, value in inputs.items():
            self.code_text(f"{name} → {value!r}", 134, y, 14, TEAL)
            y += 18
        self.text("期待する表示", 134, y + 3, 15, GOLD)
        y += 22
        for line in output.split("\n"):
            self.code_text(line or "（出力なし）", 134, y, 14)
            y += 17
        if task.example and not board.hint and y + 28 + len(task.example) * 17 <= 662:
            self.text("書き方の例", 134, y + 7, 15, GOLD)
            for index, line in enumerate(task.example):
                self.code_text(line, 134, y + 28 + index * 17, 14, TEAL)

        self.text(task.title, 478, 111, 24, GOLD)
        self.text("問題", 478, 149, 17, GOLD)
        for index, line in enumerate(self.wrapped_lines(task.prompt, 607, 18)):
            self.text(line, 535, 147 + index * 21, 18)
        self.code_area(app)
        self.spell_status(app)
        if board.hint:
            self.panel((478, 566, 667, 56), "#102b37")
            for index, line in enumerate(self.wrapped_lines(f"ヒント  {task.hint}", 635, 15)):
                self.text(line, 494, 572 + index * 18, 15, TEAL)
        self.button((478, 625, 132, 44), "F5 テスト", pygame.K_F5, primary=True)
        self.button((620, 625, 140, 44), "F1 ヒント", pygame.K_F1)
        self.button((770, 625, 146, 44), "F9 リセット", pygame.K_F9)
        if board.index + 1 < len(board.tasks) and board.index + 1 <= cleared:
            self.button((926, 625, 150, 44), "F3 次の依頼", pygame.K_F3)

    def quest_practice(self, app: "App") -> None:
        board = app.code_quests
        practice = board.practice
        assert practice is not None
        self.text(f"{board.practice_name} の練習", 478, 111, 24, GOLD)
        self.text("問題", 478, 149, 17, GOLD)
        self.text("このコードを動かすと、画面に何が出ますか？", 535, 147, 18)
        for index, line in enumerate(self.wrapped_lines(practice.explanation, 640, 16)):
            self.text(line, 478, 528 + index * 21, 16, TEAL)
        self.panel((478, 193, 667, 131), "#101e2b")
        for index, line in enumerate(practice.sample):
            self.code_text(line, 499, 209 + index * 24, 18, TEAL)
        for index, option in enumerate(practice.options):
            self.button((478, 347 + index * 52, 340, 43), f"{index + 1}  {option}", pygame.K_1 + index)
        self.text(board.practice_feedback or "答えを選びましょう。正解したら次へ進みます。", 478, 597, 17, MUTED)

    def reference_notes(self, notes: tuple[tuple[str, str], ...], y: int) -> int:
        if not notes:
            return y
        self.text("問題で使うコード", 134, y, 15, GOLD)
        y += 22
        for name, description in notes:
            line = f"{name}  {description}"
            size = 13
            while size > 11 and self.code_width(line, size) > 283:
                size -= 1
            for row in self.wrapped_lines(line, 283, size):
                self.code_text(row, 134, y, size, TEAL)
                y += 16
        return y

    def builder(self, app: "App") -> None:
        builder = app.builder
        project = builder.project
        self.heading("王国の復旧", "レイナ王国")
        self.panel((112, 90, 326, 579))
        self.panel((455, 90, 713, 579))
        self.button((1032, 104, 113, 33), "Esc 戻る", pygame.K_ESCAPE)
        if project is None:
            self.paragraph(builder.editor.message, 478, 184, 30, 21, GOLD)
            return

        level = app.game.learning.level
        completed = sum(module.accepted is not None for module in project.modules)
        self.text(f"制作ファイル    合格 {completed} / {len(MISSIONS)}", 134, 111, 21, GOLD)
        row_top, row_step, page_size = 166, 28, 8
        start = builder.index // page_size * page_size
        end = min(start + page_size, len(MISSIONS))
        page = start // page_size + 1
        pages = (len(MISSIONS) + page_size - 1) // page_size
        self.text(f"F2 / F3  前後   {page}/{pages}ページ", 134, 144, 14, MUTED)
        if start:
            self.button((301, 138, 53, 25), "前へ", pygame.K_F2, index=start - 1)
        if end < len(MISSIONS):
            self.button((363, 138, 53, 25), "次へ", pygame.K_F3, index=end)
        for index in range(start, end):
            mission, module = MISSIONS[index], project.modules[index]
            box = pygame.Rect(132, row_top + row_step * (index - start), 286, 26)
            current = index == builder.index
            self.panel(box, "#254844" if current else PANEL)
            self.click_targets.append(ClickTarget(box, pygame.K_F3, index))
            self.code_text(mission.filename, 149, box.top, 14, GOLD if current else INK)
            status = "まだ開けません" if level < mission.level else "合格" if module.accepted is not None else "未完成"
            self.text(f"課題{index + 1}  {mission.recommendation}から ／ {status}", 149, box.top + 13, 13, MUTED)

        mission = MISSIONS[builder.index]
        details_top = row_top + row_step * page_size + 9
        self.text(mission.label, 134, details_top, 20, GOLD)
        self.text(f"おすすめの進み具合  {mission.recommendation}", 134, details_top + 28, 16, TEAL)
        y = details_top + 50
        for line in mission.task:
            self.text(line, 134, y, 15)
            y += 19
        y = self.reference_notes(problem_notes(FALLBACKS[builder.index]), y + 4)
        if builder.hint:
            self.paragraph(f"ヒント {builder.hint}  {mission.hints[builder.hint - 1]}", 134, y + 9, 16, 15, TEAL)
        self.text(mission.filename, 478, 111, 24, GOLD)
        self.code_text(mission.signature, 478, 146, 17, TEAL)
        if builder.complete and app.game.finished:
            self.button((933, 141, 212, 28), "Shift+F7 王国のその後", pygame.K_F7, modifiers=pygame.KMOD_SHIFT)
        self.button((710, 104, 124, 33), "F11 図鑑", pygame.K_F11)
        self.button((847, 104, 173, 33), "F4 書き方・魔法", pygame.K_F4)
        if builder.editor.active:
            self.code_area(app)
        else:
            self.panel(CODE_AREA, "#101e2b")
            self.text(f"マップの「練習」で「{mission.lesson}」に合格すると書けます。", 501, 209, 19, MUTED)

        self.spell_status(app)
        controls = ((pygame.K_F1, "F1 ヒント", 105), (pygame.K_F5, "F5 テスト", 100),
                    (pygame.K_F6, "F6 保存", 93), (pygame.K_F7, "F7 プレビュー", 135),
                    (pygame.K_F8, "F8 ZIP出力", 109), (pygame.K_F10, "F10 履歴", 91))
        x = 478
        for key, label, width in controls:
            if builder.editor.active or key in (pygame.K_F7, pygame.K_F8):
                self.button((x, 625, width, 44), label, key, primary=key == pygame.K_F5)
                x += width + 6

    def builder_guide(self, app: "App") -> None:
        self.veil()
        self.panel((174, 94, 932, 526), "#162b36")
        mission = MISSIONS[app.builder.index]
        level = app.game.learning.level
        self.text("書き方・魔法", 203, 115, 27, GOLD)
        self.text("最初から入っているコード（ひな形）", 203, 164, 19, GOLD)
        starter_help = ("ゲームが読むクラス名と項目名を使い、空欄に値を書きます。かっこの中の名前は自分で決められます。" if mission.fields else
                        "ゲームから呼ぶので、関数名と引数の数をそろえます。かっこの中の名前は自分で決められます。")
        self.paragraph(starter_help, 203, 197, 22, 17)
        self.text("この課題で使う書き方", 203, 309, 19, GOLD)
        for index, line in enumerate(self.wrapped_lines(mission.writing, 395, 16)):
            self.code_text(line, 203, 341 + index * 20, 16, TEAL)
        if mission.function in ("pack_save", "encode_save", "load_saved"):
            self.text("辞書 → 文字 → ファイル → 文字 → 辞書", 622, 164, 19, GOLD)
            self.text("保存するとき", 622, 205, 17, GOLD)
            self.code_text('json.dumps({"hp": 6})', 622, 233, 17, TEAL)
            self.paragraph("辞書を文字に変えます。ゲームがその文字をセーブ用のファイルに書きます。", 622, 260, 21, 16)
            self.text("読み戻すとき", 622, 328, 17, GOLD)
            self.code_text('json.loads(\'{"hp": 6}\')', 622, 356, 17, TEAL)
            self.paragraph("ゲームがファイルを読み、受け取った文字を辞書に戻します。壊れた文字には except ValueError で対応します。", 622, 382, 21, 16)
            self.paragraph("ファイルがなければ、今の状態で続けます。", 622, 484, 21, 16)
            self.button((893, 550, 185, 40), "Esc / F4 閉じる", pygame.K_ESCAPE, primary=True)
            return
        if mission.function in ("next_position", "next_scene"):
            self.text("Pygame の1回の流れ", 622, 164, 20, GOLD)
            self.code_text("pygame.event.get()", 622, 213, 17, TEAL)
            self.paragraph("押されたキーや、ウィンドウを閉じた操作を受け取ります。", 622, 246, 23, 16)
            self.text("座標や画面の名前を更新する", 622, 313, 17, GOLD)
            self.paragraph("矢印キーなら移動先を計算し、壁なら止まります。Enter なら状況に応じて会話や戦闘に切り替えます。", 622, 346, 23, 16)
            self.code_text("draw(...) / pygame.display.flip()", 622, 444, 17, TEAL)
            self.paragraph("更新した状態を描きます。時間を使い、灯りの大きさも少しずつ変えます。", 622, 476, 23, 16)
            self.button((893, 550, 185, 40), "Esc / F4 閉じる", pygame.K_ESCAPE, primary=True)
            return
        if app.builder.index == 1:
            self.paragraph("第1章では max() で解けます。第2章のレッスンに合格すると、if でも解けます。", 203, 372, 22, 17)
        elif app.builder.index == SPELL_DAMAGE_INDEX:
            self.paragraph("from ファイル名 import 関数名 と書くと、別のファイルにある関数を名前で呼べます。", 203, 372, 22, 17)
        self.text("戦闘で使える魔法", 203, 457, 19, GOLD)
        if not level:
            self.text("「はじめての火花」に合格すると使えます。", 203, 490, 16, MUTED)
        else:
            for index, element in enumerate(app.game.unlocked_elements):
                x, y = 203 + (index % 2) * 183, 490 + (index // 2) * 25
                self.text(ELEMENT_NAMES[element], x, y, 16, ELEMENT_COLORS[element])
                self.code_text(element, x + 28, y, 16, ELEMENT_COLORS[element])

        self.text("王国の復旧で使える書き方", 622, 164, 20, GOLD)
        self.code_text("def / return / # / ( ) / \"文字\" / 数", 622, 202, 16, TEAL if level else MUTED)
        self.text("print(値) で途中の値を画面に出せます。", 622, 229, 16, INK)
        self.code_text("+ - * // %   名前 = 値   min() / max()", 622, 272, 16, TEAL if level >= 2 else MUTED)
        self.text("計算する・値に名前を付ける・小さい方や大きい方を選ぶ", 622, 299, 15)
        if level < 2:
            self.text("「威力を変える」に合格すると使えます。", 622, 324, 15, MUTED)
        self.code_text("if / elif / else    == != < <= > >=", 622, 372, 16, TEAL if level >= 3 else MUTED)
        self.text("もし〜なら・次の条件・どれにも当てはまらないとき", 622, 399, 15)
        self.code_text("and / or / not     True / False", 622, 437, 16, TEAL if level >= 3 else MUTED)
        self.text("両方・どちらか・反対   当てはまる・当てはまらない", 622, 464, 15)
        if level < 3:
            self.text("「相手に合わせて選ぶ」に合格すると使えます。", 622, 489, 15, MUTED)
        self.code_text("for / range()", 622, 519, 16, TEAL if level >= 4 else MUTED)
        self.text("指定した回数だけ、字下げした行を繰り返す", 622, 545, 15)
        self.button((893, 550, 185, 40), "Esc / F4 閉じる", pygame.K_ESCAPE, primary=True)

    def spell_status(self, app: "App") -> None:
        editor = app.active_editor
        self.panel(PREVIEW_AREA, "#122531")
        guides = app.editor_guides() if editor.active else ()
        if guides:
            self.button((1006, 423, 132, 31), "F12 操作ガイド", pygame.K_F12)
        if editor.last_run_source is None:
            prompt = {Scene.CODE_EDITOR: "コードを入力して F6 で保存します。",
                      Scene.BUILDER: "コードを書いて F5 でテストします。",
                      Scene.CODE_QUEST: "ここでコードを書き、F5で依頼をテストします。",
                      Scene.TUTORIAL: "「実行」を押して、文字と計算の答えを見てみましょう。"}.get(
                          app.game.scene, "コードを入力して F5 を押します。")
            self.text(editor.message or prompt, 493, 432, 18)
            if not editor.message:
                if app.game.scene == Scene.BUILDER:
                    self.text("最初から入っているコードが「ひな形」です。", 493, 458, 17, MUTED)
                    instruction = ("見本の self. で始まる行に値を入れましょう。"
                                   if MISSIONS[app.builder.index].fields else "def の行を残し、その下の空欄に書きましょう。")
                    self.text(instruction, 493, 483, 17, MUTED)
                    if app.settings.detailed_explanations:
                        self.text("関数に渡す値が引数、return で返す値が戻り値です。", 493, 510, 17, TEAL)
                else:
                    self.text("Ctrl+V 貼り付け    Ctrl+Z 元に戻す", 493, 458, 18, MUTED)
            if guides:
                first = guides[0]
                self.text(first.title, 493, 542, 16, GOLD)
                self.paragraph(first.body.split("。", 1)[0] + "。", 493, 566, 42, 15, MUTED)
            return

        pygame.draw.line(self.surface, LINE, (OUTPUT_AREA.left, 430), (OUTPUT_AREA.left, 594))
        self.text("判定" if app.game.scene in (Scene.BATTLE_LESSON, Scene.BUILDER) else "実行結果", 493, 431, 18, GOLD)
        if editor.error:
            diagnostic = editor.error
            location = f"{diagnostic.line}行目  " if diagnostic.line is not None else ""
            self.text(location + diagnostic.kind, 493, 458, 18, "#f0ad92")
            y = self.paragraph(diagnostic.message, 493, 482, 21, 16)
            self.paragraph(diagnostic.hint, 493, y + 3, 21, 16, MUTED)
        else:
            y = 458
            if app.game.scene == Scene.BATTLE_LESSON:
                self.text("不正解", 493, y, 18, "#f0ad92")
                y += 26
            self.paragraph(editor.message, 493, y, 21, 16)

        self.text("出力結果" if editor.last_run_source == editor.code.text else "前回の出力結果", 858, 431, 18, GOLD)
        rows = result_rows(editor.output)
        if app.game.scene == Scene.TUTORIAL:
            rows = rows[:1 + app.tutorial_elapsed // TUTORIAL_STEP_MS]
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

    def scroll_code(self, code: CodeBuffer, bounds: pygame.Rect, rows: int) -> None:
        visible_rows = self.follow_editor(code, bounds)
        last_row = max(0, code.text.count("\n") + 1 - visible_rows)
        self.editor_row = max(0, min(last_row, self.editor_row + rows))

    def follow_editor(self, code: CodeBuffer, bounds: pygame.Rect, *, composing: bool = False) -> int:
        visible_rows = (bounds.height - CODE_TOP_INSET) // CODE_ROW_HEIGHT
        if self.editor_buffer is not code:
            self.editor_buffer = code
            self.editor_row = self.editor_column = 0
            self.editor_location = None
        location = (code.text, code.caret, bounds.height)
        if location != self.editor_location or composing:
            self.editor_location = location
            caret_line = code.text.count("\n", 0, code.caret)
            self.editor_row = max(caret_line - visible_rows + 1, min(self.editor_row, caret_line))
        last_row = max(0, code.text.count("\n") + 1 - visible_rows)
        self.editor_row = min(self.editor_row, last_row)
        return visible_rows

    def code_area(self, app: "App") -> None:
        editor = app.active_editor
        code = editor.code
        bounds = editor_bounds(app)
        visible_rows = self.follow_editor(code, bounds, composing=bool(editor.composition))
        self.panel(bounds, "#101e2b")
        caret_line = code.text.count("\n", 0, code.caret)
        line_start, _ = code.current_line()
        caret_column = code.caret - line_start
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
                playing_row = (app.game.scene == Scene.TUTORIAL and editor.last_run_source == code.text == EXAMPLE
                               and index == app.tutorial_elapsed // TUTORIAL_STEP_MS)
                if error_row or playing_row or index == caret_line:
                    fill = "#533c3c" if error_row else "#254844" if playing_row else "#1a333f"
                    pygame.draw.rect(self.surface, fill, (485, y - 1, 652, 23))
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

    def battle_lesson(self, app: "App") -> None:
        journal = app.battle_lesson
        game = app.game
        lesson = journal.lesson
        topic = game.learning.topics[lesson.id]
        standalone = game.battle is None
        self.heading("コードの練習" if standalone else "戦闘チュートリアル", game.world.name)
        self.button((1030, 27, 138, 33), "F11 コード図鑑", pygame.K_F11)
        self.button((736, 27, 144, 28), "F3 過去の解答", pygame.K_F3)
        if journal.page != Page.SAMPLE:
            self.button((548, 27, 174, 28), "F4 実行プレビュー", pygame.K_F4)
        self.objective(app)
        self.panel((112, 90, 326, 579))
        self.panel((455, 90, 713, 579))

        self.text(lesson.title, 132, 114, 24, GOLD)
        self.text(lesson.category, 132, 150, 17, MUTED)
        if not standalone:
            art = self.small_battle_sprites.get(game.world.theme, self.small_battle_sprites["village"])
            self.surface.blit(art, art.get_rect(midtop=(382, 106)))
        if journal.page in (Page.CODE, Page.QUESTION):
            reference_end = self.lesson_references(lesson)
        else:
            self.paragraph(f"目標  {lesson.goal}", 132, 205, 15, 18)
        self.button((132, 630 if journal.page == Page.CODE else 618, 161, 34), "Esc いったん退く", pygame.K_ESCAPE)

        if journal.page == Page.CODE:
            self.text("実践試験", 478, 112, 25, GOLD)
            self.expected_result(journal.task.expected_result(), 1144, 117)
            self.text("問題", 478, 149, 17, GOLD)
            self.paragraph(journal.task.prompt, 535, 147, 32, 18)
            hint_height = exam_hint_height(app)
            if hint_height:
                self.question_context(journal.task.context, EXAM_HINT_TOP, hint_height,
                                      "書き方の見本", line_height=EXAM_HINT_ROW_HEIGHT)
            hint_top = max(467, reference_end + 6)
            if journal.hint_level:
                self.text(f"ヒント {journal.hint_level} / {len(journal.task.hints)}", 132, hint_top, 18, GOLD)
                self.paragraph(journal.task.hints[journal.hint_level - 1], 132, hint_top + 26, 19, 15)
            self.code_area(app)
            self.spell_status(app)
            for x, top, width, height, key, label in LEARNING_BUTTONS:
                if key == pygame.K_F2 and journal.hint_level <= 1:
                    continue
                if key == pygame.K_F1 and journal.hint_level == 0:
                    label = "F1 ヒント"
                self.button((x, top, width, height), label, key, primary=key == pygame.K_F5)
        elif journal.page == Page.SAMPLE:
            self.text("説明とサンプル", 478, 113, 25, GOLD)
            y = 163
            for note in lesson.notes_for(app.settings.detailed_explanations):
                y = self.paragraph(note, 478, y, 38, 17) + 6
            self.lesson_example(lesson, max(385, y + 6))
            if journal.feedback:
                self.text(journal.feedback, 478, 548, 18, GOLD)
            self.button((478, 582, 310, 40), "F5 / Enter サンプルを実行", pygame.K_F5, primary=True)
            self.button((805, 582, 339, 40), "F2 一手ずつ動きを見る", pygame.K_F2)
        elif journal.page == Page.QUESTION:
            question = lesson.questions[topic.step - 1]
            self.text(f"練習問題  {topic.step} / {len(lesson.questions)}", 478, 112, 25, GOLD)
            self.paragraph(question.prompt, 478, 164, 32, 20)
            if question.context:
                self.question_context(question.context, 226, 88, "問題のコード")
            self.menu(tuple(question.options), journal.choice, 478, 323 if question.context else 254, 667, code=True, step=47)
            if journal.feedback:
                self.paragraph(journal.feedback, 478, 473, 36, 18, GOLD)
            if journal.hint_level:
                self.paragraph(f"ヒント  {question.hint}", 478, 515, 36, 18)
            if journal.sample_output:
                self.text(journal.sample_output, 478, 577, 17, TEAL)
            self.text("クリックで回答    ↑ ↓ / W S 選択    Enter 決定", 478, 622, 17, MUTED)
            self.button((1007, 609, 138, 39), "F1 ヒント", pygame.K_F1)
        elif journal.page == Page.SUCCESS:
            self.text(game.result if standalone else "合格", 478, 114, 32, GOLD)
            self.paragraph(journal.feedback, 478, 184, 35, 21)
            self.text("出力結果", 478, 268, 19, MUTED)
            if journal.editor.output:
                self.code_examples(journal.editor.output.rstrip("\n"), 305)
            else:
                self.text("（出力なし）", 478, 305, 16, MUTED)
            if standalone:
                if game.result_quest:
                    self.text(game.result_quest, 478, 403, 20, GOLD)
                    self.text("スキルポイント +1", 478, 430, 18, TEAL)
                self.text("朝市の街のサブクエスト解放", 478, 455, 18, TEAL)
                for index, element in enumerate(game.result_unlocks):
                    self.element_text(f"属性解放  {ELEMENT_NAMES[element]}（{element}）", 478, 479 + index * 26, 19)
                self.button((478, 609, 207, 41), "Enter 村に戻る", pygame.K_RETURN, primary=True)
            else:
                self.text("この敵との戦闘を続けます。", 478, 468, 21, TEAL)
                self.button((478, 609, 207, 41), "Enter 戦闘を続ける", pygame.K_RETURN, primary=True)

    def expected_result(self, result: str, right: int, y: int) -> None:
        if result:
            label = self.label(f"期待する結果  {result}", 16, GOLD)
            self.surface.blit(label, label.get_rect(topright=(right, y)))

    def question_context(self, source: str, top: int, height: int, title: str, *, line_height: int = 19) -> None:
        self.panel((478, top, 667, height), "#101e2b")
        self.text(title, 1007, top + 8, 15, MUTED)
        for index, row in enumerate(source.splitlines()):
            y = top + 7 + index * line_height
            self.text(str(index + 1), 492, y, 14, MUTED)
            self.code_text(row, 528, y, min(line_height, 17), GOLD if "□" in row else TEAL)

    def lesson_references(self, lesson: Lesson) -> int:
        self.text("問題で使うコード", 132, 181, 16, GOLD)
        y = 207
        for reference in lesson.references:
            self.code_text(reference.code, 132, y, 15, TEAL)
            y += 18
            for line in textwrap.wrap(reference.description, 20):
                self.text(line, 132, y, 14)
                y += 18
            y += 2
        if lesson.level == 3:
            self.text("Tab 字下げ  Shift+Tab 戻す", 132, y, 14, MUTED)
            y += 21
        return y

    def code_examples(self, source: str, y: int) -> None:
        for index, line in enumerate(source.split("\n")[:4]):
            self.text(str(index + 1), 493, y + index * 27, 16, MUTED)
            printable = "".join(char if char.isprintable() else " " for char in line)
            self.code_text(printable[:29] + ("…" if len(printable) > 29 else ""), 532, y + index * 27, 20, TEAL)

    def lesson_example(self, lesson: Lesson, y: int) -> None:
        lines = lesson.sample.splitlines()
        height = max(108, 42 + len(lines) * 22)
        self.panel((478, y, 667, height), "#101e2b")
        pygame.draw.line(self.surface, LINE, (867, y + 10), (867, y + height - 10))
        self.text("コード例", 492, y + 9, 16, MUTED)
        self.text("画面に出る内容", 884, y + 9, 16, MUTED)
        for index, line in enumerate(lines):
            top = y + 33 + index * 22
            self.text(str(index + 1), 493, top, 15, MUTED)
            self.code_text(line, 527, top, 17, TEAL)
        for index, line in enumerate(lesson.sample_output.splitlines()):
            self.code_text(line, 884, y + 33 + index * 22, 17)
        if lesson.sample_enemy is not None:
            self.element_text(f"この例の相手  {ELEMENT_NAMES[lesson.sample_enemy]}", 884, y + height - 30, 15, MUTED)

    def veil(self) -> None:
        self.click_targets.clear()
        veil = pygame.Surface(LOGICAL_SIZE, pygame.SRCALPHA)
        veil.fill((7, 16, 24, 174))
        self.surface.blit(veil, (0, 0))

    def explanations(self, app: "App") -> None:
        self.veil()
        self.panel((260, 203, 760, 314), "#162b36")
        self.text("説明の詳しさ", 290, 230, 28, GOLD)
        self.text("自分の読みやすい方を選べます。設定からいつでも変えられます。", 290, 279, 19)
        for index, (name, detail) in enumerate((
            ("やさしく", "はじめての人向け。見本とふだんの言葉で説明します。"),
            ("くわしく", "引数や型など、Pythonで使う言葉も説明します。"),
        )):
            x = 290 + index * 354
            self.button((x, 329, 331, 46), f"{index + 1}  {name}", pygame.K_1 + index,
                        primary=index == app.explanation_choice)
            self.paragraph(detail, x + 4, 391, 16, 17, MUTED)
        self.text("← → で選ぶ   Enter で決定", 290, 469, 16, MUTED)
        self.button((836, 455, 151, 38), "Esc 戻る", pygame.K_ESCAPE)

    def editor_guide(self, app: "App") -> None:
        self.veil()
        cards = app.editor_guides()
        index = app.editor_guide_page
        card = cards[index]
        self.panel((222, 142, 836, 446), "#162b36")
        self.text("操作ガイド", 252, 168, 28, GOLD)
        self.text(f"{index + 1} / {len(cards)}", 887, 177, 17, MUTED)
        self.text(card.title, 252, 225, 25, TEAL)
        self.paragraph(card.body, 252, 271, 37, 20)
        if card.example:
            self.panel((252, 365, 776, 119), "#101e2b")
            for index_in_example, row in enumerate(card.example.splitlines()):
                self.code_text(row, 274, 379 + index_in_example * 23, 17)
        else:
            self.paragraph("Fキーが反応しないときは、Fnを押しながら試せます。画面のボタンも使えます。", 252, 389, 37, 17, MUTED)
        self.button((252, 516, 155, 39), "Esc 閉じる", pygame.K_ESCAPE)
        if index:
            self.button((617, 516, 171, 39), "← 前の説明", pygame.K_LEFT)
        label = "Enter 次の説明" if index + 1 < len(cards) else "Enter 終わる"
        self.button((801, 516, 226, 39), label, pygame.K_RETURN, primary=True)

    def matchups(self, app: "App") -> None:
        self.veil()
        self.panel((250, 132, 780, 394), "#162b36")
        self.text("属性相性表", 279, 155, 30, GOLD)
        assert app.game.battle is not None
        battle = app.game.battle
        enemy = battle.element if battle.analyzed else None
        if enemy is None:
            self.text("敵の属性は未分析です。print(enemy) で調べられます。", 279, 201, 19, MUTED)
        elif battle.companion is not None:
            current = "   ".join(f"敵{target}  {ELEMENT_NAMES[battle.target_element(target)]}"
                                for target in (1, 2) if battle.target_hp(target) > 0)
            self.element_text(current, 279, 201, 19)
        else:
            self.element_text(f"現在の敵の属性  {ELEMENT_NAMES[enemy]}", 279, 201, 19)
        for x, label in ((279, "使う魔法"), (531, "有利な相手  ×1.5"), (763, "不利な相手  ×0.5")):
            self.text(label, x, 243, 18, MUTED)
        for index, (attack, strong_against) in enumerate(ADVANTAGE.items()):
            weak_against = COUNTER[attack]
            y = 277 + index * 45
            if enemy in (strong_against, weak_against):
                self.panel((269, y - 3, 744, 31), "#254844")
            self.element_text(f"{ELEMENT_NAMES[attack]}   {attack}", 279, y, 18)
            self.text(ELEMENT_NAMES[strong_against], 531, y, 18, ELEMENT_COLORS[strong_against])
            self.text(ELEMENT_NAMES[weak_against], 763, y, 18, ELEMENT_COLORS[weak_against])
        self.text("同じ属性どうしは等倍（×1.0）です。", 279, 425, 17, MUTED)
        self.button((803, 466, 194, 36), "Esc / F4 閉じる", pygame.K_ESCAPE, primary=True)

    def code_index(self, app: "App") -> None:
        self.veil()
        self.panel((100, 65, 1080, 591), "#162b36")
        self.text("コード図鑑", 127, 83, 28, GOLD)
        self.button((964, 84, 188, 36), "Esc / F11 閉じる", pygame.K_ESCAPE)
        for index, label in enumerate(SECTIONS):
            self.button((127 + index * 177, 131, 166, 39), f"{index + 1}  {label}", pygame.K_1 + index,
                        primary=index == app.index_section)
        self.text("↑ ↓ / W S 選ぶ   ← → / A D 分類", 847, 143, 16, MUTED)

        entries = ENTRIES[app.index_section]
        selected = app.index_entry
        start = selected // PAGE_SIZE * PAGE_SIZE
        level = app.game.learning.level
        elements = app.game.unlocked_elements
        for index, entry in enumerate(entries[start:start + PAGE_SIZE], start):
            row = pygame.Rect(127, 186 + (index - start) * 48, 343, 43)
            self.panel(row, "#254844" if index == selected else PANEL)
            self.click_targets.append(ClickTarget(row, pygame.K_RETURN, index))
            locked = entry.requirement(level, elements)
            name = entry.name
            max_width = 245 if locked else 306
            if self.code_width(name, 18) > max_width:
                while self.code_width(name + "…", 18) > max_width:
                    name = name[:-1]
                name += "…"
            self.code_text(name, 145, row.y + 9, 18, ELEMENT_COLORS.get(entry.element, GOLD if index == selected else INK))
            if locked:
                self.text("未習得" if entry.element is None else "未解放", 402, row.y + 11, 15, MUTED)
        end = min(start + PAGE_SIZE, len(entries))
        self.text(f"{start + 1} - {end} / {len(entries)}", 128, 604, 16, MUTED)
        if start:
            self.button((233, 590, 111, 36), "PgUp 前へ", pygame.K_PAGEUP)
        if end < len(entries):
            self.button((354, 590, 115, 36), "PgDn 次へ", pygame.K_PAGEDOWN)

        entry = entries[selected]
        self.panel((492, 186, 660, 438), "#101e2b")
        self.code_text(entry.name, 520, 210, 29, ELEMENT_COLORS.get(entry.element, GOLD))
        before, game_only, after = entry.kind.partition("ゲーム専用")
        if game_only:
            self.index_badge(game_only, 520, 251)
            kind = (before + after.removeprefix("の")).strip()
            self.text(kind, 618, 256, 17, TEAL)
        else:
            self.text(entry.kind, 520, 256, 17, TEAL)
            if entry.game_example:
                self.index_badge(f"{entry.game_example} はゲーム専用", 520 + self.font(17).size(entry.kind)[0] + 18, 251)
        requirement = entry.requirement(level, elements)
        if requirement and entry.element is None:
            self.paragraph(requirement, 520, 308, 29, 20)
            return
        if entry.name in API_SOURCES and not requirement:
            self.button((938, 580, 193, 34), "F6 実装を見る", pygame.K_F6)
        attack = ATTACK_EXAMPLES.get(entry.name)
        if attack:
            self.button((958, 246, 174, 35), "F4 基本の使い方" if app.index_attack else "F4 戦闘での使い方", pygame.K_F4)
        if attack and app.index_attack:
            if level == 0:
                self.text("「はじめての火花」に合格すると攻撃できます。", 520, 310, 19)
                return
            self.text("戦闘に入力するコード", 520, 297, 18, GOLD)
            y, example, result = 333, attack.code, attack.effect
        else:
            end_description = self.paragraph(entry.description, 520, 295, 34, 17)
            self.text("コードの例", 520, end_description + 6, 17, GOLD)
            y, example, result = end_description + 35, entry.example, entry.result
        for line in example.splitlines():
            self.code_text(line, 520, y, 18)
            y += 22
        result_end = self.paragraph(result, 520, y + 13, 34, 17)
        if requirement:
            self.paragraph(requirement, 520, result_end + 8, 33, 17, GOLD)
        elif app.index_section == SECTIONS.index("記号"):
            self.text("例で使う関数や書き方は、レッスンで覚えていきます。", 520, 583, 16, MUTED)

    def api_source_overlay(self, app: "App") -> None:
        source = app.api_source
        assert source is not None
        self.veil()
        self.panel((100, 65, 1080, 591), "#162b36")
        heading = f"{source.title} の実装"
        self.code_text(heading, 128, 86, 28, GOLD)
        self.index_badge("読み取り専用", 148 + self.code_width(heading, 28), 87)
        self.button((954, 84, 198, 36), "Esc / F6 図鑑へ戻る", pygame.K_ESCAPE)
        for row, line in enumerate(self.wrapped_lines(source.explanation, 1015, 18)):
            self.text(line, 128, 136 + row * 24, 18)

        self.panel((126, 208, 1028, 336), "#101e2b")
        lines = source.lines()
        start = app.api_line
        old_clip = self.surface.get_clip()
        self.surface.set_clip(old_clip.clip(pygame.Rect(137, 217, API_SOURCE_WIDTH + 48, API_SOURCE_ROWS * 22)))
        for index, line in enumerate(lines[start:start + API_SOURCE_ROWS], start):
            y = 217 + (index - start) * 22
            self.code_text(str(index + 1), 144, y, 15, MUTED)
            self.code_text(line[app.api_column:], 185, y, 17)
        self.surface.set_clip(old_clip)
        self.text(f"{start + 1} - {min(start + API_SOURCE_ROWS, len(lines))} / {len(lines)} 行", 128, 579, 16, MUTED)
        self.text("↑ ↓ / ホイールで上下   ← → で横へ", 292, 579, 17, MUTED)

    def index_badge(self, label: str, x: int, y: int) -> None:
        width = self.font(16).size(label)[0] + 20
        self.panel((x, y, width, 28), "#584426")
        self.text(label, x + 10, y + 3, 16, GOLD)

    def review_overlay(self, app: "App") -> None:
        self.veil()
        self.panel((100, 65, 1080, 591), "#162b36")
        answers = app.confirmation == "answers"
        self.text("過去の解答" if answers else "チュートリアル", 128, 86, 28, GOLD)
        self.button((1000, 84, 152, 35), "Esc 閉じる", pygame.K_ESCAPE)
        if answers:
            entries = app.answer_entries()
            if not entries:
                self.text("戦闘のコード問題や実践試験に正解すると、ここに自分の解答が残ります。", 128, 165, 19)
                return
        else:
            self.button((817, 84, 170, 35), "F3 過去の解答", pygame.K_F3)
            entries = [("最初のプログラム", "コードを上から順に動かし、図鑑の使い方を練習します。", EXAMPLE)]
            lessons = app.review_lessons()
            entries.extend((lesson.title, lesson.goal, lesson.sample) for lesson in lessons)
            self.text("マップの「練習」をクリアすると追加", 128, 548, 17, MUTED)
        selected = app.review_index
        start = selected // 9 * 9
        for index, (title, _, _) in enumerate(entries[start:start + 9], start):
            row = pygame.Rect(128, 146 + (index - start) * 45, 315, 41)
            self.panel(row, "#254844" if index == selected else PANEL)
            self.text(title, 141, row.y + 9, 17, GOLD if index == selected else INK)
            self.click_targets.append(ClickTarget(row, pygame.K_RETURN, index))
        self.text(f"{selected + 1} / {len(entries)}   ↑ ↓ / W S", 130, 592, 16, MUTED)
        if answers and len(entries) > 9:
            self.button((128, 616, 134, 29), "← 前の一覧", pygame.K_LEFT)
            self.button((270, 616, 134, 29), "→ 次の一覧", pygame.K_RIGHT)
        title, prompt, source = entries[selected]
        self.panel((462, 145, 690, 444), "#101e2b")
        self.text(title, 480, 162, 22, GOLD)
        self.paragraph(prompt, 480, 201, 36, 17)
        code_y, line_spacing = 266, 25
        if not answers and selected:
            lesson = lessons[selected - 1]
            y = 239
            for note in lesson.notes:
                y = self.paragraph(note, 480, y, 39, 15) + 4
            code_y, line_spacing = y + 8, 19
        lines = source.splitlines()
        old_clip = self.surface.get_clip()
        self.surface.set_clip(pygame.Rect(474, code_y, 665, 576 - code_y))
        for index, line in enumerate(lines[app.answer_line:app.answer_line + 12], app.answer_line + 1):
            y = code_y + 2 + (index - app.answer_line - 1) * line_spacing
            self.text(str(index), 480, y, 14, MUTED)
            self.code_text(line[app.answer_column:], 522, y, 16)
        self.surface.set_clip(old_clip)
        if answers:
            self.button((478, 607, 117, 32), "PgUp 上へ", pygame.K_PAGEUP)
            self.button((606, 607, 117, 32), "PgDn 下へ", pygame.K_PAGEDOWN)
            self.text("A / D 左右にスクロール", 744, 614, 16, MUTED)
        else:
            label = "Enter もう一度試す" if selected == 0 else "Enter 実行プレビュー"
            self.button((478, 603, 258, 38), label, pygame.K_RETURN, primary=True)

    def lesson_preview(self, app: "App") -> None:
        self.veil()
        self.panel((100, 65, 1080, 591), "#162b36")
        lesson = app.preview_lesson
        outcome = app.preview_result
        assert lesson is not None and outcome is not None
        branch = lesson.id == "branch"
        title = "if・elif・else と字下げ" if branch else f"{lesson.title}の実行プレビュー"
        self.text(title, 128, 86, 28, GOLD)
        self.button((1000, 84, 152, 35), "Esc 戻る", pygame.K_ESCAPE)
        step = app.lesson_preview_step()
        if branch:
            for index, element in enumerate(("water", "fire", "wind")):
                self.button((130 + index * 208, 143, 193, 43), f"{index + 1} 相手を{ELEMENT_NAMES[element]}にする",
                            pygame.K_1 + index, primary=app.preview_enemy == element)
            self.element_text(f"{ELEMENT_NAMES[app.preview_enemy]}の相手", 132, 202, 19)
        else:
            total = len(STEPS[lesson.id])
            self.text(f"実行の流れ  {app.preview_step + 1} / {total}", 132, 157, 20, GOLD)
            self.button((391, 143, 123, 43), "← 前の手順", pygame.K_LEFT)
            self.button((523, 143, 123, 43), "→ 次の手順", pygame.K_RIGHT, primary=app.preview_step + 1 < total)
            self.button((655, 143, 167, 43), "F5 最初に戻る", pygame.K_F5)
        self.panel((130, 235, 607, 248), "#101e2b")
        lines = preview_source(lesson).splitlines()
        row_height = min(37, 224 // len(lines))
        for index, line in enumerate(lines, 1):
            y = 248 + (index - 1) * row_height
            active = index == step.line
            if active:
                self.panel((143, y - 4, 573, row_height - 4), "#254844")
            self.text(str(index), 154, y, 17, GOLD if active else MUTED)
            if line.endswith(":"):
                self.code_text(line[:-1], 190, y, 19)
                self.code_text(":", 190 + self.code_width(line[:-1], 19), y, 19, GOLD)
            else:
                self.code_text(line, 190, y, 19, TEAL if active else INK)
        self.panel((759, 235, 390, 248), "#101e2b")
        self.text("ここまでの出力", 777, 253, 20, GOLD)
        output = outcome.output.splitlines()[:step.output_lines]
        if not output:
            self.text("（まだ出力なし）", 777, 299, 18, MUTED)
        for index, line in enumerate(output):
            self.element_text(line, 777, 297 + index * 29, 22)
        if step.cast and outcome.spell:
            spell = outcome.spell
            self.element_text(f"{spell.name}が発動   威力 {spell.damage} / MP {spell.mp}", 777, 405, 18)
        self.paragraph(step.explanation, 132, 513, 49, 20)
        if branch:
            self.text("elif は前の条件が合わなかったときだけ、次の条件を調べます。", 132, 568, 19)
            self.text("条件の行の最後に半角の : を付け、動かす行を空白4つぶん右へずらします。", 132, 607, 19, GOLD)

    def modal(self, title: str, confirm: str, *, cancel: bool = False, details: tuple[str, ...] = ()) -> None:
        self.veil()
        extra = 38 * len(details)
        self.panel((275, 255 - extra // 2, 730, 201 + extra), "#162b36")
        self.text(title, 306, 297 - extra // 2, 30, GOLD)
        for index, detail in enumerate(details):
            y = 346 - extra // 2 + index * 38
            if any(f"（{element}）" in detail for element in ELEMENT_NAMES):
                self.element_text(detail, 306, y, 22, TEAL)
            else:
                self.text(detail, 306, y, 22, TEAL)
        button_y = 370 + extra // 2
        self.button((306, button_y, 215, 45), f"Enter {confirm}", pygame.K_RETURN, primary=True)
        if cancel:
            self.button((536, button_y, 215, 45), "Esc キャンセル", pygame.K_ESCAPE)

    def skill_tree(self, app: "App") -> None:
        adventure = app.game.adventure
        points = adventure.points(app.game.won_battle)
        colors = {"守り": "#63c6ad", "魔法": "#efca70", "旅": "#e58c98"}
        symbols = dict(zip(SKILLS, ("集", "盾", "踏", "薬", "息", "連", "相", "杖", "金", "HP", "MP", "＋"), strict=True))
        self.panel((112, 113, 594, 492), "#101e2c")
        self.text("守り", 209, 131, 20, colors["守り"])
        self.text("魔法", 386, 131, 20, colors["魔法"])
        self.text("旅", 576, 131, 20, colors["旅"])

        for key, skill in SKILLS.items():
            if skill.parent is None:
                continue
            x, y = skill.position
            px, py = SKILLS[skill.parent].position
            color = colors[skill.branch] if skill.parent in adventure.skills else "#405263"
            pygame.draw.lines(self.surface, color, False, ((px, py), (px, py - 40), (x, y + 38), (x, y)),
                              4 if key in adventure.skills else 2)

        for index, (key, skill) in enumerate(SKILLS.items()):
            x, y = skill.position
            rank = adventure.skill_rank(key)
            learned = rank > 0
            available = skill.parent is None or skill.parent in adventure.skills
            accent = colors[skill.branch] if available else "#546576"
            if index == app.selection:
                pygame.draw.circle(self.surface, GOLD, (x, y), 28, 2)
            pygame.draw.circle(self.surface, accent if learned else "#182838", (x, y), 22)
            pygame.draw.circle(self.surface, accent, (x, y), 22, 2)
            icon = self.label(str(rank) if skill.max_rank > 1 and rank else symbols[key], 20, "#101e2c" if learned else accent)
            self.surface.blit(icon, icon.get_rect(center=(x, y)))
            caption = self.label(skill.name, 16, INK if available else MUTED)
            label_rect = caption.get_rect(midtop=(x, y + 27))
            pygame.draw.rect(self.surface, "#101e2c", label_rect.inflate(12, 5), border_radius=4)
            self.surface.blit(caption, label_rect)
            target = pygame.Rect(x - 28, y - 28, 56, 56).union(label_rect)
            self.click_targets.append(ClickTarget(target, pygame.K_RETURN, index))

        key, skill = tuple(SKILLS.items())[app.selection]
        rank = adventure.skill_rank(key)
        complete = rank >= skill.max_rank
        locked = skill.parent is not None and skill.parent not in adventure.skills
        state = "最大ランク" if skill.max_rank > 1 else "習得済み"
        if not complete:
            state = "解放前" if locked else "強化できます" if points and rank else "習得できます" if points else "ポイント不足"
        self.panel((750, 113, 418, 462))
        self.text(f"スキルポイント  {points}", 773, 136, 24, GOLD)
        self.text("メインクエ・サブクエ達成ごとに +1", 773, 175, 17, MUTED)
        pygame.draw.line(self.surface, LINE, (773, 215), (1145, 215))
        self.text(skill.name, 773, 239, 26, colors[skill.branch])
        y = self.paragraph(skill.effect, 773, 288, 20, 18) + 22
        if skill.max_rank > 1:
            self.text(f"ランク  {rank} / {skill.max_rank}", 773, y, 20, TEAL)
            y += 30
            hp, mp = adventure.max_hp, adventure.max_mp
            limits = f"最大HP {hp}　最大MP {mp}" if complete else (
                f"HP {hp} → {hp + skill.hp}　 MP {mp} → {mp + skill.mp}")
            self.text(limits, 773, y, 19)
            y += 30
        self.text(state, 773, y, 20, TEAL if complete else GOLD)
        if locked:
            self.text(f"「{SKILLS[skill.parent].name}」の習得が必要です。", 773, y + 35, 18)
        elif not complete:
            self.text("必要なポイント  1", 773, y + 35, 18)
            if points:
                label = "Enter 強化する（1ポイント）" if rank else "Enter 習得する（1ポイント）"
                self.button((773, y + 70, 245, 38), label, pygame.K_KP_ENTER,
                            index=app.selection, primary=True)
        self.text("1クリックで詳細  ／  ダブルクリックで習得・強化", 112, 614, 17, MUTED)
        self.text("矢印キー / WASD で選ぶ  ／  Enter で習得・強化", 112, 649, 17, MUTED)
        self.button((1026, 590, 142, 34), "Esc 戻る", pygame.K_ESCAPE)

    def adventure_status(self, app: "App") -> None:
        game = app.game
        adventure = game.adventure
        self.panel((750, 134, 418, 433))
        action = ""
        if game.scene == Scene.SHOP:
            products = app.shop_items()
            selected = app.selection
            self.text(f"所持金  {adventure.gold}G", 773, 157, 20, TEAL)
            if selected < len(products):
                item = products[selected]
                title, price = ITEMS[item]
                details = (ITEM_EFFECTS[item], f"値段  {price}G")
                if item == "herb":
                    details += (f"回復量  HP {game.herb_healing}    所持数  {adventure.herbs}個",)
                    owned = adventure.herbs >= 99
                    if owned:
                        details += ("これ以上は持てません。",)
                else:
                    owned, equipped = app.equipment_status(item)
                    details += ("装備中" if equipped else "所持済み" if owned else "アイテム一覧から装備できます。",)
                if not owned and adventure.gold >= price:
                    action = "Enter 買う"
                elif not owned:
                    details += ("所持金が足りません。",)
            elif selected == len(products):
                title = "休む"
                details = ("無料で休み、HPとMPを全回復します。",)
                action = "Enter 休む"
            else:
                title = "戻る"
                details = ("店を出て、フィールドに戻ります。",)
        elif game.scene == Scene.QUESTS:
            if app.selection == 0:
                title = "メインクエ  王国を救う旅"
                details = (game.chapter, game.objective(), "各章をクリアするとスキルポイント +1")
            elif app.selection == 1:
                title = "サブクエ  旅支度"
                status = ("報酬受け取り済み" if adventure.side_reward else
                          "条件達成。報酬を受け取れます。" if adventure.charm_equipped else
                          "道具屋で護符を買いましょう。")
                details = (status,)
                if not adventure.charm_equipped and not adventure.side_reward:
                    details += ("アイテム一覧の「装備」から「アクセサリー」を選びます。",)
                details += ("報酬  8G・薬草1個", "スキルポイント +1")
                if adventure.charm_equipped and not adventure.side_reward:
                    action = "Enter 報酬を受け取る"
            elif app.selection == 2:
                title = "サブクエ  街のコード依頼"
                total = sum(len(tasks) for tasks in QUESTS.values())
                details = (f"達成 {sum(adventure.code_quests.values())} / {total}件",
                           "章をクリアしたら、街で「依頼」の札がある人と話しましょう。",
                           "依頼1件の達成でスキルポイント +1")
            else:
                title = "戻る"
                details = ("旅のメニューに戻ります。",)
        elif game.scene == Scene.INVENTORY:
            selected = app.selection
            if selected == len(app.options(Scene.INVENTORY)) - 1:
                title = "戻る"
                details = ("アイテム一覧に戻ります。" if app.inventory_page else "旅のメニューに戻ります。",)
            elif app.inventory_page == "items":
                title = "薬草"
                details = (f"HPを{game.herb_healing}回復します。", f"所持数  {adventure.herbs}個")
                if adventure.herbs and game.player.hp < game.adventure.max_hp:
                    action = "Enter 使う"
            elif app.inventory_page == "equipment":
                slot, item = EQUIPMENT_SLOTS[selected]
                title = adventure.gear_name(item)
                owned, equipped = app.equipment_status(item)
                rewards = adventure.rewards_for(item)
                effect = rewards[0].effect if rewards else ITEM_EFFECTS[item]
                details = (f"装備する場所  {slot}", effect,
                           "装備中" if equipped else "未装備" if owned else "街の店で買えます。")
                if len(rewards) > 1:
                    details += ("ほかの獲得品　" + "、".join(gear.name for gear in rewards[1:]),)
                if owned:
                    action = "Enter 外す" if equipped else "Enter 装備する"
            elif selected == 0:
                title = "アイテム"
                details = ("薬草など、使うとなくなる道具を確認できます。",)
                action = "Enter 開く"
            else:
                title = "装備"
                details = ("胴体・アクセサリー・武器を選び、装備したり外したりできます。",)
                action = "Enter 開く"
        else:
            title = "開発者用セーブ"
            details = ("章を移動すると、その章の開始状態で冒険を作り直します。",
                       "全属性の解放はこのプレイ中だけ有効です。",
                       "開発者用のセーブと設定を使用しています。")
        title_y = 199 if game.scene == Scene.SHOP else 156
        self.text(title, 773, title_y, 24, GOLD)
        y = title_y + 55
        for detail in details:
            y = self.paragraph(detail, 773, y, 20, 17) + 12
        if action:
            self.button((773, y + 8, 242, 38), action, pygame.K_KP_ENTER, index=app.selection, primary=True)
        if game.scene == Scene.QUESTS and app.selection == 0:
            self.text("章クリアで解放される属性", 773, y + 4, 20, GOLD)
            for index, (chapter, elements) in enumerate(zip(("序章", "第1章"), CHAPTER_REWARDS)):
                names = "・".join(ELEMENT_NAMES[element] for element in elements)
                status = "解放済み" if all(element in game.unlocked_elements for element in elements) else "未解放"
                self.element_text(f"{chapter}   {names}   {status}", 773, y + 36 + index * 25, 17)

    def draw(self, app: "App") -> pygame.Surface:
        self.surface.fill(BG)
        self.click_targets.clear()
        self.drawn_context = click_context(app)
        scene = app.game.scene
        if scene == Scene.TITLE:
            self.title(app)
        elif scene == Scene.INTRO:
            self.intro(app)
        elif scene == Scene.TUTORIAL:
            self.tutorial(app)
        elif scene in (Scene.FIELD, Scene.DIALOGUE):
            self.field(app)
            if scene == Scene.DIALOGUE:
                self.dialogue(app)
        elif scene == Scene.BOSS_OFFER:
            self.boss_offer(app)
        elif scene in (Scene.BATTLE, Scene.RESULT):
            self.battle(app)
        elif scene == Scene.BATTLE_LESSON:
            self.battle_lesson(app)
        elif scene == Scene.CODE_EDITOR:
            self.heading("コードを書く", app.game.chapter)
            self.objective(app)
            self.spell_editor(app)
        elif scene == Scene.BUILDER:
            self.builder(app)
        elif scene == Scene.CODE_QUEST:
            self.code_quest(app)
        elif scene == Scene.SKILLS:
            self.heading("スキルツリー", app.game.chapter)
            self.objective(app)
            self.skill_tree(app)
        else:
            is_settings = scene == Scene.SETTINGS
            title = {Scene.SETTINGS: "設定", Scene.PAUSE: "旅のメニュー", Scene.QUESTS: "クエスト",
                     Scene.INVENTORY: "アイテム一覧", Scene.SHOP: "装備と道具の店",
                     Scene.DEVELOPER: "開発者モード"}[scene]
            self.heading(title, app.game.chapter if scene != Scene.SETTINGS else "Code Grimoire")
            if scene == Scene.SHOP and app.game.speaker and app.game.speaker.dialogue:
                seller = app.game.speaker
                self.text(f"{seller.name}「{seller.dialogue[0]}」", 112, 83, 20, GOLD)
            elif not is_settings:
                self.objective(app)
            top = 104 if scene == Scene.PAUSE else 134
            step = 30 if scene == Scene.DEVELOPER else 44 if scene == Scene.PAUSE else 55
            self.menu(app.options(scene), app.selection, 112, top, 594, step=step)
            footer = top + len(app.options(scene)) * step + 17
            if scene == Scene.PAUSE:
                _, label, description = app.pause_entries()[app.selection]
                self.text("1クリックで説明  ／  ダブルクリックで決定", 750, 117, 18, MUTED)
                self.text("↑ ↓ / W S で選ぶ  ／  Enter で決定", 750, 145, 17, MUTED)
                self.panel((735, 185, 433, 162))
                self.text(label, 755, 205, 25, GOLD)
                self.paragraph(description, 755, 253, 20, 18, INK)
                self.button((750, 367, 142, 34), "Esc 戻る", pygame.K_ESCAPE)
            else:
                hint = ("1クリックで詳細  ／  ダブルクリックまたは Enter で決定" if scene in (Scene.SHOP, Scene.QUESTS, Scene.INVENTORY)
                        else "クリックで決定    ↑ ↓ / W S 選択    Enter 決定")
                self.text(hint, 112, footer, 18, MUTED)
            if is_settings:
                for index in (1, 2):
                    y = menu_row(112, 134, 594, index).y + 6
                    self.button((603, y, 41, 34), "−", pygame.K_LEFT, index=index)
                    self.button((651, y, 41, 34), "＋", pygame.K_RIGHT, index=index)
                self.text("← → / A D で選択中の項目を変更", 112, 464, 20, MUTED)
                detail = "くわしく" if app.settings.detailed_explanations else "やさしく"
                self.button((751, 134, 288, 39), f"F2 説明の詳しさ  {detail}", pygame.K_F2)
            elif scene != Scene.PAUSE:
                self.button((112, footer + 31, 142, 34), "Esc 戻る", pygame.K_ESCAPE)
                self.adventure_status(app)
        if app.notice:
            if scene == Scene.DEVELOPER:
                self.panel((750, 578, 418, 60), "#162b36")
                self.paragraph(app.notice, 767, 592, 21, 19, GOLD)
            elif scene == Scene.PAUSE:
                self.panel((735, 420, 433, 82), "#162b36")
                self.paragraph(app.notice, 751, 434, 22, 19, GOLD)
            else:
                self.panel((100, 604 if scene == Scene.FIELD else 634, 1080, 56), "#162b36")
                self.text(app.notice, 118, 616 if scene == Scene.FIELD else 646, 22, GOLD)
        if app.confirmation == "trial_hint":
            detail = "次の失敗で強攻撃を受けます。" if app.game.battle.limited else "何度でも解き直せます。"
            self.modal("書き始めのヒントを見ますか？", "見る", cancel=True,
                       details=(detail, "今は見ない場合も、F1で開けます。"))
        elif app.confirmation == "editor_guide":
            self.editor_guide(app)
        elif app.confirmation == "explanations":
            self.explanations(app)
        elif app.confirmation == "code_index":
            self.code_index(app)
        elif app.confirmation == "api_source":
            self.api_source_overlay(app)
        elif app.confirmation in ("tutorials", "answers"):
            self.review_overlay(app)
        elif app.confirmation == "lesson_preview":
            self.lesson_preview(app)
        elif app.confirmation == "matchups":
            self.matchups(app)
        elif app.confirmation == "builder_guide":
            self.builder_guide(app)
        elif app.confirmation == "restoration_ending":
            self.restoration_ending()
        elif app.confirmation in ("slot_save", "slot_load"):
            editor = app.active_editor
            slot = editor.slot + 1
            if app.confirmation == "slot_save":
                detail = ("この枠にあるコードは上書きされます。" if editor.saved else "編集中のコードをこの枠に保存します。")
                self.modal(f"保存枠 {slot} に保存しますか？", "保存", cancel=True, details=(detail,))
            else:
                self.modal(f"保存枠 {slot} から呼び出しますか？", "呼び出す", cancel=True,
                           details=("今の編集欄が、保存したコードに置き換わります。",))
        elif app.confirmation == "quest_reward":
            self.modal("サブクエ達成  旅支度", "閉じる", details=("報酬  8G・薬草1個・スキルポイント +1",))
        elif app.confirmation:
            title = "ゲームを終了しますか？" if app.confirmation == "quit" else "タイトルに戻りますか？"
            self.modal(title, "決定", cancel=True)
        return self.surface
