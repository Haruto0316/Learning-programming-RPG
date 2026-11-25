"""SDL のイベントを画面ごとのゲーム操作に変換する。"""

from dataclasses import replace
from pathlib import Path

import pygame

from core.game import Action, Game, Scene
from persistence.storage import RESOLUTIONS, Settings, Storage, StorageError, user_data_path
from ui.spell_input import BUTTONS, PREVIEW_AREA, SpellInput
from ui.view import CODE_AREA, LOGICAL_SIZE, View
from world.map_data import World

PROJECT = Path(__file__).resolve().parents[1]
DIRECTION = {
    pygame.K_UP: (0, -1), pygame.K_DOWN: (0, 1),
    pygame.K_LEFT: (-1, 0), pygame.K_RIGHT: (1, 0),
    pygame.K_w: (0, -1), pygame.K_s: (0, 1),
    pygame.K_a: (-1, 0), pygame.K_d: (1, 0),
}
CONFIRM_KEYS = (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE)
BATTLE_OPTIONS = (Action.ATTACK.value, "コードで詠唱", Action.GUARD.value)


class App:
    def __init__(self, storage: Storage | None = None) -> None:
        pygame.display.init()
        pygame.font.init()
        pygame.display.set_caption("Code Grimoire ― コードの魔導書 ―")
        self.storage = storage if storage is not None else Storage(user_data_path())
        self.editor = SpellInput(self.storage)
        pygame.key.stop_text_input()
        self.game = Game(World.load(PROJECT / "data" / "maps" / "village.json"))
        self.notice = ""
        try:
            self.settings = self.storage.load_settings()
        except (OSError, StorageError):
            self.settings = Settings()
            self.notice = "設定を読み込めなかったため、標準設定を使用します。"
        try:
            self.set_display()
        except pygame.error:
            self.settings = Settings()
            self.set_display()
            self.notice = "保存されていた画面設定を適用できませんでした。"
        self.view = View(self.game.world)
        self.clock = pygame.time.Clock()
        self.running = True
        self.selection = 0
        self.moving_key: int | None = None
        self.repeat_ms = 0
        self.settings_parent = Scene.TITLE
        self.confirmation = ""

    def set_display(self) -> None:
        size = (0, 0) if self.settings.fullscreen else RESOLUTIONS[self.settings.resolution]
        flags = pygame.FULLSCREEN if self.settings.fullscreen else pygame.RESIZABLE
        pygame.display.set_mode(size, flags)

    def change_settings(self, settings: Settings) -> None:
        previous = self.settings
        self.settings = settings
        try:
            self.set_display()
        except pygame.error:
            self.settings = previous
            self.set_display()
            self.notice = "この画面設定を適用できませんでした。"
            return
        try:
            self.storage.save_settings(settings)
        except (OSError, StorageError):
            self.notice = "画面設定は適用されましたが、保存できませんでした。"

    def run(self) -> None:
        try:
            while self.running:
                self.frame(self.clock.tick(60))
        finally:
            pygame.quit()

    def frame(self, elapsed_ms: int) -> None:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                self.confirmation = "quit"
                if self.editor.active:
                    self.editor.close()
            elif event.type == pygame.WINDOWFOCUSLOST:
                self.moving_key = None
                self.editor.composition = ""
                self.editor.release_input()
            elif self.editor.active and not self.confirmation and self.game.scene == Scene.BATTLE:
                self.editor_event(event)
            elif event.type == pygame.KEYUP and event.key == self.moving_key:
                self.moving_key = None
            elif event.type == pygame.KEYDOWN:
                self.key(event.key)

        if self.game.scene == Scene.FIELD and self.moving_key is not None and not self.confirmation:
            self.repeat_ms -= elapsed_ms
            if self.repeat_ms <= 0:
                self.move(self.moving_key)
                self.repeat_ms = 115

        if self.editor.active:
            self.editor.update(elapsed_ms)
        logical = self.view.draw(self)
        window = pygame.display.get_surface()
        viewport = self.viewport()
        if self.editor.active:
            x, y = self.view.editor_caret
            pygame.key.set_text_input_rect(pygame.Rect(
                viewport.x + x * viewport.width // LOGICAL_SIZE[0],
                viewport.y + y * viewport.height // LOGICAL_SIZE[1], 1, 24,
            ))
        window.fill("#090e1d")
        frame = logical if viewport.size == LOGICAL_SIZE else pygame.transform.scale(logical, viewport.size)
        window.blit(frame, viewport.topleft)
        pygame.display.flip()

    def viewport(self) -> pygame.Rect:
        width, height = pygame.display.get_window_size()
        scale = min(width / LOGICAL_SIZE[0], height / LOGICAL_SIZE[1])
        target_width = max(1, int(LOGICAL_SIZE[0] * scale))
        target_height = max(1, int(LOGICAL_SIZE[1] * scale))
        return pygame.Rect((width - target_width) // 2, (height - target_height) // 2, target_width, target_height)

    def editor_event(self, event: pygame.event.Event) -> None:
        if event.type == pygame.KEYDOWN:
            self.editor.key(event.key, getattr(event, "mod", 0), self.game)
        elif event.type == pygame.KEYUP and event.key == pygame.K_BACKSPACE:
            self.editor.backspace_ms = None
        elif event.type == pygame.TEXTINPUT:
            self.editor.composition = ""
            self.editor.insert(event.text)
        elif event.type == pygame.TEXTEDITING:
            self.editor.composition = event.text[:48]
            if self.editor.composition:
                self.editor.release_input()
        elif not self.editor.composition:
            self.editor_pointer(event)
        if self.game.scene == Scene.RESULT:
            self.editor.close()

    def logical_point(self, position: tuple[int, int]) -> tuple[int, int]:
        viewport = self.viewport()
        return (
            (position[0] - viewport.x) * LOGICAL_SIZE[0] // viewport.width,
            (position[1] - viewport.y) * LOGICAL_SIZE[1] // viewport.height,
        )

    def editor_pointer(self, event: pygame.event.Event) -> None:
        editor = self.editor
        if event.type == pygame.MOUSEWHEEL and editor.preview:
            if PREVIEW_AREA.collidepoint(self.logical_point(pygame.mouse.get_pos())):
                editor.scroll_preview(-event.y * 3)
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            point = self.logical_point(event.pos)
            if CODE_AREA.collidepoint(point):
                editor.dragging = True
                position = self.view.code_position(editor.code, point, dragging=False)
                editor.code.seek(position, selecting=bool(pygame.key.get_mods() & pygame.KMOD_SHIFT))
                return
            for x, y, width, height, key, _ in BUTTONS:
                if pygame.Rect(x, y, width, height).collidepoint(point):
                    editor.shortcut(key, self.game)
                    break
        elif editor.dragging and (event.type == pygame.MOUSEMOTION or (
            event.type == pygame.MOUSEBUTTONUP and event.button == 1
        )):
            point = self.logical_point(event.pos)
            position = self.view.code_position(editor.code, point, dragging=True)
            editor.code.seek(position, selecting=True)
            if event.type == pygame.MOUSEBUTTONUP:
                editor.dragging = False

    def switch(self, scene: Scene, selection: int = 0) -> None:
        self.game.scene = scene
        self.selection = selection
        self.notice = ""
        self.moving_key = None

    def move(self, key: int) -> None:
        self.notice = ""
        self.game.move(*DIRECTION[key])
        if self.game.scene == Scene.BATTLE:
            self.selection = 0
            self.moving_key = None
            self.editor.reset()

    def save(self) -> None:
        try:
            self.storage.save(self.game)
            self.notice = "旅の記録を保存しました。"
        except (OSError, StorageError) as error:
            self.notice = str(error) if isinstance(error, StorageError) else "旅の記録を保存できませんでした。"

    def key(self, key: int) -> None:
        if self.confirmation:
            if key in CONFIRM_KEYS:
                if self.confirmation == "quit":
                    self.running = False
                else:
                    self.switch(Scene.TITLE)
                self.confirmation = ""
            elif key == pygame.K_ESCAPE:
                self.confirmation = ""
            return

        scene = self.game.scene
        if scene == Scene.FIELD:
            if key in DIRECTION:
                self.move(key)
                if self.game.scene == Scene.FIELD:
                    self.moving_key = key
                    self.repeat_ms = 195
            elif key in (*CONFIRM_KEYS, pygame.K_e):
                self.game.talk()
                self.moving_key = None
            elif key == pygame.K_ESCAPE:
                self.switch(Scene.PAUSE)
        elif scene == Scene.DIALOGUE:
            if key in (*CONFIRM_KEYS, pygame.K_e):
                self.game.advance_dialogue()
        elif scene == Scene.RESULT:
            if key in CONFIRM_KEYS:
                self.game.leave_result()
                self.selection = 0
        else:
            self.menu_key(scene, key)

    def options(self, scene: Scene) -> tuple[str, ...]:
        if scene == Scene.TITLE:
            return ("ニューゲーム", "コンティニュー", "設定", "終了")
        if scene == Scene.PAUSE:
            return ("旅を続ける", "セーブ", "設定", "タイトルへ")
        if scene == Scene.SETTINGS:
            width, height = RESOLUTIONS[self.settings.resolution]
            mode = "フルスクリーン" if self.settings.fullscreen else "ウィンドウ"
            return (f"画面モード   {mode}", f"ウィンドウサイズ   {width} × {height}", "戻る")
        return BATTLE_OPTIONS

    def menu_key(self, scene: Scene, key: int) -> None:
        horizontal, vertical = DIRECTION.get(key, (0, 0))
        if vertical:
            self.selection = (self.selection + vertical) % len(self.options(scene))
            return
        if key == pygame.K_ESCAPE:
            if scene == Scene.SETTINGS:
                self.switch(self.settings_parent, 2)
            elif scene == Scene.PAUSE:
                self.switch(Scene.FIELD)
            elif scene == Scene.TITLE:
                self.confirmation = "quit"
            return
        if scene == Scene.SETTINGS and (horizontal or key in CONFIRM_KEYS):
            self.apply_setting(horizontal or 1, key in CONFIRM_KEYS)
        elif key in CONFIRM_KEYS:
            if scene == Scene.TITLE:
                self.title_action()
            elif scene == Scene.PAUSE:
                self.pause_action()
            elif scene == Scene.BATTLE:
                if self.selection == 1:
                    self.editor.start()
                else:
                    self.game.act(Action.ATTACK if self.selection == 0 else Action.GUARD)

    def title_action(self) -> None:
        self.notice = ""
        match self.selection:
            case 0:
                self.game.new_game()
            case 1:
                if not self.storage.has_save():
                    self.notice = "まだ旅の記録がありません。"
                    return
                try:
                    recovered = self.storage.load(self.game)
                except (OSError, StorageError) as error:
                    self.notice = str(error) if isinstance(error, StorageError) else "旅の記録を読み込めませんでした。"
                else:
                    if recovered:
                        self.notice = "バックアップから旅の記録を復元しました。"
            case 2:
                self.settings_parent = Scene.TITLE
                self.switch(Scene.SETTINGS)
            case 3:
                self.confirmation = "quit"

    def pause_action(self) -> None:
        match self.selection:
            case 0:
                self.switch(Scene.FIELD)
            case 1:
                self.save()
            case 2:
                self.settings_parent = Scene.PAUSE
                self.switch(Scene.SETTINGS)
            case 3:
                self.confirmation = "title"

    def apply_setting(self, offset: int, confirm: bool) -> None:
        self.notice = ""
        if self.selection == 0:
            self.change_settings(replace(self.settings, fullscreen=not self.settings.fullscreen))
        elif self.selection == 1:
            self.change_settings(replace(self.settings, resolution=(self.settings.resolution + offset) % len(RESOLUTIONS)))
        elif confirm:
            self.switch(self.settings_parent, 2)
