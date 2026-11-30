"""SDL のイベントを画面ごとのゲーム操作に変換する。"""

from dataclasses import replace
from pathlib import Path

import pygame

from audio.music import Music, track_for
from builder.missions import MISSIONS
from core.game import CHAPTER_AREAS, MAX_HP, MAX_MP, MAX_STAFF_ATTACKS, Action, Game, Scene
from editor.buffer import CodeBuffer
from interpreter.worker import execute
from learning.code_index import ENTRIES, PAGE_SIZE
from learning.lessons import COMPLETED_STEP, load_lessons
from persistence.storage import RESOLUTIONS, Settings, Storage, StorageError, user_data_path
from ui.builder import Builder
from ui.editor_guide import EXAM_GUIDES, LESSON_BASICS, SCENE_GUIDES, GuideCard
from ui.journal import Journal, Page
from ui.opening import EXAMPLE, STORY
from ui.spell_input import OUTPUT_AREA, PREVIEW_AREA, SpellInput
from ui.view import LOGICAL_SIZE, View, editor_bounds
from world.map_data import World

PROJECT = Path(__file__).resolve().parents[1]
DIRECTION = {
    pygame.K_UP: (0, -1), pygame.K_DOWN: (0, 1),
    pygame.K_LEFT: (-1, 0), pygame.K_RIGHT: (1, 0),
    pygame.K_w: (0, -1), pygame.K_s: (0, 1),
    pygame.K_a: (-1, 0), pygame.K_d: (1, 0),
}
CONFIRM_KEYS = (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE)
BATTLE_ACTIONS = (Action.ATTACK, None, Action.GUARD, Action.FLEE)
BATTLE_OPTIONS = tuple(action.value if action is not None else "コードで詠唱" for action in BATTLE_ACTIONS)
ADVENTURE_MENUS = (Scene.QUESTS, Scene.INVENTORY, Scene.SKILLS, Scene.SHOP)
PAUSE_PRIMARY = (
    (Scene.FIELD, "旅を続ける", "メニューを閉じて、今いる場所に戻ります。"),
    (Scene.QUESTS, "クエスト", "今の目的や、終わったおつかいを確認できます。"),
    (Scene.INVENTORY, "アイテム一覧", "薬草で体力を回復したり、護符を身につけたりできます。"),
    (Scene.SKILLS, "スキルツリー", "集めたポイントを使って、戦闘に役立つ力を覚えます。"),
    (Scene.SHOP, "商店（村）", "村のミラのそばで、薬草や護符を買ったり、休んだりできます。"),
    (Scene.CODE_EDITOR, "コードを書く", "戦闘に使うコードを書きます。保存すると、戦闘中にそのコードを呼び出せます。"),
    (Scene.BUILDER, "RPG制作", "自分のRPGを作ります。ゲームの名前や、戦いのルールをコードで書けます。"),
    ("code_index", "コード図鑑", "関数の使い方、魔法の意味、コードで使う記号を調べられます。"),
)
PAUSE_SYSTEM = (
    (Scene.SETTINGS, "設定", "画面の大きさや、音楽の音量を変えます。"),
    (None, "セーブ", "今いる場所や、旅とレッスンの進み具合を保存します。"),
    (Scene.TITLE, "タイトルへ", "最初の画面に戻ります。残したい旅の記録は先にセーブしてください。"),
)
PAUSE_DOUBLE_CLICK_MS = 450
INDEX_TABS = (pygame.K_1, pygame.K_2, pygame.K_3)
INDEX_SCENES = (Scene.FIELD, Scene.PAUSE, Scene.BATTLE, Scene.LEARNING, Scene.CODE_EDITOR, Scene.BUILDER)
VERTICAL_KEYS = (pygame.K_UP, pygame.K_DOWN, pygame.K_w, pygame.K_s)
NAVIGATION_SCENES = (Scene.TITLE, Scene.PAUSE, Scene.SETTINGS, Scene.BATTLE, Scene.DEVELOPER, *ADVENTURE_MENUS)
NAVIGATION_DELAY = 300
NAVIGATION_INTERVAL = 90


class App:
    def __init__(self, storage: Storage | None = None, *, dev_mode: bool = False) -> None:
        pygame.display.init()
        pygame.font.init()
        pygame.display.set_caption("Code Grimoire ― コードの魔導書 ―")
        self.dev_mode = dev_mode
        if storage is None:
            directory = user_data_path()
            storage = Storage(directory / "developer" if dev_mode else directory)
        self.storage = storage
        self.editor = SpellInput(self.storage)
        self.menu_editor = SpellInput(self.storage)
        self.tutorial_editor = SpellInput(self.storage)
        self.opening_page = 0
        self.tutorial_elapsed = 0
        self.editor_guide_page = 0
        self.builder = Builder(self.storage)
        lesson_dir = PROJECT / "data" / "lessons"
        lessons = tuple(lesson for file in ("prologue.json", "chapter2.json", "chapter3.json")
                        for lesson in load_lessons(lesson_dir / file))
        self.journal = Journal(lessons, self.storage)
        pygame.key.stop_text_input()
        maps = PROJECT / "data" / "maps"
        self.game = Game(World.load(maps / "village.json"),
                         tuple(World.load(maps / f"{name}.json") for name in CHAPTER_AREAS))
        self.notice = ""
        try:
            self.settings = self.storage.load_settings()
        except (OSError, StorageError):
            self.settings = Settings()
            self.notice = "設定を読み込めなかったため、標準設定を使用します。"
        try:
            self.set_display()
        except pygame.error:
            self.settings = Settings(bgm_volume=self.settings.bgm_volume,
                                     detailed_explanations=self.settings.detailed_explanations)
            self.set_display()
            self.notice = "保存されていた画面設定を適用できませんでした。"
        self.music = Music(self.settings.bgm_volume)
        self.view = View(self.game.world)
        self.clock = pygame.time.Clock()
        self.running = True
        self.selection = 0
        self.moving_key: int | None = None
        self.repeat_ms = 0
        self.navigation_key: int | None = None
        self.navigation_ms = 0
        self.navigation_context: tuple | None = None
        self.settings_parent = Scene.TITLE
        self.developer_parent = Scene.FIELD
        self.confirmation = ""
        self.explanation_choice = int(self.settings.detailed_explanations)
        self.index_section = 2
        self.index_entry = 0
        self.pause_click: tuple[int, int] | None = None
        self.dialogue_page = 0
        self.journal_parent = Scene.FIELD
        self.journal_selection = 0
        self.journal_return_to_editor = False
        self.last_checkpoint = self.checkpoint()

    @property
    def active_editor(self) -> SpellInput:
        if self.game.scene == Scene.TUTORIAL:
            return self.tutorial_editor
        if self.game.scene == Scene.LEARNING:
            return self.journal.editor
        if self.game.scene == Scene.CODE_EDITOR:
            return self.menu_editor
        if self.game.scene == Scene.BUILDER:
            return self.builder.editor
        return self.editor

    def set_display(self) -> None:
        size = (0, 0) if self.settings.fullscreen else RESOLUTIONS[self.settings.resolution]
        flags = pygame.FULLSCREEN if self.settings.fullscreen else pygame.RESIZABLE
        pygame.display.set_mode(size, flags)

    def change_settings(self, settings: Settings) -> None:
        previous = self.settings
        self.settings = settings
        if (settings.fullscreen, settings.resolution) != (previous.fullscreen, previous.resolution):
            try:
                self.set_display()
            except pygame.error:
                self.settings = previous
                self.set_display()
                self.notice = "この画面設定を適用できませんでした。"
                return
        if settings.bgm_volume != previous.bgm_volume:
            self.music.set_volume(settings.bgm_volume)
        try:
            self.storage.save_settings(settings)
        except (OSError, StorageError):
            self.notice = "設定は適用されましたが、保存できませんでした。"

    def run(self) -> None:
        try:
            while self.running:
                self.frame(self.clock.tick(60))
        finally:
            if self.editor.estimate_worker is not None:
                self.editor.estimate_worker.shutdown(cancel_futures=True)
            pygame.quit()

    def frame(self, elapsed_ms: int) -> None:
        if self.game.battle is not None and self.game.scene in (Scene.BATTLE, Scene.RESULT):
            self.game.battle.effect_ms += elapsed_ms
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                self.confirmation = "quit"
                self.active_editor.release_input()
            elif event.type == pygame.WINDOWFOCUSLOST:
                self.moving_key = None
                self.navigation_key = None
                self.pause_click = None
                self.active_editor.composition = ""
                self.active_editor.release_input()
            elif event.type == pygame.MOUSEWHEEL and self.confirmation == "code_index" and event.y:
                self.code_index_key(pygame.K_UP if event.y > 0 else pygame.K_DOWN)
            elif self.active_editor.active and not self.confirmation:
                self.editor_event(event)
            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                self.navigation_key = None
                self.click(self.logical_point(event.pos))
            elif (self.game.scene == Scene.LEARNING and self.journal.searching
                  and not self.confirmation and event.type == pygame.TEXTINPUT):
                self.journal.query = (self.journal.query + event.text)[:32]
                self.journal.search_started_at = pygame.time.get_ticks()
                self.journal.move_index(self.game, 0)
            elif event.type == pygame.KEYUP:
                if event.key == self.moving_key:
                    self.moving_key = None
                if event.key == self.navigation_key:
                    self.navigation_key = None
            elif event.type == pygame.KEYDOWN:
                context = self.selection_context() if event.key in VERTICAL_KEYS else None
                if context is not None:
                    if event.key == self.navigation_key and context == self.navigation_context:
                        continue
                    self.navigation_key = event.key
                    self.navigation_ms = NAVIGATION_DELAY
                    self.navigation_context = context
                self.key(event.key)

        if self.game.scene == Scene.FIELD and self.moving_key is not None and not self.confirmation:
            self.repeat_ms -= elapsed_ms
            if self.repeat_ms <= 0:
                self.move(self.moving_key)
                self.repeat_ms = 115

        self.update_navigation(elapsed_ms)
        if self.active_editor.active and not self.confirmation:
            self.active_editor.update(elapsed_ms)
        if self.game.scene == Scene.BATTLE and not self.confirmation:
            self.editor.update_estimate(self.game, elapsed_ms)
        if self.game.scene == Scene.TUTORIAL and not self.confirmation:
            self.tutorial_elapsed += elapsed_ms
        if self.game.scene == Scene.LEARNING and not self.confirmation:
            self.journal.update_time(self.game, elapsed_ms)
        self.autosave()
        audio_scene = self.journal_parent if self.game.scene == Scene.LEARNING else self.game.scene
        won = self.game.result_won if audio_scene == Scene.RESULT else self.game.won_battle
        self.music.update(track_for(audio_scene, self.settings_parent, won, self.game.world.theme), elapsed_ms)
        logical = self.view.draw(self)
        window = pygame.display.get_surface()
        viewport = self.viewport()
        if self.active_editor.active or (self.game.scene == Scene.LEARNING and self.journal.searching):
            x, y = self.view.editor_caret
            pygame.key.set_text_input_rect(pygame.Rect(
                viewport.x + x * viewport.width // LOGICAL_SIZE[0],
                viewport.y + y * viewport.height // LOGICAL_SIZE[1], 1, 24,
            ))
        window.fill("#090e1d")
        frame = logical if viewport.size == LOGICAL_SIZE else pygame.transform.scale(logical, viewport.size)
        window.blit(frame, viewport.topleft)
        pygame.display.flip()

    def selection_context(self) -> tuple | None:
        if self.confirmation == "code_index":
            return ("code_index", self.index_section)
        if self.confirmation or self.active_editor.active:
            return None
        scene = self.game.scene
        if scene in NAVIGATION_SCENES:
            return (scene,)
        if scene == Scene.LEARNING and not self.journal.searching and self.journal.page in (Page.INDEX, Page.QUESTION):
            return (scene, self.journal.page)
        return None

    def update_navigation(self, elapsed_ms: int) -> None:
        if self.navigation_key is None:
            return
        if self.navigation_context != self.selection_context():
            self.navigation_key = None
            return
        self.navigation_ms -= min(elapsed_ms, NAVIGATION_DELAY)
        while self.navigation_ms <= 0:
            self.key(self.navigation_key)
            self.navigation_ms += NAVIGATION_INTERVAL

    def viewport(self) -> pygame.Rect:
        width, height = pygame.display.get_window_size()
        scale = min(width / LOGICAL_SIZE[0], height / LOGICAL_SIZE[1])
        target_width = max(1, int(LOGICAL_SIZE[0] * scale))
        target_height = max(1, int(LOGICAL_SIZE[1] * scale))
        return pygame.Rect((width - target_width) // 2, (height - target_height) // 2, target_width, target_height)

    def editor_event(self, event: pygame.event.Event) -> None:
        editor = self.active_editor
        if event.type == pygame.KEYDOWN:
            self.editor_key(event.key, getattr(event, "mod", 0))
        elif event.type == pygame.KEYUP:
            editor.key_up(event.key, getattr(event, "mod", 0))
        elif event.type == pygame.TEXTINPUT:
            editor.composition = ""
            editor.insert(event.text)
        elif event.type == pygame.TEXTEDITING:
            editor.composition = event.text[:48]
            if editor.composition:
                editor.release_input()
        elif not editor.composition:
            self.editor_pointer(event)
        if self.game.scene == Scene.RESULT:
            self.editor.close()

    def editor_key(self, key: int, modifiers: int) -> None:
        editor = self.active_editor
        if key == pygame.K_F12 and not editor.composition and self.editor_guides():
            editor.release_input()
            self.editor_guide_page = 0
            self.confirmation = "editor_guide"
        elif self.game.scene == Scene.TUTORIAL and key in (pygame.K_ESCAPE, pygame.K_F5, pygame.K_F8, pygame.K_F10):
            if key == pygame.K_ESCAPE or (key == pygame.K_F10 and editor.last_run_source is not None and editor.error is None):
                editor.close()
                self.switch(Scene.FIELD)
            elif not editor.composition and key == pygame.K_F8:
                editor.code = CodeBuffer(EXAMPLE)
                editor.clear_result()
            elif not editor.composition and key == pygame.K_F5:
                result = execute(editor.code.text, 2, elements=())
                editor.show_result(result)
                self.tutorial_elapsed = 0
                editor.message = "画面に1行目から順に出ました。" if result.output else "print() で文字や計算の答えを出せます。"
        elif key == pygame.K_F11 and not editor.composition and self.game.scene in INDEX_SCENES:
            self.open_code_index()
        elif self.game.scene == Scene.BUILDER and key in (
            pygame.K_ESCAPE, pygame.K_F1, pygame.K_F2, pygame.K_F3, pygame.K_F4, pygame.K_F5,
            pygame.K_F6, pygame.K_F7, pygame.K_F8, pygame.K_F10,
        ):
            if not editor.composition or key == pygame.K_ESCAPE:
                self.builder_key(key)
        elif self.game.scene == Scene.CODE_EDITOR and key == pygame.K_ESCAPE:
            editor.close()
            self.switch(Scene.PAUSE, self.pause_index(Scene.CODE_EDITOR))
        elif self.game.scene == Scene.BATTLE and key == pygame.K_F4 and not editor.composition:
            self.open_matchups()
        elif self.game.scene == Scene.LEARNING and key in (
            pygame.K_ESCAPE, pygame.K_F1, pygame.K_F2, pygame.K_F5, pygame.K_F6, pygame.K_F7, pygame.K_F8,
        ):
            if key == pygame.K_ESCAPE:
                self.journal.index_page()
            elif not editor.composition:
                self.editor_shortcut(key)
        elif self.game.scene == Scene.BATTLE and key == pygame.K_F1 and not editor.composition:
            self.open_journal()
        else:
            editor.key(key, modifiers, self.game)

    def logical_point(self, position: tuple[int, int]) -> tuple[int, int]:
        viewport = self.viewport()
        return (
            (position[0] - viewport.x) * LOGICAL_SIZE[0] // viewport.width,
            (position[1] - viewport.y) * LOGICAL_SIZE[1] // viewport.height,
        )

    def editor_pointer(self, event: pygame.event.Event) -> None:
        editor = self.active_editor
        bounds = editor_bounds(self)
        if event.type == pygame.MOUSEWHEEL:
            point = self.logical_point(pygame.mouse.get_pos())
            if editor.preview and PREVIEW_AREA.collidepoint(point):
                editor.scroll_preview(-event.y * 3)
            elif not editor.preview and OUTPUT_AREA.collidepoint(point):
                editor.scroll_output(-event.y * 3)
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            point = self.logical_point(event.pos)
            if bounds.collidepoint(point):
                editor.dragging = True
                position = self.view.code_position(editor.code, point, dragging=False, bounds=bounds)
                editor.code.seek(position, selecting=bool(pygame.key.get_mods() & pygame.KMOD_SHIFT))
                return
            self.click(point)
        elif editor.dragging and (event.type == pygame.MOUSEMOTION or (
            event.type == pygame.MOUSEBUTTONUP and event.button == 1
        )):
            point = self.logical_point(event.pos)
            position = self.view.code_position(editor.code, point, dragging=True, bounds=bounds)
            editor.code.seek(position, selecting=True)
            if event.type == pygame.MOUSEBUTTONUP:
                editor.dragging = False

    def editor_shortcut(self, key: int) -> None:
        if self.game.scene == Scene.LEARNING:
            if key == pygame.K_F1:
                self.journal.hint(self.game)
            elif key == pygame.K_F2:
                self.journal.hint(self.game, -1)
            elif key == pygame.K_F5:
                self.journal.submit(self.game)
        else:
            self.editor.shortcut(key, self.game)

    def open_journal(self) -> None:
        self.journal_parent = self.game.scene
        self.journal_selection = self.selection
        self.journal_return_to_editor = self.editor.active
        if self.editor.active:
            self.editor.close()
        self.journal.index_page()
        self.switch(Scene.LEARNING)

    def close_journal(self) -> None:
        self.journal.index_page()
        self.switch(self.journal_parent, self.journal_selection)
        if self.journal_return_to_editor:
            self.editor.start()

    def journal_key(self, key: int) -> None:
        journal = self.journal
        if journal.searching:
            if key == pygame.K_BACKSPACE:
                journal.query = journal.query[:-1]
                journal.search_started_at = pygame.time.get_ticks()
                journal.move_index(self.game, 0)
            elif key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_ESCAPE):
                journal.searching = False
                pygame.key.stop_text_input()
            return
        if key == pygame.K_ESCAPE:
            if journal.page == Page.INDEX:
                self.close_journal()
            else:
                journal.index_page()
            return
        _, vertical = DIRECTION.get(key, (0, 0))
        if journal.page == Page.INDEX:
            if vertical:
                journal.move_index(self.game, vertical)
            elif key in CONFIRM_KEYS or key == pygame.K_r:
                journal.open_lesson(self.game, review=key == pygame.K_r)
            elif key == pygame.K_SLASH:
                journal.searching = True
                journal.search_started_at = pygame.time.get_ticks()
                journal.query = ""
                journal.move_index(self.game, 0)
                pygame.key.start_text_input()
            elif key == pygame.K_f and journal.index in journal.entries(self.game):
                topic = self.game.learning.topics[journal.lesson.id]
                topic.favorite = not topic.favorite
                journal.move_index(self.game, 0)
            elif key == pygame.K_TAB:
                journal.favorites_only = not journal.favorites_only
                journal.move_index(self.game, 0)
            elif (key == pygame.K_t and self.journal_parent == Scene.FIELD and self.game.world == self.game.home
                  and self.game.won_battle and self.game.learning.level):
                self.close_journal()
                if self.game.begin_practice():
                    self.selection = 0
                    self.editor.reset()
        elif journal.page == Page.QUESTION and vertical:
            journal.choice = (journal.choice + vertical) % len(journal.lesson.questions[self.game.learning.topics[journal.lesson.id].step - 1].options)
        elif key == pygame.K_F1:
            journal.hint(self.game)
        elif key in CONFIRM_KEYS or key == pygame.K_F5 and journal.page == Page.SAMPLE:
            journal.advance(self.game)

    def switch(self, scene: Scene, selection: int = 0) -> None:
        self.game.scene = scene
        self.navigation_key = None
        self.pause_click = None
        self.selection = selection
        self.notice = ""
        self.moving_key = None

    def move(self, key: int) -> None:
        self.notice = ""
        self.game.move(*DIRECTION[key])
        if self.game.field_message:
            self.notice = self.game.field_message
        if self.game.scene == Scene.BATTLE:
            self.selection = 0
            self.moving_key = None
            self.editor.reset()

    def checkpoint(self) -> tuple:
        game = self.game
        return game.world.id, game.won_battle, game.learning.level, game.adventure.to_json()

    def autosave(self) -> None:
        if self.game.scene != Scene.FIELD or self.confirmation:
            return
        checkpoint = self.checkpoint()
        if checkpoint == self.last_checkpoint:
            return
        self.last_checkpoint = checkpoint
        try:
            self.storage.save(self.game, automatic=True)
        except (OSError, StorageError):
            self.notice = "オートセーブを保存できませんでした。"

    def save(self) -> None:
        try:
            self.storage.save(self.game)
            self.notice = "旅の記録を保存しました。"
        except (OSError, StorageError) as error:
            self.notice = str(error) if isinstance(error, StorageError) else "旅の記録を保存できませんでした。"

    def key(self, key: int) -> None:
        if self.confirmation == "editor_guide":
            self.editor_guide_key(key)
            return
        if self.confirmation == "explanations":
            self.explanation_key(key)
            return
        if self.confirmation == "code_index":
            self.code_index_key(key)
            return
        if self.confirmation:
            if key in CONFIRM_KEYS:
                if self.confirmation == "quit":
                    if self.game.scene != Scene.BUILDER or self.builder.finish_edit():
                        self.running = False
                elif self.confirmation == "title":
                    self.switch(Scene.TITLE)
                self.confirmation = ""
            elif key == pygame.K_ESCAPE or (self.confirmation in ("matchups", "builder_guide") and key == pygame.K_F4):
                self.confirmation = ""
            return

        scene = self.game.scene
        if scene == Scene.INTRO:
            if key == pygame.K_ESCAPE or (key in (*CONFIRM_KEYS, pygame.K_RIGHT) and self.opening_page == len(STORY) - 1):
                self.start_tutorial()
            elif key in (*CONFIRM_KEYS, pygame.K_RIGHT):
                self.opening_page += 1
            elif key == pygame.K_LEFT:
                self.opening_page = max(0, self.opening_page - 1)
        elif key == pygame.K_F2 and scene in (Scene.TITLE, Scene.SETTINGS):
            self.navigation_key = None
            self.notice = ""
            self.explanation_choice = int(self.settings.detailed_explanations)
            self.confirmation = "explanations"
        elif key == pygame.K_F11 and scene in INDEX_SCENES:
            self.open_code_index()
        elif self.dev_mode and key == pygame.K_F12 and scene in (Scene.FIELD, Scene.PAUSE):
            self.developer_parent = scene
            self.switch(Scene.DEVELOPER)
        elif scene == Scene.LEARNING:
            self.journal_key(key)
        elif scene == Scene.BUILDER:
            self.builder_key(key)
        elif key == pygame.K_g and scene in (Scene.FIELD, Scene.BATTLE):
            self.open_journal()
        elif scene == Scene.BATTLE and key == pygame.K_F4:
            self.open_matchups()
        elif scene == Scene.BATTLE and key == pygame.K_h:
            self.game.act(Action.HERB)
        elif scene == Scene.FIELD:
            if key in DIRECTION:
                self.move(key)
                if self.game.scene == Scene.FIELD:
                    self.moving_key = key
                    self.repeat_ms = 195
            elif key == pygame.K_c:
                self.rest_at_campfire()
            elif key in (*CONFIRM_KEYS, pygame.K_e):
                if self.game.world.near_npc(self.game.player.position):
                    self.dialogue_page = 0
                    self.game.talk()
                    self.moving_key = None
                elif self.game.world.near_campfire(self.game.player.position):
                    self.rest_at_campfire()
            elif key == pygame.K_ESCAPE:
                self.switch(Scene.PAUSE)
        elif scene == Scene.DIALOGUE:
            if key in (*CONFIRM_KEYS, pygame.K_e):
                message = self.game.dialogue[self.game.dialogue_index]
                if self.dialogue_page + 1 < len(self.view.dialogue_pages(message)):
                    self.dialogue_page += 1
                    return
                self.dialogue_page = 0
                self.game.advance_dialogue()
                if self.game.scene == Scene.FIELD and self.game.learning.level == 0:
                    self.open_journal()
        elif scene == Scene.RESULT:
            if key in CONFIRM_KEYS:
                self.game.leave_result()
                self.selection = 0
        else:
            self.menu_key(scene, key)

    def rest_at_campfire(self) -> None:
        game = self.game
        before = game.player.hp, game.player.mp
        if not game.rest_at_campfire():
            return
        self.moving_key = None
        if before != (game.player.hp, game.player.mp):
            self.last_checkpoint = None
        self.notice = "焚火で休憩しました。HPとMPが全回復しました。"

    def options(self, scene: Scene) -> tuple[str, ...]:
        if scene == Scene.TITLE:
            return ("ニューゲーム", "コンティニュー", "設定", "終了", "オートセーブから再開")
        if scene == Scene.PAUSE:
            return tuple(label for _, label, _ in self.pause_entries())
        if scene == Scene.DEVELOPER:
            return ("序章へ移動", "第1章へ移動", "第2章へ移動", "第3章へ移動", "全属性と構文を解放",
                    "HPとMPを全回復", "所持金と薬草を追加", "戻る")
        adventure = self.game.adventure
        if scene == Scene.SHOP:
            return ("薬草を買う（6G）", "護りの護符を買う（12G）", "休む（無料）", "戻る")
        if scene == Scene.INVENTORY:
            charm = "護符を外す" if adventure.charm_equipped else "護符を装備する"
            return (f"薬草を使う（{adventure.herbs}個）", charm, "戻る")
        if scene == Scene.SKILLS:
            return ("集中（スキル点1）", "護身（スキル点1）", "戻る")
        if scene == Scene.QUESTS:
            return ("メインクエを確認", "サブクエの報酬を受け取る", "戻る")
        if scene == Scene.SETTINGS:
            width, height = RESOLUTIONS[self.settings.resolution]
            mode = "フルスクリーン" if self.settings.fullscreen else "ウィンドウ"
            volume = f"{self.settings.bgm_volume}%" if self.settings.bgm_volume else "オフ"
            return (f"画面モード   {mode}", f"ウィンドウサイズ   {width} × {height}", f"BGM音量   {volume}", "戻る")
        battle = self.game.battle
        if battle is not None:
            remaining = MAX_STAFF_ATTACKS - battle.staff_attacks
            outcome = self.editor.estimated(self.game)
            spells = outcome.spells if outcome is not None else ()
            cost = self.game.spell_cost(spells) if spells else "—"
            command = "コード問題を解く" if battle.trial else f"コードで詠唱（MP {cost}）"
            return (f"杖で攻撃（残り{remaining}回）", command, *BATTLE_OPTIONS[2:])
        return BATTLE_OPTIONS

    def click(self, point: tuple[int, int]) -> None:
        target = self.view.hit_target(self, point)
        if self.game.scene == Scene.PAUSE and not self.confirmation:
            previous = self.pause_click
            self.pause_click = None
            if target is not None and target.index is not None:
                now = pygame.time.get_ticks()
                self.selection = target.index
                if previous is not None and previous[0] == target.index and now - previous[1] <= PAUSE_DOUBLE_CLICK_MS:
                    self.pause_action()
                else:
                    self.pause_click = (target.index, now)
                return
        if target is None:
            return
        if self.confirmation == "code_index" and target.index is not None:
            self.index_entry = target.index
            return
        if self.confirmation:
            self.key(target.key)
            return

        if self.game.scene == Scene.BUILDER and target.index is not None:
            self.builder.select(target.index, self.game.learning.level)
            return
        if self.game.scene == Scene.LEARNING:
            if self.journal.searching and (target.index is not None or target.key not in (pygame.K_RETURN, pygame.K_ESCAPE)):
                self.journal_key(pygame.K_RETURN)
            if target.index is not None:
                if self.journal.page == Page.INDEX:
                    self.journal.index = target.index
                else:
                    self.journal.choice = target.index
        elif target.index is not None:
            self.selection = target.index

        if self.active_editor.active:
            self.editor_key(target.key, 0)
        else:
            self.key(target.key)

    def battle_action(self) -> None:
        action = BATTLE_ACTIONS[self.selection]
        if action is None:
            self.editor.start()
        elif self.game.act(action) and action == Action.FLEE:
            self.switch(Scene.FIELD)
            self.notice = "戦闘から逃げました。"

    def open_matchups(self) -> None:
        self.editor.release_input()
        self.confirmation = "matchups"

    def open_code_index(self) -> None:
        self.active_editor.release_input()
        self.moving_key = None
        self.navigation_key = None
        self.pause_click = None
        self.confirmation = "code_index"

    def code_index_key(self, key: int) -> None:
        if key in (pygame.K_ESCAPE, pygame.K_F11):
            self.navigation_key = None
            self.confirmation = ""
        elif key in INDEX_TABS:
            self.index_section = INDEX_TABS.index(key)
            self.index_entry = 0
        elif key in (pygame.K_LEFT, pygame.K_RIGHT, pygame.K_a, pygame.K_d, pygame.K_TAB):
            direction = -1 if key in (pygame.K_LEFT, pygame.K_a) else 1
            self.index_section = (self.index_section + direction) % len(INDEX_TABS)
            self.index_entry = 0
        else:
            offset = {pygame.K_UP: -1, pygame.K_DOWN: 1, pygame.K_w: -1, pygame.K_s: 1,
                      pygame.K_PAGEUP: -PAGE_SIZE, pygame.K_PAGEDOWN: PAGE_SIZE}.get(key, 0)
            self.index_entry = max(0, min(len(ENTRIES[self.index_section]) - 1, self.index_entry + offset))

    def pause_entries(self) -> tuple[tuple[Scene | str | None, str, str], ...]:
        developer = ((Scene.DEVELOPER, "開発者メニュー", "章を移動したり、力をすべて覚えたりして、動作を確認できます。"),) if self.dev_mode else ()
        return (*PAUSE_PRIMARY, *developer, *PAUSE_SYSTEM)

    def pause_index(self, target: Scene | str | None) -> int:
        return next(index for index, (scene, _, _) in enumerate(self.pause_entries()) if scene == target)

    def menu_key(self, scene: Scene, key: int) -> None:
        self.pause_click = None
        horizontal, vertical = DIRECTION.get(key, (0, 0))
        if vertical:
            self.selection = (self.selection + vertical) % len(self.options(scene))
            return
        if key == pygame.K_ESCAPE:
            if scene == Scene.SETTINGS:
                self.close_settings()
            elif scene == Scene.PAUSE:
                self.switch(Scene.FIELD)
            elif scene == Scene.DEVELOPER:
                self.close_developer()
            elif scene == Scene.TITLE:
                self.confirmation = "quit"
            elif scene in ADVENTURE_MENUS:
                self.switch(Scene.PAUSE, self.pause_index(scene))
            return
        if scene == Scene.SETTINGS and (horizontal or key in CONFIRM_KEYS):
            self.apply_setting(horizontal or 1, key in CONFIRM_KEYS)
        elif key in CONFIRM_KEYS:
            if scene == Scene.TITLE:
                self.title_action()
            elif scene == Scene.PAUSE:
                self.pause_action()
            elif scene == Scene.BATTLE:
                self.battle_action()
            elif scene == Scene.DEVELOPER and self.dev_mode:
                self.developer_action()
            elif scene in ADVENTURE_MENUS:
                self.adventure_action(scene)

    def title_action(self) -> None:
        self.notice = ""
        match self.selection:
            case 0:
                self.game.new_game()
                self.journal.reset()
                self.editor.reset()
                self.last_checkpoint = self.checkpoint()
                self.opening_page = 0
                self.switch(Scene.INTRO)
            case 1 | 4:
                automatic = self.selection == 4
                if not self.storage.has_save(automatic=automatic):
                    self.notice = "まだ旅の記録がありません。"
                    return
                try:
                    recovered = self.storage.load(self.game, automatic=automatic)
                except (OSError, StorageError) as error:
                    self.notice = str(error) if isinstance(error, StorageError) else "旅の記録を読み込めませんでした。"
                else:
                    self.journal.reset()
                    self.last_checkpoint = self.checkpoint()
                    if recovered:
                        self.notice = "バックアップから旅の記録を復元しました。"
            case 2:
                self.settings_parent = Scene.TITLE
                self.switch(Scene.SETTINGS)
            case 3:
                self.confirmation = "quit"

    def start_tutorial(self) -> None:
        self.tutorial_editor.code = CodeBuffer(EXAMPLE)
        self.tutorial_editor.clear_result()
        self.tutorial_elapsed = 0
        self.switch(Scene.TUTORIAL)
        self.tutorial_editor.start(load_saved=False)

    def editor_guides(self) -> tuple[GuideCard, ...]:
        scene = self.game.scene
        if scene == Scene.LEARNING and self.journal.page == Page.CODE:
            first = LESSON_BASICS.get(self.journal.lesson.id)
            return (first, *EXAM_GUIDES) if first else EXAM_GUIDES
        return SCENE_GUIDES.get(scene, ())

    def editor_guide_key(self, key: int) -> None:
        if key in (pygame.K_ESCAPE, pygame.K_F12):
            self.confirmation = ""
        elif key in (*CONFIRM_KEYS, pygame.K_RIGHT, pygame.K_d):
            if self.editor_guide_page + 1 < len(self.editor_guides()):
                self.editor_guide_page += 1
            else:
                self.confirmation = ""
        elif key in (pygame.K_LEFT, pygame.K_a):
            self.editor_guide_page = max(0, self.editor_guide_page - 1)

    def pause_action(self) -> None:
        target, _, _ = self.pause_entries()[self.selection]
        if target is None:
            self.save()
        elif target == "code_index":
            self.open_code_index()
        elif target == Scene.TITLE:
            self.confirmation = "title"
        elif target == Scene.DEVELOPER:
            self.key(pygame.K_F12)
        elif target == Scene.SHOP and (self.game.world != self.game.home or not self.game.world.near_npc(self.game.player.position)):
            self.notice = "村でミラのそばに立つと商店を利用できます。"
        else:
            if target == Scene.SETTINGS:
                self.settings_parent = Scene.PAUSE
            elif target == Scene.CODE_EDITOR:
                self.menu_editor.start()
            elif target == Scene.BUILDER:
                self.builder.open(self.game.learning.level)
            self.switch(target)

    def builder_key(self, key: int) -> None:
        builder = self.builder
        level = self.game.learning.level
        if key == pygame.K_ESCAPE:
            if builder.finish_edit():
                self.switch(Scene.PAUSE, self.pause_index(Scene.BUILDER))
        elif key == pygame.K_F4 and builder.project is not None:
            builder.editor.release_input()
            self.confirmation = "builder_guide"
        elif key in (pygame.K_F2, pygame.K_F3):
            offset = 1 if key == pygame.K_F3 else -1
            builder.select((builder.index + offset) % len(MISSIONS), level)
        elif key in (pygame.K_F7, pygame.K_F8):
            builder.preview(level, export=key == pygame.K_F8)
        elif builder.editor.active:
            if key == pygame.K_F1:
                builder.hint = builder.hint % len(MISSIONS[builder.index].hints) + 1
            elif key == pygame.K_F5:
                builder.test(level)
            elif key == pygame.K_F6:
                builder.editor.clear_result()
                if builder.persist():
                    builder.editor.message = "この制作ファイルの下書きを保存しました。"
            elif key == pygame.K_F10:
                builder.restore_history()

    def close_developer(self) -> None:
        index = self.pause_index(Scene.DEVELOPER) if self.developer_parent == Scene.PAUSE else 0
        self.switch(self.developer_parent, index)

    def developer_action(self) -> None:
        game = self.game
        match self.selection:
            case 0 | 1 | 2 | 3:
                game.prepare_developer_stage((game.home.id, *CHAPTER_AREAS)[self.selection])
                self.journal.reset()
                self.switch(Scene.FIELD)
                self.notice = f"{game.chapter}の開始地点に移動しました。"
            case 4:
                game.met_npc = True
                for topic in game.learning.topics.values():
                    topic.step = COMPLETED_STEP
                game.debug_elements = True
                self.notice = "開発者モードで全属性と構文を解放しました。"
            case 5:
                game.player.hp, game.player.mp = MAX_HP, MAX_MP
                self.notice = "HPとMPが全回復しました。"
            case 6:
                game.adventure.gold = min(10000, game.adventure.gold + 100)
                game.adventure.herbs = min(99, game.adventure.herbs + 5)
                self.notice = "所持金と薬草を追加しました。"
            case 7:
                self.close_developer()
                return
        self.last_checkpoint = None

    def adventure_action(self, scene: Scene) -> None:
        game = self.game
        if self.selection == len(self.options(scene)) - 1:
            self.switch(Scene.PAUSE, self.pause_index(scene))
        elif scene == Scene.SHOP:
            if self.selection == 2:
                game.player.hp, game.player.mp = MAX_HP, MAX_MP
                self.last_checkpoint = None
                self.notice = "休んでHPとMPが回復しました。"
            else:
                self.notice = game.adventure.buy(("herb", "charm")[self.selection])
        elif scene == Scene.INVENTORY:
            self.notice = game.use_herb() if self.selection == 0 else game.equip_charm()
        elif scene == Scene.SKILLS:
            self.notice = game.adventure.learn_skill(("focus", "guard")[self.selection], game.won_battle)
        elif scene == Scene.QUESTS:
            if self.selection == 0:
                self.notice = game.objective()
            else:
                claimed = game.adventure.side_reward
                self.notice = game.claim_side_quest()
                if not claimed and game.adventure.side_reward:
                    self.notice = ""
                    self.last_checkpoint = None
                    self.confirmation = "quest_reward"

    def apply_setting(self, offset: int, confirm: bool) -> None:
        self.notice = ""
        if self.selection == 0:
            self.change_settings(replace(self.settings, fullscreen=not self.settings.fullscreen))
        elif self.selection == 1:
            self.change_settings(replace(self.settings, resolution=(self.settings.resolution + offset) % len(RESOLUTIONS)))
        elif self.selection == 2:
            volume = max(0, min(100, self.settings.bgm_volume + 10 * offset))
            if confirm and self.settings.bgm_volume == 100:
                volume = 0
            if volume != self.settings.bgm_volume:
                self.change_settings(replace(self.settings, bgm_volume=volume))
        elif confirm:
            self.close_settings()

    def close_settings(self) -> None:
        index = self.pause_index(Scene.SETTINGS) if self.settings_parent == Scene.PAUSE else 2
        self.switch(self.settings_parent, index)

    def explanation_key(self, key: int) -> None:
        if key in (pygame.K_ESCAPE, pygame.K_F2):
            self.confirmation = ""
        elif key in DIRECTION:
            self.explanation_choice = 1 - self.explanation_choice
        elif key in (*CONFIRM_KEYS, pygame.K_1, pygame.K_2):
            detailed = key == pygame.K_2 if key in (pygame.K_1, pygame.K_2) else bool(self.explanation_choice)
            self.change_settings(replace(self.settings, detailed_explanations=detailed))
            self.confirmation = ""
