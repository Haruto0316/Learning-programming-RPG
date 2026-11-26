import pygame
import pytest

from core.game import Scene
from magic.spells import SPARK
from persistence.storage import Settings, Storage
from ui.app import App
from ui.journal import Page
from ui.view import CODE_ROW_HEIGHT, CODE_X, CODE_Y, LOGICAL_SIZE


@pytest.mark.parametrize(
    ("up", "down", "left", "right"),
    [
        (pygame.K_UP, pygame.K_DOWN, pygame.K_LEFT, pygame.K_RIGHT),
        (pygame.K_w, pygame.K_s, pygame.K_a, pygame.K_d),
    ],
    ids=["arrows", "wasd"],
)
def test_play_and_continue_through_keyboard(monkeypatch, tmp_path, up, down, left, right):
    monkeypatch.setenv("SDL_VIDEODRIVER", "dummy")
    monkeypatch.setenv("SDL_AUDIODRIVER", "dummy")
    storage = Storage(tmp_path)
    app = App(storage)

    def tap(*keys: int) -> None:
        for key in keys:
            pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=key))
            pygame.event.post(pygame.event.Event(pygame.KEYUP, key=key))
        app.frame(16)

    def type_code(text: str) -> None:
        for index, line in enumerate(text.split("\n")):
            if index:
                tap(pygame.K_RETURN)
            pygame.event.post(pygame.event.Event(pygame.TEXTINPUT, text=line))
            app.frame(16)

    enter, escape = pygame.K_RETURN, pygame.K_ESCAPE
    try:
        assert app.game.scene == Scene.TITLE
        tap(down, enter)
        assert "ありません" in app.notice
        tap(up, enter)
        assert app.game.scene == Scene.FIELD

        tap(escape, down, enter)
        assert storage.has_save()
        tap(down, enter, down, right)
        assert app.game.scene == Scene.SETTINGS
        assert storage.load_settings() == Settings(False, 2)
        tap(left)
        assert storage.load_settings() == Settings(False, 1)
        tap(right, down, right)
        assert app.settings.bgm_volume == 70
        assert storage.load_settings().bgm_volume == 70
        tap(escape, escape)

        tap(*([right] * 4), up, up, pygame.K_e)
        assert app.game.scene == Scene.DIALOGUE
        assert app.game.met_npc
        tap(enter, enter)
        assert app.game.scene == Scene.LEARNING
        tap(enter, enter)
        assert app.journal.sample_output == "実行結果  Hello / 3"
        tap(enter, pygame.K_F1)
        assert app.journal.hint_level == 1
        tap(down, enter, down, down, enter)
        assert app.journal.page == Page.CODE
        type_code("print('Fire')")
        tap(pygame.K_F5)
        assert app.game.learning.level == 1
        tap(enter, pygame.K_r, pygame.K_F1, pygame.K_F1)
        assert app.journal.hint_level == 2
        type_code('print("Light")')
        tap(pygame.K_F5, enter, down, enter, enter, down, enter, down, enter)
        assert app.game.learning.topics["intro"].reviewed
        assert app.game.learning.level == 1
        type_code('strength = 9 * 2\ncast("fire", strength)')
        tap(pygame.K_F5)
        assert app.game.learning.level == 2
        tap(enter, escape)
        assert app.game.scene == Scene.FIELD

        tap(right, *([up] * 6), *([right] * 11), down)
        assert app.game.scene == Scene.BATTLE
        tap(down, enter)
        assert app.editor.active
        type_code('print("Fire"')
        tap(pygame.K_F5)
        assert app.editor.error.kind == "SyntaxError"
        assert (app.game.battle.turn, app.game.battle.enemy_hp) == (1, 30)
        assert (app.game.player.hp, app.game.player.mp) == (36, 12)
        pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_a, mod=pygame.KMOD_CTRL))
        type_code('power = 8 + 8\ncast("fire", power)')
        tap(pygame.K_F6, pygame.K_F5)
        assert app.game.battle.enemy_hp == 14
        assert app.game.player.mp == 7
        pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_a, mod=pygame.KMOD_CTRL))
        type_code('print("別のコード")')
        tap(pygame.K_F8)
        assert app.editor.code.text == 'power = 8 + 8\ncast("fire", power)'
        tap(pygame.K_F5)
        assert app.game.scene == Scene.RESULT and app.game.won_battle
        assert not app.editor.active
        tap(enter, escape, down, enter)
        player = app.game.player
        tap(down, down, enter, enter)
        assert app.game.scene == Scene.TITLE
        pygame.quit()

        app = App(storage)
        tap(down, enter)
        assert app.game.scene == Scene.FIELD
        assert app.game.won_battle and app.game.met_npc
        assert app.game.player == player
        assert app.game.learning.level == 2
        assert app.game.learning.topics["intro"].reviewed
        assert app.game.learning.topics["intro"].hints == 3
        assert app.game.learning.topics["power"].applied
        assert app.settings == Settings(False, 2, 70)
        assert storage.load_spells()[0][0].source == 'power = 8 + 8\ncast("fire", power)'
    finally:
        pygame.quit()


@pytest.fixture
def editing_app(monkeypatch, tmp_path):
    monkeypatch.setenv("SDL_VIDEODRIVER", "dummy")
    monkeypatch.setenv("SDL_AUDIODRIVER", "dummy")
    storage = Storage(tmp_path)
    storage.save_settings(Settings(False, 0))
    app = App(storage)
    try:
        app.game.new_game()
        x, y = app.game.world.encounter
        app.game.player.position = (x, y - 1)
        app.move(pygame.K_DOWN)
        app.key(pygame.K_s)
        app.key(pygame.K_RETURN)
        yield app
    finally:
        pygame.quit()


def test_spell_unlock_is_enforced_in_battle_and_book_returns_to_draft(editing_app):
    app = editing_app
    app.editor.insert('print("Fire")')
    pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_F5))
    app.frame(0)
    assert app.editor.error.kind == "未習得"
    assert (app.game.battle.turn, app.game.battle.enemy_hp, app.game.player.mp) == (1, 30, 12)
    pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_F1))
    app.frame(0)
    assert app.game.scene == Scene.LEARNING
    assert not app.game.learning.available(app.journal.lesson, app.game.met_npc)
    pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE))
    app.frame(0)
    assert app.game.scene == Scene.BATTLE and app.editor.active
    assert app.editor.code.text == 'print("Fire")'
    app.game.met_npc = True
    app.game.learning.topics["intro"].step = 4
    pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_F5))
    app.frame(0)
    assert (app.game.battle.turn, app.game.battle.enemy_hp, app.game.player.mp) == (2, 16, 8)
    assert app.game.learning.topics["intro"].applied


def test_preview_browses_saved_source_before_loading(editing_app):
    app = editing_app
    source = "\n".join([f"# memo {i}" for i in range(8)] + ['print("Fire")'])
    app.storage.save_spell(1, source, SPARK)
    app.editor.refresh_spells()
    app.editor.insert("# 編集中")

    pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_F7))
    app.frame(0)
    assert app.editor.preview
    assert app.editor.preview_rows()[0] == ("1", "# memo 0")
    assert app.editor.code.text == "# 編集中"
    pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_PAGEDOWN))
    app.frame(0)
    assert app.editor.preview_offset == 3
    pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_F8))
    app.frame(0)
    assert not app.editor.preview
    assert app.editor.code.text == source
    pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_F7))
    app.frame(0)
    assert app.editor.preview and not app.editor.preview_rows()
    assert app.editor.code.text == source


def test_mouse_edits_selected_code_and_backspace_repeats_only_while_held(editing_app):
    app = editing_app
    app.editor.insert("power = 12\n# 日本語")
    app.frame(0)

    def point(prefix: str, row: int) -> tuple[int, int]:
        viewport = app.viewport()
        x = CODE_X + app.view.code_width(prefix)
        y = CODE_Y + row * CODE_ROW_HEIGHT + 5
        return (
            viewport.x + (x * viewport.width + LOGICAL_SIZE[0] - 1) // LOGICAL_SIZE[0],
            viewport.y + (y * viewport.height + LOGICAL_SIZE[1] - 1) // LOGICAL_SIZE[1],
        )

    first = point("power = ", 0)
    last = point("# 日", 1)
    pygame.event.post(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=first))
    pygame.event.post(pygame.event.Event(pygame.MOUSEBUTTONUP, button=1, pos=first))
    app.frame(0)
    assert app.editor.code.selection == (8, 8)

    pygame.event.post(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=first))
    pygame.event.post(pygame.event.Event(pygame.MOUSEMOTION, pos=last))
    app.frame(0)
    assert app.editor.code.selection == (8, 14)
    pygame.event.post(pygame.event.Event(pygame.MOUSEBUTTONUP, button=1, pos=last))
    pygame.event.post(pygame.event.Event(pygame.TEXTINPUT, text="30"))
    app.frame(0)
    assert app.editor.code.text == "power = 30本語"

    pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_BACKSPACE))
    app.frame(0)
    assert app.editor.code.text == "power = 3本語"
    app.frame(350)
    app.frame(135)
    assert app.editor.code.text == "power本語"
    pygame.event.post(pygame.event.Event(pygame.KEYUP, key=pygame.K_BACKSPACE))
    app.frame(350)
    assert app.editor.code.text == "power本語"
