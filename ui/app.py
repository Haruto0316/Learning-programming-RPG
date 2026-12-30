"""SDL のイベントを画面ごとのゲーム操作に変換する。"""

from dataclasses import replace
from pathlib import Path

import pygame

from audio.music import Music, track_for
from builder.missions import MISSIONS
from content_revision import content_revision
from core.adventure import EQUIPMENT_SLOTS, GEAR, ITEMS
from core.game import CHAPTER_AREAS, TOWN_AREAS, MAX_STAFF_ATTACKS, Action, Game, Scene
from core.skills import SKILLS
from editor.buffer import CodeBuffer
from interpreter.evaluator import evaluate
from interpreter.worker import execute
from learning.api_source import API_SOURCES, ApiSource
from learning.battle_trials import BOSS_TRIALS, TRIALS, boss_answer_key
from learning.code_index import ATTACK_EXAMPLES, ENTRIES, PAGE_SIZE
from learning.lessons import COMPLETED_STEP, Lesson, load_lessons
from learning.progress import LEGACY_RECORD_ANSWERS
from learning.side_quests import QUESTS
from persistence.storage import RESOLUTIONS, Settings, Storage, StorageError, user_data_path
from ui.builder import Builder
from ui.code_quests import CodeQuestBoard
from ui.editor_guide import EXAM_GUIDES, LESSON_BASICS, SCENE_GUIDES, GuideCard
from ui.battle_lesson import BattleLesson, Page
from ui.lesson_preview import STEPS, PreviewStep, branch_step, preview_source
from ui.opening import EXAMPLE, STORY
from ui.spell_input import OUTPUT_AREA, PREVIEW_AREA, SpellInput
from ui.view import API_SOURCE_ROWS, API_SOURCE_WIDTH, LOGICAL_SIZE, View, editor_bounds
from world.map_data import NPC, World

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
    (Scene.INVENTORY, "アイテム一覧", "アイテムを使ったり、胴体・アクセサリー・武器の装備を選んだりできます。"),
    (Scene.SKILLS, "スキルツリー", "集めたポイントを使って、戦闘に役立つ力を覚えます。"),
    (Scene.CODE_EDITOR, "コードを書く", "戦闘に使うコードを書きます。保存すると、戦闘中にそのコードを呼び出せます。"),
    (Scene.BUILDER, "王国の復旧", "戦いのルールや保存の仕組みをコードで作り、レイナ王国の暮らしを取り戻します。"),
    ("tutorials", "チュートリアル", "最初のプログラムや章ごとの見本、以前の解答を見直せます。"),
    ("code_index", "コード図鑑", "関数の使い方、魔法の意味、コードで使う記号を調べられます。"),
)
PAUSE_SYSTEM = (
    (Scene.SETTINGS, "設定", "画面の大きさや、音楽の音量を変えます。"),
    (None, "セーブ", "今いる場所や、旅とレッスンの進み具合を保存します。"),
    (Scene.TITLE, "タイトルへ", "最初の画面に戻ります。残したい旅の記録は先にセーブしてください。"),
)
DETAIL_MENUS = (Scene.PAUSE, Scene.SHOP, Scene.QUESTS, Scene.SKILLS, Scene.INVENTORY)
MENU_DOUBLE_CLICK_MS = 450
INDEX_TABS = (pygame.K_1, pygame.K_2, pygame.K_3, pygame.K_4)
INDEX_SCENES = (Scene.TUTORIAL, Scene.FIELD, Scene.PAUSE, Scene.BATTLE, Scene.BATTLE_LESSON, Scene.CODE_EDITOR, Scene.BUILDER,
                Scene.CODE_QUEST)
VERTICAL_KEYS = (pygame.K_UP, pygame.K_DOWN, pygame.K_w, pygame.K_s)
INDEX_SCANCODES = {pygame.KSCAN_W: pygame.K_w, pygame.KSCAN_S: pygame.K_s}
SLOT_ACTIONS = {"slot_save": pygame.K_F6, "slot_load": pygame.K_F8}
NAVIGATION_SCENES = (Scene.BOSS_OFFER, Scene.TITLE, Scene.PAUSE, Scene.SETTINGS, Scene.BATTLE, Scene.DEVELOPER, *ADVENTURE_MENUS)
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
            storage = Storage(directory / "developer" if dev_mode else directory, revision=content_revision())
        self.storage = storage
        self.editor = SpellInput(self.storage)
        self.menu_editor = SpellInput(self.storage)
        self.tutorial_editor = SpellInput(self.storage)
        self.opening_page = 0
        self.tutorial_elapsed = 0
        self.tutorial_parent = Scene.FIELD
        self.review_index = 0
        self.answer_line = self.answer_column = 0
        self.preview_enemy = "water"
        self.preview_lesson = None
        self.preview_step = 0
        self.preview_result = None
        self.preview_parent = ""
        self.editor_guide_page = 0
        self.builder = Builder(self.storage)
        self.code_quests = CodeQuestBoard(self.storage)
        lesson_dir = PROJECT / "data" / "lessons"
        lessons = tuple(lesson for file in ("prologue.json", "chapter2.json", "chapter3.json", "chapter4.json", "chapter5.json",
                                                       "chapter6.json", "chapter7.json", "chapter8.json", "chapter9.json", "final.json")
                        for lesson in load_lessons(lesson_dir / file))
        self.battle_lesson = BattleLesson(lessons, self.storage)
        pygame.key.stop_text_input()
        maps = PROJECT / "data" / "maps"
        self.game = Game(World.load(maps / "village.json"),
                         tuple(World.load(maps / f"{name}.json") for name in (*CHAPTER_AREAS, *TOWN_AREAS)))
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
        self.inventory_page = ""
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
        self.index_attack = False
        self.api_source: ApiSource | None = None
        self.api_line = self.api_column = 0
        self.menu_click: tuple[int, int] | None = None
        self.dialogue_page = 0
        self.last_checkpoint = self.checkpoint()

    @property
    def active_editor(self) -> SpellInput:
        if self.game.scene == Scene.TUTORIAL:
            return self.tutorial_editor
        if self.game.scene == Scene.BATTLE_LESSON:
            return self.battle_lesson.editor
        if self.game.scene == Scene.CODE_EDITOR:
            return self.menu_editor
        if self.game.scene == Scene.BUILDER:
            return self.builder.editor
        if self.game.scene == Scene.CODE_QUEST:
            return self.code_quests.editor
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
                self.menu_click = None
                self.active_editor.composition = ""
                self.active_editor.release_input()
            elif event.type == pygame.MOUSEWHEEL and event.y and self.confirmation in ("code_index", "api_source"):
                if self.confirmation == "api_source":
                    self.scroll_api_source(rows=-event.y * 3)
                else:
                    self.code_index_key(pygame.K_UP if event.y > 0 else pygame.K_DOWN)
            elif self.active_editor.active and not self.confirmation:
                self.editor_event(event)
            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                self.navigation_key = None
                self.click(self.logical_point(event.pos))
            elif event.type in (pygame.KEYUP, pygame.KEYDOWN):
                key = event.key
                if self.confirmation in ("code_index", "tutorials", "answers") and (key == pygame.K_UNKNOWN or key > 127):
                    key = INDEX_SCANCODES.get(getattr(event, "scancode", None), key)
                if event.type == pygame.KEYUP:
                    if key == self.moving_key:
                        self.moving_key = None
                    if key == self.navigation_key:
                        self.navigation_key = None
                    continue
                repeat_keys = DIRECTION if self.game.scene == Scene.SKILLS else VERTICAL_KEYS
                context = self.selection_context() if key in repeat_keys else None
                if context is not None:
                    if key == self.navigation_key and context == self.navigation_context:
                        continue
                    self.navigation_key = key
                    self.navigation_ms = NAVIGATION_DELAY
                    self.navigation_context = context
                self.key(key)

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
        if self.game.scene == Scene.BATTLE_LESSON and not self.confirmation:
            self.battle_lesson.update_time(self.game, elapsed_ms)
        self.autosave()
        audio_scene = Scene.BATTLE if self.game.scene in (Scene.BATTLE_LESSON, Scene.BOSS_OFFER) else self.game.scene
        won = self.game.result_won if audio_scene == Scene.RESULT else self.game.won_battle
        self.music.update(track_for(audio_scene, self.settings_parent, won, self.game.world.theme), elapsed_ms)
        logical = self.view.draw(self)
        window = pygame.display.get_surface()
        viewport = self.viewport()
        if self.active_editor.active:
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
        if self.confirmation in ("tutorials", "answers"):
            return (self.confirmation,)
        if self.confirmation or self.active_editor.active:
            return None
        scene = self.game.scene
        if scene in NAVIGATION_SCENES:
            return (scene,)
        if scene == Scene.BATTLE_LESSON and self.battle_lesson.page == Page.QUESTION:
            return (scene, self.battle_lesson.page)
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
        if key == pygame.K_ESCAPE and editor.preview and self.game.scene in (Scene.BATTLE, Scene.CODE_EDITOR):
            editor.preview = False
            editor.release_input()
        elif (key == pygame.K_F7 and modifiers & pygame.KMOD_SHIFT and self.game.scene == Scene.BUILDER
                and self.builder.complete and self.game.finished and not editor.composition):
            self.open_restoration_ending()
        elif key == pygame.K_F12 and not editor.composition and self.editor_guides():
            editor.release_input()
            self.editor_guide_page = 0
            self.confirmation = "editor_guide"
        elif self.game.scene == Scene.TUTORIAL and key in (pygame.K_ESCAPE, pygame.K_F5, pygame.K_F8, pygame.K_F10):
            if key == pygame.K_ESCAPE or (key == pygame.K_F10 and editor.last_run_source is not None and editor.error is None):
                editor.close()
                parent = self.tutorial_parent
                self.switch(parent, self.pause_index("tutorials") if parent == Scene.PAUSE else 0)
            elif not editor.composition and key == pygame.K_F8:
                editor.code = CodeBuffer(EXAMPLE)
                editor.clear_result()
            elif not editor.composition and key == pygame.K_F5:
                result = execute(editor.code.text, 2, elements=())
                editor.show_result(result)
                self.tutorial_elapsed = 0
                if result.error is None:
                    editor.message = ("書いた順に、下の出力結果に表示されました。" if result.output
                                      else "print() で文字や計算の答えを出せます。")
        elif key == pygame.K_F4 and not editor.composition and self.game.scene == Scene.BATTLE_LESSON:
            self.open_lesson_preview(self.battle_lesson.lesson)
        elif key == pygame.K_F3 and not editor.composition and self.game.scene in (Scene.BATTLE, Scene.BATTLE_LESSON, Scene.CODE_EDITOR):
            self.open_review("answers")
        elif key == pygame.K_F1 and not editor.composition and self.game.scene == Scene.BATTLE and self.game.battle.trial:
            if self.game.battle.hint_available:
                self.game.battle.show_hint = not self.game.battle.show_hint
        elif key == pygame.K_F11 and not editor.composition and self.game.scene in INDEX_SCENES:
            self.open_code_index()
        elif self.game.scene == Scene.CODE_QUEST and key in (
            pygame.K_ESCAPE, pygame.K_F1, pygame.K_F2, pygame.K_F3, pygame.K_F5, pygame.K_F6, pygame.K_F7, pygame.K_F8,
        ):
            if key == pygame.K_ESCAPE:
                editor.close()
                self.switch(Scene.FIELD)
            elif not editor.composition:
                board = self.code_quests
                if key == pygame.K_F1:
                    board.hint = not board.hint
                elif key == pygame.K_F5:
                    if board.submit(self.game):
                        editor.close()
                        self.switch(Scene.FIELD)
                        done = board.cleared(self.game)
                        self.notice = ("街の依頼をすべて達成！ スキルポイント +1" if done == len(board.tasks) else
                                       f"依頼 {done} 達成！ スキルポイント +1　次の依頼はもう一度話しかけよう。")
                elif key in (pygame.K_F2, pygame.K_F3):
                    board.select(self.game, board.index + (-1 if key == pygame.K_F2 else 1))
        elif self.game.scene == Scene.BUILDER and key in (
            pygame.K_ESCAPE, pygame.K_F1, pygame.K_F2, pygame.K_F3, pygame.K_F4, pygame.K_F5,
            pygame.K_F6, pygame.K_F7, pygame.K_F8, pygame.K_F10,
        ):
            if not editor.composition or key == pygame.K_ESCAPE:
                self.builder_key(key)
        elif self.game.scene in (Scene.BATTLE, Scene.CODE_EDITOR) and key in SLOT_ACTIONS.values():
            if not editor.composition:
                has_content = editor.code.text.strip() if key == pygame.K_F6 else editor.saved is not None
                if has_content:
                    editor.release_input()
                    pygame.key.stop_text_input()
                    self.confirmation = "slot_save" if key == pygame.K_F6 else "slot_load"
                else:
                    editor.shortcut(key, self.game)
        elif self.game.scene == Scene.CODE_EDITOR and key == pygame.K_ESCAPE:
            editor.close()
            self.switch(Scene.PAUSE, self.pause_index(Scene.CODE_EDITOR))
        elif self.game.scene == Scene.BATTLE and key == pygame.K_F4 and not editor.composition:
            self.open_matchups()
        elif self.game.scene == Scene.BATTLE_LESSON and key in (
            pygame.K_ESCAPE, pygame.K_F1, pygame.K_F2, pygame.K_F5, pygame.K_F6, pygame.K_F7, pygame.K_F8,
        ):
            if key == pygame.K_ESCAPE:
                self.retreat_from_lesson()
            elif not editor.composition:
                self.editor_shortcut(key)
        else:
            battle = self.game.battle
            was_trial = battle and battle.at_gate
            before = battle.mistakes if battle else 0
            editor.key(key, modifiers, self.game)
            if was_trial and not battle.at_gate:
                self.selection = 0
            if battle and battle.at_gate and key == pygame.K_F5:
                self.selection = 0
                if before < 2 and battle.mistakes == 2:
                    editor.release_input()
                    pygame.key.stop_text_input()
                    self.confirmation = "trial_hint"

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
            if bounds.collidepoint(point):
                self.view.scroll_code(editor.code, bounds, -event.y * 3)
            elif editor.preview and PREVIEW_AREA.collidepoint(point):
                editor.scroll_preview(-event.y * 3)
            elif not editor.preview and OUTPUT_AREA.collidepoint(point):
                editor.scroll_output(-event.y * 3)
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            point = self.logical_point(event.pos)
            if bounds.collidepoint(point):
                editor.preview = False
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
        if self.game.scene == Scene.BATTLE_LESSON:
            if key == pygame.K_F1:
                self.battle_lesson.hint(self.game)
            elif key == pygame.K_F2:
                self.battle_lesson.hint(self.game, -1)
            elif key == pygame.K_F5:
                self.battle_lesson.submit(self.game)
        else:
            self.editor.shortcut(key, self.game)

    def retreat_from_lesson(self) -> None:
        self.battle_lesson.editor.close()
        self.game.leave_battle_lesson()
        self.switch(Scene.FIELD)

    def battle_lesson_key(self, key: int) -> None:
        lesson = self.battle_lesson
        if key == pygame.K_ESCAPE:
            self.retreat_from_lesson()
            return
        if lesson.page == Page.SUCCESS:
            if key in CONFIRM_KEYS:
                if self.game.battle is None:
                    self.retreat_from_lesson()
                else:
                    self.switch(Scene.BATTLE)
            return
        _, vertical = DIRECTION.get(key, (0, 0))
        if lesson.page == Page.QUESTION and vertical:
            step = self.game.learning.topics[lesson.lesson.id].step
            lesson.choice = (lesson.choice + vertical) % len(lesson.lesson.questions[step - 1].options)
        elif key == pygame.K_F1:
            lesson.hint(self.game)
        elif key in CONFIRM_KEYS or (key == pygame.K_F5 and lesson.page == Page.SAMPLE):
            lesson.advance(self.game)

    def switch(self, scene: Scene, selection: int = 0) -> None:
        if scene == Scene.INVENTORY and self.game.scene != Scene.INVENTORY:
            self.inventory_page = ""
        self.game.scene = scene
        self.navigation_key = None
        self.menu_click = None
        self.selection = selection
        self.notice = ""
        self.moving_key = None

    def move(self, key: int) -> None:
        self.notice = ""
        self.game.move(*DIRECTION[key])
        if self.game.field_message:
            self.notice = self.game.field_message
        if self.game.scene in (Scene.BATTLE, Scene.BATTLE_LESSON, Scene.BOSS_OFFER):
            self.selection = 0
            self.moving_key = None
            self.editor.reset()
            if self.game.scene == Scene.BATTLE_LESSON:
                self.battle_lesson.start(self.game)

    def checkpoint(self) -> tuple:
        game = self.game
        steps = tuple(topic.step for topic in game.learning.topics.values())
        return game.world.id, game.won_battle, steps, game.adventure.to_json(), dict(game.learning.answers)

    def autosave(self) -> None:
        if self.game.scene not in (Scene.FIELD, Scene.CODE_QUEST) or self.confirmation:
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
        if self.confirmation == "trial_hint":
            if key in (*CONFIRM_KEYS, pygame.K_ESCAPE):
                self.game.battle.show_hint = key != pygame.K_ESCAPE
                self.dismiss_editor_overlay()
            return
        if self.confirmation == "restoration_ending":
            if key in (*CONFIRM_KEYS, pygame.K_ESCAPE, pygame.K_F7):
                self.dismiss_editor_overlay()
            return
        if self.confirmation == "editor_guide":
            self.editor_guide_key(key)
            return
        if self.confirmation == "explanations":
            self.explanation_key(key)
            return
        if self.confirmation == "code_index":
            self.code_index_key(key)
            return
        if self.confirmation == "api_source":
            if key in (pygame.K_ESCAPE, pygame.K_F6, pygame.K_F11):
                self.confirmation = "code_index"
            else:
                rows = {pygame.K_UP: -1, pygame.K_DOWN: 1, pygame.K_PAGEUP: -API_SOURCE_ROWS,
                        pygame.K_PAGEDOWN: API_SOURCE_ROWS}.get(key, 0)
                columns = {pygame.K_LEFT: -8, pygame.K_RIGHT: 8}.get(key, 0)
                self.scroll_api_source(rows=rows, columns=columns)
            return
        if self.confirmation in ("tutorials", "answers", "lesson_preview"):
            self.review_key(key)
            return
        if self.confirmation in SLOT_ACTIONS:
            if key in CONFIRM_KEYS:
                self.active_editor.shortcut(SLOT_ACTIONS[self.confirmation], self.game)
            elif key != pygame.K_ESCAPE:
                return
            self.dismiss_editor_overlay()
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
        elif key == pygame.K_F3 and scene in (Scene.BATTLE, Scene.BATTLE_LESSON, Scene.CODE_EDITOR):
            self.open_review("answers")
        elif scene == Scene.BATTLE_LESSON and (
            key == pygame.K_F4 or (key == pygame.K_F2 and self.battle_lesson.page == Page.SAMPLE)
        ):
            self.open_lesson_preview(self.battle_lesson.lesson)
        elif scene == Scene.BATTLE_LESSON:
            self.battle_lesson_key(key)
        elif scene == Scene.BUILDER:
            self.builder_key(key)
        elif scene == Scene.CODE_QUEST:
            if key == pygame.K_ESCAPE:
                self.switch(Scene.FIELD)
            elif key in (pygame.K_1, pygame.K_2, pygame.K_3):
                self.code_quests.answer_practice(self.game, key - pygame.K_1)
        elif scene == Scene.BATTLE and key == pygame.K_F4:
            self.open_matchups()
        elif scene == Scene.BATTLE and key == pygame.K_h and not self.game.battle.at_gate:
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
                    self.interact_npc()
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
                if self.game.scene == Scene.CODE_QUEST:
                    self.switch(Scene.CODE_QUEST)
                    self.code_quests.open(self.game)
        elif scene == Scene.RESULT:
            if key in CONFIRM_KEYS:
                self.game.leave_result()
                self.selection = 0
        else:
            self.menu_key(scene, key)

    def interact_npc(self, person: NPC | None = None) -> None:
        self.dialogue_page = 0
        self.game.talk(person)
        self.moving_key = None
        if self.game.scene == Scene.SHOP:
            self.switch(Scene.SHOP)

    def shop_items(self) -> tuple[str, ...]:
        return ("herb", "charm", *GEAR) if self.game.world.id in TOWN_AREAS else ("herb", "charm")

    def equipment_status(self, item: str) -> tuple[bool, bool]:
        adventure = self.game.adventure
        if item == "charm":
            return adventure.charm_owned, adventure.charm_equipped
        return item in adventure.gear_owned, item in adventure.gear_equipped

    def leave_adventure_menu(self, scene: Scene) -> None:
        if scene == Scene.SHOP:
            self.switch(Scene.FIELD)
        elif scene == Scene.INVENTORY and self.inventory_page:
            index = int(self.inventory_page == "equipment")
            self.inventory_page = ""
            self.switch(Scene.INVENTORY, index)
        else:
            self.switch(Scene.PAUSE, self.pause_index(scene))

    def rest_at_campfire(self) -> None:
        game = self.game
        before = game.player.hp, game.player.mp
        if not game.rest_at_campfire():
            return
        self.moving_key = None
        if before != (game.player.hp, game.player.mp):
            self.last_checkpoint = None
        self.notice = "焚火で休憩しました。HPとMPが全回復しました。"

    def battle_actions(self) -> tuple[Action | None, ...]:
        battle = self.game.battle
        if battle.at_gate:
            return (None, Action.FLEE)
        if battle.is_boss:
            return (None, Action.GUARD, Action.FLEE)
        return BATTLE_ACTIONS

    def options(self, scene: Scene) -> tuple[str, ...]:
        if scene == Scene.BOSS_OFFER:
            if self.game.can_rematch:
                return ("3回制で再挑戦", "今は通り過ぎる")
            return ("無制限　何度でも解き直す", "3回まで　勝利で特別報酬")
        if scene == Scene.TITLE:
            return ("ニューゲーム", "コンティニュー", "設定", "終了", "オートセーブから再開")
        if scene == Scene.PAUSE:
            return tuple(label for _, label, _ in self.pause_entries())
        if scene == Scene.DEVELOPER:
            infinite = "オン" if self.game.debug_infinite_mp else "オフ"
            return ("序章へ移動", "第1章へ移動", "第2章へ移動", "第3章へ移動", "全属性と構文を解放",
                    "HPとMPを全回復", "所持金と薬草を追加", "第4章へ移動", "第5章へ移動", "第6章へ移動", "第7章へ移動",
                    f"無限MP  {infinite}", "第8章へ移動", "戻る", "第9章へ移動", "最終章へ移動")
        adventure = self.game.adventure
        if scene == Scene.SHOP:
            products = tuple(f"{ITEMS[item][0]}を買う（{ITEMS[item][1]}G）" for item in self.shop_items())
            return (*products, "休む（無料）", "戻る")
        if scene == Scene.INVENTORY:
            if self.inventory_page == "items":
                return (f"薬草（{adventure.herbs}個）", "戻る")
            if self.inventory_page == "equipment":
                rows = []
                for slot, item in EQUIPMENT_SLOTS:
                    owned, equipped = self.equipment_status(item)
                    state = "装備中" if equipped else "未装備" if owned else "未所持"
                    rows.append(f"{slot}  {adventure.gear_name(item)}（{state}）")
                return (*rows, "戻る")
            return ("アイテム", "装備", "戻る")
        if scene == Scene.SKILLS:
            return tuple(skill.name for skill in SKILLS.values())
        if scene == Scene.QUESTS:
            return ("メインクエ  王国を救う旅", "サブクエ  旅支度", "サブクエ  街のコード依頼", "戻る")
        if scene == Scene.SETTINGS:
            width, height = RESOLUTIONS[self.settings.resolution]
            mode = "フルスクリーン" if self.settings.fullscreen else "ウィンドウ"
            volume = f"{self.settings.bgm_volume}%" if self.settings.bgm_volume else "オフ"
            return (f"画面モード   {mode}", f"ウィンドウサイズ   {width} × {height}", f"BGM音量   {volume}", "戻る")
        battle = self.game.battle
        if battle is not None:
            if battle.at_gate:
                return ("試練に答える", "逃げる")
            remaining = MAX_STAFF_ATTACKS - battle.staff_attacks
            outcome = self.editor.estimated(self.game)
            spells = self.editor.castable_spells(self.game, outcome) if outcome is not None else ()
            cost = (self.editor.cast_cost(self.game, outcome, spells)
                    if outcome is not None and outcome.error is None else "—")
            command = "コード問題を解く" if battle.trial else f"コードで詠唱（MP {cost}）"
            labels = {None: command, Action.ATTACK: f"杖で攻撃（残り{remaining}回）",
                      Action.GUARD: f"防御（MP +{self.game.guard_mp}）", Action.FLEE: Action.FLEE.value}
            return tuple(labels[action] for action in self.battle_actions())
        return BATTLE_OPTIONS

    def click(self, point: tuple[int, int]) -> None:
        target = self.view.hit_target(self, point)
        if self.game.scene in DETAIL_MENUS and not self.confirmation:
            previous = self.menu_click
            self.menu_click = None
            if target is not None and target.key == pygame.K_KP_ENTER:
                if target.index == self.selection:
                    self.key(target.key)
                return
            if target is not None and target.index is not None:
                now = pygame.time.get_ticks()
                self.selection = target.index
                self.notice = ""
                if previous is not None and previous[0] == target.index and now - previous[1] <= MENU_DOUBLE_CLICK_MS:
                    self.key(target.key)
                else:
                    self.menu_click = (target.index, now)
                return
        if target is None:
            return
        if self.confirmation == "code_index" and target.index is not None:
            self.index_entry = target.index
            self.index_attack = False
            return
        if self.confirmation in ("tutorials", "answers") and target.index is not None:
            self.review_index = target.index
            self.answer_line = self.answer_column = 0
            return
        if self.confirmation:
            self.key(target.key)
            return
        if self.game.scene == Scene.FIELD and target.key == pygame.K_e and target.index is not None:
            self.interact_npc(self.game.world.people[target.index])
            return

        if self.game.scene == Scene.BUILDER and target.index is not None:
            self.builder.select(target.index, self.game.learning.level)
            return
        if self.game.scene == Scene.CODE_QUEST and target.index is not None:
            self.code_quests.select(self.game, target.index)
            return
        if target.index is not None:
            if self.game.scene == Scene.BATTLE_LESSON:
                self.battle_lesson.choice = target.index
            else:
                self.selection = target.index

        if self.active_editor.active:
            self.editor_key(target.key, target.modifiers)
        else:
            self.key(target.key)

    def battle_action(self) -> None:
        action = self.battle_actions()[self.selection]
        if action is None:
            self.editor.slot %= self.game.spell_slot_count
            self.editor.start()
        elif self.game.act(action):
            if action == Action.FLEE:
                self.switch(Scene.FIELD)
                self.notice = "戦闘から逃げました。"
            elif self.game.battle.at_gate:
                self.selection = 0
                self.editor.begin_trial()

    def open_matchups(self) -> None:
        self.editor.release_input()
        self.confirmation = "matchups"

    def dismiss_editor_overlay(self) -> None:
        self.confirmation = ""
        self.navigation_key = None
        if self.active_editor.active:
            pygame.key.start_text_input()

    def open_code_index(self) -> None:
        self.active_editor.release_input()
        pygame.key.stop_text_input()
        self.moving_key = None
        self.navigation_key = None
        self.menu_click = None
        self.confirmation = "code_index"

    def code_index_key(self, key: int) -> None:
        if key == pygame.K_F6:
            entry = ENTRIES[self.index_section][self.index_entry]
            source = API_SOURCES.get(entry.name)
            if source is not None and not entry.requirement(self.game.learning.level, self.game.unlocked_elements):
                self.api_source = source
                self.api_line = self.api_column = 0
                self.navigation_key = None
                self.confirmation = "api_source"
            return
        if key == pygame.K_F4:
            if ENTRIES[self.index_section][self.index_entry].name in ATTACK_EXAMPLES:
                self.index_attack = not self.index_attack
            return
        if key in (*VERTICAL_KEYS, *INDEX_TABS, pygame.K_LEFT, pygame.K_RIGHT,
                   pygame.K_a, pygame.K_d, pygame.K_TAB, pygame.K_PAGEUP, pygame.K_PAGEDOWN):
            self.index_attack = False
        if key in (pygame.K_ESCAPE, pygame.K_F11):
            self.dismiss_editor_overlay()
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

    def scroll_api_source(self, *, rows: int = 0, columns: int = 0) -> None:
        if self.api_source is None:
            return
        lines = self.api_source.lines()
        self.api_line = max(0, min(len(lines) - API_SOURCE_ROWS, self.api_line + rows))
        if columns <= 0 or any(self.view.code_width(line[self.api_column:], 17) > API_SOURCE_WIDTH for line in lines):
            self.api_column = max(0, self.api_column + columns)

    def pause_entries(self) -> tuple[tuple[Scene | str | None, str, str], ...]:
        developer = ((Scene.DEVELOPER, "開発者メニュー", "章を移動したり、力をすべて覚えたりして、動作を確認できます。"),) if self.dev_mode else ()
        return (*PAUSE_PRIMARY, *developer, *PAUSE_SYSTEM)

    def pause_index(self, target: Scene | str | None) -> int:
        return next(index for index, (scene, _, _) in enumerate(self.pause_entries()) if scene == target)

    def menu_key(self, scene: Scene, key: int) -> None:
        self.menu_click = None
        horizontal, vertical = DIRECTION.get(key, (0, 0))
        if scene == Scene.SKILLS and (horizontal or vertical):
            positions = tuple(skill.position for skill in SKILLS.values())
            x, y = positions[self.selection]
            candidates = []
            for index, (px, py) in enumerate(positions):
                dx, dy = px - x, py - y
                forward = dx * horizontal + dy * vertical
                if forward > 0:
                    sideways = abs(dy * horizontal + dx * vertical)
                    candidates.append((sideways * 2 + forward, index))
            if candidates:
                self.selection = min(candidates)[1]
                self.notice = ""
            return
        if vertical:
            if scene in DETAIL_MENUS:
                self.notice = ""
            self.selection = (self.selection + vertical) % len(self.options(scene))
            return
        if key == pygame.K_ESCAPE:
            if scene == Scene.SETTINGS:
                self.close_settings()
            elif scene == Scene.BOSS_OFFER:
                self.game.player.position = self.game.battle.retreat_position
                self.game.leave_result()
                self.switch(Scene.FIELD)
            elif scene == Scene.PAUSE:
                self.switch(Scene.FIELD)
            elif scene == Scene.DEVELOPER:
                self.close_developer()
            elif scene == Scene.TITLE:
                self.confirmation = "quit"
            elif scene in ADVENTURE_MENUS:
                self.leave_adventure_menu(scene)
            return
        if scene == Scene.SETTINGS and (horizontal or key in CONFIRM_KEYS):
            self.apply_setting(horizontal or 1, key in CONFIRM_KEYS)
        elif key in CONFIRM_KEYS:
            if scene == Scene.TITLE:
                self.title_action()
            elif scene == Scene.PAUSE:
                self.pause_action()
            elif scene == Scene.BOSS_OFFER:
                if self.game.can_rematch and self.selection == 1:
                    self.game.leave_result()
                    self.switch(Scene.FIELD)
                else:
                    self.game.choose_boss_mode(limited=self.selection == 1 or self.game.can_rematch)
                    self.selection = 0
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
                self.battle_lesson.reset()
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
                    self.battle_lesson.reset()
                    self.last_checkpoint = self.checkpoint()
                    if recovered:
                        self.notice = "バックアップから旅の記録を復元しました。"
            case 2:
                self.settings_parent = Scene.TITLE
                self.switch(Scene.SETTINGS)
            case 3:
                self.confirmation = "quit"

    def start_tutorial(self, parent: Scene = Scene.FIELD) -> None:
        self.tutorial_parent = parent
        self.tutorial_editor.code = CodeBuffer(EXAMPLE)
        self.tutorial_editor.clear_result()
        self.tutorial_elapsed = 0
        self.switch(Scene.TUTORIAL)
        self.tutorial_editor.start(load_saved=False)

    def review_lessons(self) -> tuple[Lesson, ...]:
        game = self.game
        cleared_levels = {1} if game.won_battle else set()
        for world in game.worlds.values():
            if world.guardians:
                guardian = world.guardians[0]
                key = f"{world.id}:{guardian.trial}"
                cleared_area = game.won_battle if world == game.home else world.id in game.adventure.defeated
                if key in game.adventure.guardians_defeated or cleared_area:
                    cleared_levels.add(guardian.enemy.lesson)
        return tuple(lesson for lesson in self.battle_lesson.lessons
                     if lesson.level in cleared_levels and game.learning.topics[lesson.id].learned)

    def answer_entries(self) -> list[tuple[str, str, str]]:
        records = self.game.learning.answers
        entries = [(lesson.title, lesson.exam.prompt, records[key]) for lesson in self.battle_lesson.lessons
                   if (key := f"lesson:{lesson.id}") in records]
        for world in self.game.worlds.values():
            for guardian in world.guardians:
                key = f"{world.id}:{guardian.trial}"
                if key in records:
                    entries.append((guardian.enemy.name, TRIALS[guardian.trial].prompt, records[key]))
            for index, trial in enumerate(BOSS_TRIALS.get(world.id, ())):
                key = boss_answer_key(world.id, index)
                if key in records:
                    entries.append((f"{world.name}のBOSS {index + 1}", trial.prompt, records[key]))
            for index, task in enumerate(QUESTS.get(world.id, ())):
                key = f"side:{world.id}:{index}"
                if key in records:
                    entries.append((task.title, task.prompt, records[key]))
        entries.extend((title, "旧版の記録の問題", records[archive_key])
                       for key, title in LEGACY_RECORD_ANSWERS.items() if (archive_key := f"legacy:{key}") in records)
        return entries

    def open_review(self, section: str) -> None:
        self.active_editor.release_input()
        pygame.key.stop_text_input()
        self.navigation_key = None
        self.review_index = self.answer_line = self.answer_column = 0
        self.confirmation = section

    def open_lesson_preview(self, lesson: Lesson) -> None:
        if self.active_editor.active:
            self.active_editor.release_input()
            pygame.key.stop_text_input()
        self.preview_parent = self.confirmation
        self.confirmation = "lesson_preview"
        self.preview_lesson = lesson
        self.preview_step = 0
        self.run_lesson_preview(lesson.sample_enemy or "water")

    def run_lesson_preview(self, enemy: str) -> None:
        assert self.preview_lesson is not None
        self.preview_enemy = enemy
        self.preview_result = evaluate(preview_source(self.preview_lesson), self.preview_lesson.level, enemy)

    def lesson_preview_step(self) -> PreviewStep:
        assert self.preview_lesson is not None
        if self.preview_lesson.id == "branch":
            return branch_step(self.preview_enemy)
        return STEPS[self.preview_lesson.id][self.preview_step]

    def review_key(self, key: int) -> None:
        section = self.confirmation
        if key == pygame.K_ESCAPE:
            if section == "lesson_preview" and self.preview_parent:
                self.confirmation = self.preview_parent
            else:
                self.dismiss_editor_overlay()
            return
        if section == "lesson_preview":
            if self.preview_lesson.id == "branch":
                elements = {pygame.K_1: "water", pygame.K_2: "fire", pygame.K_3: "wind"}
                if key in elements:
                    self.run_lesson_preview(elements[key])
            else:
                last = len(STEPS[self.preview_lesson.id]) - 1
                if key in (*CONFIRM_KEYS, pygame.K_RIGHT, pygame.K_d):
                    self.preview_step = min(last, self.preview_step + 1)
                elif key in (pygame.K_LEFT, pygame.K_a):
                    self.preview_step = max(0, self.preview_step - 1)
                elif key == pygame.K_F5:
                    self.preview_step = 0
            return
        if section == "tutorials" and key == pygame.K_F3:
            self.open_review("answers")
            return
        if section == "answers" and key == pygame.K_F3:
            self.dismiss_editor_overlay()
            return
        if section == "tutorials" and key in CONFIRM_KEYS:
            if self.review_index == 0:
                self.confirmation = ""
                self.start_tutorial(Scene.PAUSE)
            else:
                lessons = self.review_lessons()
                if self.review_index <= len(lessons):
                    self.open_lesson_preview(lessons[self.review_index - 1])
            return
        entries = self.answer_entries() if section == "answers" else self.review_lessons()
        count = len(entries) + int(section == "tutorials")
        vertical = DIRECTION.get(key, (0, 0))[1]
        if vertical and count:
            self.review_index = max(0, min(count - 1, self.review_index + vertical))
            self.answer_line = self.answer_column = 0
        elif section == "answers" and entries and key in (pygame.K_PAGEUP, pygame.K_PAGEDOWN):
            lines = entries[self.review_index][2].splitlines()
            step = -12 if key == pygame.K_PAGEUP else 12
            self.answer_line = max(0, min(max(0, len(lines) - 12), self.answer_line + step))
        elif section == "answers" and entries and key in (pygame.K_a, pygame.K_d):
            lines = entries[self.review_index][2].splitlines()
            step = -24 if key == pygame.K_a else 24
            self.answer_column = max(0, min(max(0, max(map(len, lines)) - 34), self.answer_column + step))
        elif section == "answers" and entries and key in (pygame.K_LEFT, pygame.K_RIGHT):
            offset = -9 if key == pygame.K_LEFT else 9
            self.review_index = max(0, min(count - 1, self.review_index + offset))
            self.answer_line = self.answer_column = 0

    def editor_guides(self) -> tuple[GuideCard, ...]:
        scene = self.game.scene
        if scene == Scene.BATTLE_LESSON and self.battle_lesson.page == Page.CODE:
            first = LESSON_BASICS.get(self.battle_lesson.lesson.id)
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
        elif target == "tutorials":
            self.open_review("tutorials")
        elif target == Scene.TITLE:
            self.confirmation = "title"
        elif target == Scene.DEVELOPER:
            self.key(pygame.K_F12)
        else:
            if target == Scene.SETTINGS:
                self.settings_parent = Scene.PAUSE
            elif target == Scene.CODE_EDITOR:
                self.menu_editor.slot %= self.game.spell_slot_count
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
                already_complete = builder.complete
                builder.test(level)
                if self.game.finished and not already_complete and builder.complete:
                    self.open_restoration_ending()
            elif key == pygame.K_F6:
                builder.editor.clear_result()
                if builder.persist():
                    builder.editor.message = "この制作ファイルの下書きを保存しました。"
            elif key == pygame.K_F10:
                builder.restore_history()

    def open_restoration_ending(self) -> None:
        self.active_editor.release_input()
        pygame.key.stop_text_input()
        self.confirmation = "restoration_ending"

    def close_developer(self) -> None:
        index = self.pause_index(Scene.DEVELOPER) if self.developer_parent == Scene.PAUSE else 0
        self.switch(self.developer_parent, index)

    def developer_action(self) -> None:
        game = self.game
        match self.selection:
            case 0 | 1 | 2 | 3 | 7 | 8 | 9 | 10 | 12 | 14 | 15:
                stage = {12: 8, 14: 9, 15: 10}.get(self.selection, self.selection - 3 if self.selection >= 7 else self.selection)
                game.prepare_developer_stage((game.home.id, *CHAPTER_AREAS)[stage])
                self.battle_lesson.reset()
                self.switch(Scene.FIELD)
                self.notice = f"{game.chapter}の開始地点に移動しました。"
            case 4:
                game.met_npc = True
                for topic in game.learning.topics.values():
                    topic.step = COMPLETED_STEP
                game.debug_elements = True
                self.notice = "開発者モードで全属性と構文を解放しました。"
            case 5:
                game.restore_health_and_mana()
                self.notice = "HPとMPが全回復しました。"
            case 6:
                game.adventure.gold = min(10000, game.adventure.gold + 100)
                game.adventure.herbs = min(99, game.adventure.herbs + 5)
                self.notice = "所持金と薬草を追加しました。"
            case 11:
                game.debug_infinite_mp = not game.debug_infinite_mp
                self.notice = "無限MPをオンにしました。" if game.debug_infinite_mp else "無限MPをオフにしました。"
            case 13:
                self.close_developer()
                return
        self.last_checkpoint = None

    def adventure_action(self, scene: Scene) -> None:
        game = self.game
        if scene == Scene.SKILLS:
            self.notice = game.learn_skill(tuple(SKILLS)[self.selection])
        elif self.selection == len(self.options(scene)) - 1:
            self.leave_adventure_menu(scene)
        elif scene == Scene.SHOP:
            products = self.shop_items()
            if self.selection == len(products):
                game.restore_health_and_mana()
                self.last_checkpoint = None
                self.notice = "休んでHPとMPが回復しました。"
            else:
                self.notice = game.adventure.buy(products[self.selection])
        elif scene == Scene.INVENTORY:
            if not self.inventory_page:
                self.inventory_page = ("items", "equipment")[self.selection]
                self.switch(Scene.INVENTORY)
            elif self.inventory_page == "items":
                self.notice = game.use_herb()
            else:
                _, item = EQUIPMENT_SLOTS[self.selection]
                self.notice = game.equip_charm() if item == "charm" else game.adventure.equip_gear(item)
        elif scene == Scene.QUESTS and self.selection == 1:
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
