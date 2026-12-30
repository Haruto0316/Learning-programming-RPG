from dataclasses import replace

import pygame
import pytest

from core.game import MAX_MP, Action, Scene
from learning.code_index import ENTRIES
from learning.battle_trials import TRIALS
from learning.lessons import COMPLETED_STEP, EXAM_STEP
from magic.spells import SPARK
from persistence.storage import Settings, Storage
from ui.app import NAVIGATION_DELAY, NAVIGATION_INTERVAL, PROJECT, App
from ui.battle_effects import CAST_OUTPUT_MS, PHASE_MS
from ui.battle_lesson import Page
from ui.opening import EXAMPLE, STORY, TUTORIAL_STEP_MS
from ui.spell_input import ESTIMATE_DELAY
from world.map_data import World
from ui.view import BATTLE_MENU, CODE_ROW_HEIGHT, CODE_TOP_INSET, CODE_X, CODE_Y, EXAM_CODE_AREA, LOGICAL_SIZE, editor_bounds, menu_row


def use_boss_without_trials(app):
    game = app.game
    game.home = replace(game.home, encounter=(19, 4), study=None)
    game.worlds[game.home.id] = game.home
    game.world = game.home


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
        assert app.game.scene == Scene.INTRO
        tap(escape, escape)
        assert app.game.scene == Scene.FIELD

        tap(escape, up, up, enter)
        assert storage.has_save()
        tap(up, enter, down, right)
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
        tap(enter, enter, right, down)
        assert app.game.scene == Scene.BATTLE_LESSON
        tap(enter)
        assert app.battle_lesson.sample_output == "実行結果  Hello / 3"
        tap(pygame.K_F1)
        assert app.battle_lesson.hint_level == 1
        tap(down, enter, down, down, enter)
        assert app.battle_lesson.page == Page.CODE
        type_code("print('fire')")
        tap(pygame.K_F5, enter)
        assert app.game.learning.level == 1 and app.game.scene == Scene.FIELD
        assert app.game.won_battle and app.game.battle is None
        # The campaign integration test covers the full route and shield sequence.
        original_home = app.game.home
        use_boss_without_trials(app)
        app.game.won_battle = False
        x, y = app.game.world.encounter
        app.game.player.position = (x, y - 1)
        tap(down)
        assert app.game.scene == Scene.BATTLE
        app.game.learning.topics["power"].step = 4
        app.game.player.mp = 12
        tap(down, enter)
        assert app.editor.active
        type_code('print("Fire"')
        tap(pygame.K_F5)
        assert app.editor.error.kind == "SyntaxError"
        assert (app.game.battle.turn, app.game.battle.enemy_hp) == (1, 30)
        assert (app.game.player.hp, app.game.player.mp) == (36, 12)
        pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_a, mod=pygame.KMOD_CTRL))
        type_code('power = 8 + 8\ncast("fire", power)')
        tap(pygame.K_F6, enter, pygame.K_F5)
        assert app.game.battle.enemy_hp == 14
        assert app.game.player.mp == 8
        pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_a, mod=pygame.KMOD_CTRL))
        type_code('print("別のコード")')
        tap(pygame.K_F8, enter)
        assert app.editor.code.text == 'power = 8 + 8\ncast("fire", power)'
        tap(pygame.K_F5)
        assert app.game.scene == Scene.RESULT and app.game.won_battle
        assert not app.editor.active
        app.game.home = app.game.world = original_home
        app.game.worlds[original_home.id] = original_home
        tap(enter, escape, up, up, enter)
        player = app.game.player
        tap(down, enter, enter)
        assert app.game.scene == Scene.TITLE
        pygame.quit()

        app = App(storage)
        tap(down, enter)
        assert app.game.scene == Scene.FIELD
        assert app.game.won_battle and app.game.met_npc
        assert app.game.player == player
        assert app.game.learning.level == 2
        assert app.game.learning.topics["intro"].hints == 1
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
    use_boss_without_trials(app)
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


def test_battle_effects_play_in_arena_and_editor_before_victory(editing_app, monkeypatch):
    app = editing_app
    game = app.game
    game.learning.topics["intro"].step = 4
    battle = game.battle
    app.editor.close()
    effects = []
    previews = []
    shown_output = []
    result_details = []
    monkeypatch.setattr("ui.view.draw_effect", lambda surface, kind, progress, source, target, scale:
                        effects.append((kind, scale)))
    draw_output = app.view.attack_output
    draw_modal = app.view.modal
    draw_art = app.view.combat_art

    def record_output(output, x, y, width):
        shown_output.append((output, width))
        draw_output(output, x, y, width)

    def record_modal(title, confirm, **kwargs):
        result_details.extend(kwargs.get("details", ()))
        draw_modal(title, confirm, **kwargs)

    def record_art(app, hero_x, enemy_x, floor, *, small=False):
        if small:
            previews.append(floor)
        draw_art(app, hero_x, enemy_x, floor, small=small)

    monkeypatch.setattr(app.view, "attack_output", record_output)
    monkeypatch.setattr(app.view, "modal", record_modal)
    monkeypatch.setattr(app.view, "combat_art", record_art)

    app.editor.start()
    app.frame(0)
    assert previews and not effects
    battle.is_boss = False
    battle.trials = (TRIALS["module_test"],)
    app.editor_key(pygame.K_F1, 0)
    app.frame(0)
    assert battle.show_hint and len(previews) == 2 and not effects
    battle.trials = ()
    battle.is_boss = True
    battle.show_hint = False
    app.editor.close()

    assert game.act(Action.ATTACK)
    app.frame(0)
    assert effects[-1] == ("staff", 1.0)
    app.frame(PHASE_MS["staff"])
    assert effects[-1] == ("counter", 1.0)

    app.editor.start()
    app.editor.insert('print("火よ、燃えろ！")')
    app.editor_key(pygame.K_F5, 0)
    app.frame(0)
    assert app.editor.output == "火よ、燃えろ！\n" and not shown_output
    app.editor.insert('\ncast("fire", 14)')
    app.editor_key(pygame.K_F5, 0)
    app.frame(0)
    assert app.editor.active and effects[-1] == ("fire", 0.36)
    assert shown_output[-1] == ("火よ、燃えろ！\n", 295)
    app.frame(CAST_OUTPUT_MS)
    assert game.scene == Scene.BATTLE
    assert len(shown_output) == 1 and previews[-1] == previews[0]

    pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_F5))
    app.frame(0)
    assert game.scene == Scene.RESULT and not app.editor.active
    assert battle.effects == ("fire", "defeat")
    assert effects[-1] == ("fire", 1.0)
    assert shown_output[-1] == ("火よ、燃えろ！\n", 376)
    app.frame(PHASE_MS["fire"])
    assert effects[-1] == ("defeat", 1.0) and not app.view.click_targets
    app.frame(PHASE_MS["defeat"])
    assert any(target.key == pygame.K_RETURN for target in app.view.click_targets)
    assert "print() の出力" in result_details and "火よ、燃えろ！" in result_details


def test_spell_unlock_is_enforced_in_battle(editing_app):
    app = editing_app
    app.editor.insert('cast("fire", 14)')
    pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_F5))
    app.frame(0)
    assert app.editor.error.kind == "未習得"
    assert (app.game.battle.turn, app.game.battle.enemy_hp, app.game.player.mp) == (1, 30, MAX_MP)
    app.game.met_npc = True
    app.game.learning.topics["intro"].step = 4
    pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_F5))
    app.frame(0)
    assert (app.game.battle.turn, app.game.battle.enemy_hp, app.game.player.mp) == (2, 16, MAX_MP - 3)
    assert app.game.learning.topics["intro"].applied


def enter_training(app, lesson_id, step=0):
    app.editor.close()
    game = app.game
    if lesson_id == "intro":
        game.home = World.load(PROJECT / "data" / "maps" / "village.json")
        game.worlds[game.home.id] = game.home
        game.new_game()
    else:
        game.prepare_developer_stage("memory-vault" if lesson_id == "combinations" else "frost")
        game.learning.topics[lesson_id].step = 0
    game.learning.topics[lesson_id].step = step
    x, y = game.study_position if lesson_id == "intro" else game.training_guardian.position
    game.player.position = (x, y - 1)
    app.move(pygame.K_DOWN)
    assert game.scene == Scene.BATTLE_LESSON


def test_chapter_eight_hint_fits_above_the_active_editor(editing_app, monkeypatch):
    app = editing_app
    enter_training(app, "combinations", EXAM_STEP)
    assert editor_bounds(app) == EXAM_CODE_AREA
    examples = []
    question_context = app.view.question_context

    def track_example(source, top, height, title, *, line_height):
        examples.append((source, top, height, line_height))
        question_context(source, top, height, title, line_height=line_height)

    monkeypatch.setattr(app.view, "question_context", track_example)
    app.editor_key(pygame.K_F1, 0)
    app.frame(0)

    [(source, top, height, row_height)] = examples
    assert len(source.splitlines()) == 5
    assert "spell_math.double(" in source
    assert 7 + len(source.splitlines()) * row_height < height
    assert top + height < editor_bounds(app).top
    assert editor_bounds(app).bottom == EXAM_CODE_AREA.bottom
    assert app.active_editor.active


def test_practical_exam_shows_incorrect_and_partial_output(editing_app):
    app = editing_app
    enter_training(app, "intro", EXAM_STEP)
    editor = app.battle_lesson.editor
    editor.insert('print("Fire")')
    app.frame(0)

    viewport = app.viewport()
    x = CODE_X + app.view.code_width('print("')
    y = EXAM_CODE_AREA.top + CODE_TOP_INSET + 5
    point = (
        viewport.x + (x * viewport.width + LOGICAL_SIZE[0] - 1) // LOGICAL_SIZE[0],
        viewport.y + (y * viewport.height + LOGICAL_SIZE[1] - 1) // LOGICAL_SIZE[1],
    )
    pygame.event.post(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=point))
    pygame.event.post(pygame.event.Event(pygame.MOUSEBUTTONUP, button=1, pos=point))
    pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_F5))
    app.frame(0)
    assert editor.code.caret == len('print("')
    assert editor.output == "Fire\n"
    assert "大文字と小文字" in editor.message
    assert editor.error is None
    assert app.battle_lesson.page == Page.CODE and app.game.learning.level == 0

    editor.code.anchor, editor.code.caret = 0, len(editor.code.text)
    editor.insert('print("fire")\nprint(missing)')
    pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_F5))
    app.frame(0)
    assert editor.output == "fire\n"
    assert editor.error.kind == "NameError" and editor.error.line == 2
    assert "定義されていない名前" in editor.error.message
    assert app.battle_lesson.page == Page.CODE and app.game.learning.level == 0


def test_mouse_clicks_battle_actions_at_scaled_resolution(editing_app):
    app = editing_app
    app.editor.close()
    app.frame(0)
    retreat = app.game.battle.retreat_position

    def click(selection: int) -> None:
        x, y = menu_row(*BATTLE_MENU, selection).center
        viewport = app.viewport()
        position = (
            viewport.x + x * viewport.width // LOGICAL_SIZE[0],
            viewport.y + y * viewport.height // LOGICAL_SIZE[1],
        )
        pygame.event.post(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=position))
        app.frame(0)

    click(2)
    assert app.game.player.hp == 34
    click(0)
    assert app.game.battle.enemy_hp == 25
    click(1)
    assert app.editor.active
    app.editor.close()
    app.frame(0)
    click(3)
    assert app.game.scene == Scene.FIELD and app.game.battle is None
    assert app.game.player.position == retreat
    assert (app.game.player.hp, app.game.player.mp) == (28, MAX_MP)
    app.storage.save(app.game)
    app.move(pygame.K_DOWN)
    assert app.game.scene == Scene.BATTLE
    assert app.game.battle.enemy_hp == 30 and app.game.battle.turn == 1


def test_mouse_can_play_from_title_through_learning_and_save(editing_app):
    app = editing_app
    app.editor.close()
    app.switch(Scene.TITLE)
    app.frame(0)

    def click(key: int = pygame.K_RETURN, index: int | None = None) -> None:
        target = next(item for item in app.view.click_targets if item.key == key and item.index == index)
        x, y = target.rect.center
        viewport = app.viewport()
        point = (viewport.x + x * viewport.width // LOGICAL_SIZE[0],
                 viewport.y + y * viewport.height // LOGICAL_SIZE[1])
        clicks = 2 if app.game.scene == Scene.PAUSE and index is not None else 1
        for _ in range(clicks):
            pygame.event.post(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=point))
            app.frame(0)

    click(index=2)
    assert app.game.scene == Scene.SETTINGS
    click(pygame.K_LEFT, 2)
    click(pygame.K_RIGHT, 1)
    assert (app.settings.bgm_volume, app.settings.resolution) == (50, 1)
    click(index=3)
    click(index=0)
    assert app.game.scene == Scene.INTRO
    click(pygame.K_ESCAPE)
    click(pygame.K_ESCAPE)
    click(pygame.K_ESCAPE)
    assert app.game.scene == Scene.PAUSE
    click(index=app.pause_index(None))
    assert app.storage.has_save()
    click(index=0)
    x, y = app.game.world.npc.position
    app.game.player.position = (x, y + 1)
    app.frame(0)
    click(pygame.K_e)
    assert app.game.scene == Scene.DIALOGUE
    for _ in range(2):
        x, y = app.view.click_targets[0].rect.topleft
        viewport = app.viewport()
        point = (viewport.x + (x + 60) * viewport.width // LOGICAL_SIZE[0],
                 viewport.y + (y + 60) * viewport.height // LOGICAL_SIZE[1])
        pygame.event.post(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=point))
        app.frame(0)
    assert app.game.scene == Scene.FIELD
    enter_training(app, "intro")
    app.frame(0)
    assert app.battle_lesson.page == Page.SAMPLE
    click(pygame.K_F5)
    click(pygame.K_F1)
    assert app.battle_lesson.hint_level == 1
    click(index=1)
    click(index=2)
    assert app.battle_lesson.page == Page.CODE
    app.battle_lesson.editor.insert('print("fire")')
    click(pygame.K_F5)
    assert app.battle_lesson.page == Page.SUCCESS
    click(pygame.K_ESCAPE)
    assert app.game.scene == Scene.FIELD
    click(pygame.K_ESCAPE)
    click(index=app.pause_index(Scene.TITLE))
    assert app.confirmation == "title"
    click(pygame.K_ESCAPE)
    assert app.game.scene == Scene.PAUSE
    click(index=app.pause_index(Scene.TITLE))
    click()
    assert app.game.scene == Scene.TITLE
    click(index=1)
    assert app.game.scene == Scene.FIELD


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
    assert app.confirmation == "slot_load" and app.editor.preview
    app.key(pygame.K_RETURN)
    assert not app.editor.preview
    assert app.editor.code.text == source
    pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_F7))
    app.frame(0)
    assert app.editor.preview and not app.editor.preview_rows()
    assert app.editor.code.text == source
    previous = next(target for target in app.view.click_targets if target.key == pygame.K_F7 and target.modifiers)
    app.click(previous.rect.center)
    assert app.editor.slot == 1 and app.editor.preview_offset == 0
    pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RIGHT))
    app.frame(0)
    assert app.editor.slot == 2 and app.editor.preview_offset == 0
    pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_LEFT))
    app.frame(0)
    assert app.editor.slot == 1
    for slot in (0, app.game.spell_slot_count - 1):
        app.editor_key(pygame.K_F7, pygame.KMOD_SHIFT)
        assert app.editor.slot == slot
    assert app.editor.code.text == source
    slot = app.editor.slot
    app.editor_key(pygame.K_ESCAPE, 0)
    app.editor.code.seek(0)
    app.editor_key(pygame.K_RIGHT, 0)
    assert not app.editor.preview and app.editor.active
    assert app.editor.slot == slot and app.editor.code.caret == 1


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


@pytest.mark.parametrize("scene", (Scene.BATTLE, Scene.BATTLE_LESSON, Scene.CODE_EDITOR, Scene.BUILDER))
def test_mouse_wheel_scrolls_code_without_moving_caret(editing_app, monkeypatch, scene):
    app = editing_app
    if scene == Scene.BATTLE_LESSON:
        enter_training(app, "intro", EXAM_STEP)
    elif scene == Scene.CODE_EDITOR:
        app.menu_editor.start(load_saved=False)
    elif scene == Scene.BUILDER:
        app.builder.open(1)
    app.switch(scene)
    editor = app.active_editor
    editor.code.seek(0)
    editor.code.seek(len(editor.code.text), selecting=True)
    editor.insert("\n".join(f"# line {index}" for index in range(24)))
    editor.code.seek(0)
    app.frame(0)
    viewport = app.viewport()
    x, y = editor_bounds(app).center
    point = (viewport.x + x * viewport.width // LOGICAL_SIZE[0], viewport.y + y * viewport.height // LOGICAL_SIZE[1])
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: point)

    for wheel, row in ((-2, 6), (1, 3)):
        pygame.event.post(pygame.event.Event(pygame.MOUSEWHEEL, y=wheel))
        app.frame(0)
        assert app.view.editor_row == row
        assert editor.code.selection == (0, 0)
    app.frame(0)
    assert app.view.editor_row == 3
    app.editor_key(pygame.K_RIGHT, 0)
    app.frame(0)
    assert app.view.editor_row == 0 and editor.code.caret == 1


@pytest.mark.parametrize("exam", (False, True))
@pytest.mark.parametrize(("key", "start", "first", "last"), (
    (pygame.K_LEFT, 12, 11, 9),
    (pygame.K_RIGHT, 12, 13, 15),
    (pygame.K_UP, 17, 12, 2),
    (pygame.K_DOWN, 12, 17, 27),
))
def test_held_arrows_move_caret_in_both_editors(editing_app, exam, key, start, first, last):
    app = editing_app
    if exam:
        enter_training(app, "intro", EXAM_STEP)
    editor = app.active_editor
    source = "\n".join(["0123"] * 6)
    editor.insert(source)
    editor.code.seek(start)
    app.frame(0)

    pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=key))
    app.frame(0)
    assert editor.code.selection == (first, first)
    app.frame(349)
    assert editor.code.selection == (first, first)
    app.frame(46)
    assert editor.code.selection == (last, last)

    pygame.event.post(pygame.event.Event(pygame.KEYUP, key=key))
    app.frame(350)
    assert editor.code.selection == (last, last)
    assert editor.code.text == source


def test_held_arrow_extends_selection_and_stops_on_focus_loss(editing_app):
    app = editing_app
    editor = app.editor
    editor.insert("0123456789")
    app.frame(0)
    pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_LEFT, mod=pygame.KMOD_LSHIFT))
    app.frame(0)
    app.frame(350)
    assert editor.code.selection == (8, 10)

    pygame.event.post(pygame.event.Event(pygame.KEYUP, key=pygame.K_LSHIFT, mod=0))
    app.frame(45)
    assert editor.code.selection == (8, 8)
    app.frame(45)
    assert editor.code.selection == (7, 7)

    pygame.event.post(pygame.event.Event(pygame.WINDOWFOCUSLOST))
    app.frame(350)
    assert editor.code.selection == (7, 7)


def test_menu_and_battle_share_draft_slots_and_reset_only_the_editor(editing_app):
    app = editing_app
    app.editor.close()
    assert app.game.act(Action.FLEE)
    app.key(pygame.K_ESCAPE)
    assert app.options(Scene.PAUSE)[-3:] == ("設定", "セーブ", "タイトルへ")
    app.selection = app.pause_index(Scene.CODE_EDITOR)
    app.key(pygame.K_RETURN)
    assert app.game.scene == Scene.CODE_EDITOR and app.menu_editor.active
    source = 'cast("fire",'
    app.menu_editor.insert(source)
    app.frame(0)

    def click(key: int) -> None:
        point = next(target.rect.center for target in app.view.click_targets if target.key == key)
        app.click(point)
        app.frame(0)

    click(pygame.K_F6)
    assert app.confirmation == "slot_save" and not app.storage.load_spells()[0]
    click(pygame.K_ESCAPE)
    assert app.menu_editor.code.text == source and not app.storage.load_spells()[0]
    click(pygame.K_F6)
    click(pygame.K_RETURN)
    assert app.storage.load_spells()[0][0].source == source
    click(pygame.K_F9)
    assert not app.menu_editor.code.text
    app.editor_key(pygame.K_z, pygame.KMOD_CTRL)
    assert app.menu_editor.code.text == source
    click(pygame.K_ESCAPE)
    app.key(pygame.K_ESCAPE)
    x, y = app.game.world.encounter
    app.game.player.position = (x, y - 1)
    app.move(pygame.K_DOWN)
    app.key(pygame.K_s)
    app.key(pygame.K_RETURN)
    app.frame(0)
    click(pygame.K_F8)
    assert not app.editor.code.text
    click(pygame.K_ESCAPE)
    assert not app.editor.code.text
    click(pygame.K_F8)
    click(pygame.K_RETURN)
    assert app.editor.code.text == source
    app.editor.insert(" 12")
    click(pygame.K_F6)
    assert app.storage.load_spells()[0][0].source == source
    click(pygame.K_RETURN)
    first, previous = app.storage.load_spells()[0]
    assert (first.source, previous.source) == (source + " 12", source)
    assert app.game.battle.turn == 1 and app.game.player.mp == MAX_MP
    click(pygame.K_F9)
    assert not app.editor.code.text
    click(pygame.K_F8)
    click(pygame.K_RETURN)
    assert app.editor.code.text == first.source


def test_battle_herb_and_matchup_click_targets(editing_app):
    app = editing_app
    game = app.game
    app.editor.close()
    app.frame(0)

    def click(key: int) -> None:
        point = next(target.rect.center for target in app.view.click_targets if target.key == key)
        app.click(point)
        app.frame(0)

    click(pygame.K_h)
    assert (game.adventure.herbs, game.battle.turn) == (1, 1)
    game.player.hp = 15
    click(pygame.K_F4)
    assert app.confirmation == "matchups" and game.battle.turn == 1
    click(pygame.K_ESCAPE)
    click(pygame.K_h)
    assert (game.player.hp, game.adventure.herbs, game.battle.turn) == (27, 0, 2)
    click(pygame.K_h)
    assert (game.player.hp, game.battle.turn) == (27, 2)
    app.editor.start()
    app.editor.insert('print("fire")')
    app.frame(0)
    click(pygame.K_F4)
    click(pygame.K_ESCAPE)
    assert app.editor.active and app.editor.code.text == 'print("fire")'
    assert game.battle.turn == 2


def test_pause_menu_requires_two_quick_clicks_on_the_same_row(editing_app, monkeypatch):
    app = editing_app
    app.editor.close()
    assert app.game.act(Action.FLEE)
    app.switch(Scene.PAUSE)
    app.frame(0)
    now = 0
    monkeypatch.setattr(pygame.time, "get_ticks", lambda: now)
    save_index = app.pause_index(None)
    settings_index = app.pause_index(Scene.SETTINGS)
    save = next(target.rect.center for target in app.view.click_targets if target.index == save_index)
    settings = next(target.rect.center for target in app.view.click_targets if target.index == settings_index)
    app.click(settings)
    now = 100
    app.click(save)
    assert app.selection == save_index and not app.storage.has_save()
    now = 700
    app.click(save)
    assert not app.storage.has_save()
    now = 800
    app.click(save)
    assert app.storage.has_save()

    app.click(settings)
    assert app.game.scene == Scene.PAUSE and app.selection == settings_index
    app.key(pygame.K_RETURN)
    assert app.game.scene == Scene.SETTINGS


def test_code_index_is_available_before_lessons_and_preserves_battle_draft(editing_app):
    app = editing_app
    assert app.game.learning.level == 0
    app.editor.insert('print("fire')
    app.frame(0)
    app.click(next(target.rect.center for target in app.view.click_targets if target.key == pygame.K_F11))
    assert app.confirmation == "code_index" and app.index_section == 2
    app.frame(0)
    app.click(next(target.rect.center for target in app.view.click_targets if target.key == pygame.K_PAGEDOWN))
    assert app.index_entry == 8
    app.frame(0)
    app.click(next(target.rect.center for target in app.view.click_targets if target.index == 10))
    assert app.index_entry == 10
    app.key(pygame.K_1)
    assert (app.index_section, app.index_entry) == (0, 0)
    app.key(pygame.K_2)
    assert app.index_section == 1
    app.key(pygame.K_F11)
    assert not app.confirmation and app.editor.active
    assert app.game.scene == Scene.BATTLE and app.game.battle.turn == 1
    assert app.editor.code.text == 'print("fire'
    assert app.options(Scene.PAUSE)[app.pause_index(Scene.INVENTORY)] == "アイテム一覧"


def test_code_index_highlights_game_only_tools_and_examples(editing_app, monkeypatch):
    app = editing_app
    app.open_code_index()
    app.index_section = 0
    badges = []
    monkeypatch.setattr(app.view, "index_badge", lambda label, x, y: badges.append(label))
    entries = [entry.name for entry in ENTRIES[0]]
    for name, expected in (
        ("cast()", ["ゲーム専用"]),
        ("import / as", ["spell_math はゲーム専用"]),
        ("math.isqrt()", []),
    ):
        badges.clear()
        app.index_entry = entries.index(name)
        app.frame(0)
        assert badges == expected


def test_code_index_opens_actual_game_source_without_editing_the_draft(editing_app):
    app = editing_app
    app.editor.insert("# edit draft")
    app.open_code_index()
    app.index_section, app.index_entry = next(
        (section, index) for section, entries in enumerate(ENTRIES) for index, entry in enumerate(entries)
        if entry.name == "record.write() / read()"
    )
    app.key(pygame.K_F6)
    assert app.confirmation == "code_index"
    for topic in app.game.learning.topics.values():
        topic.step = COMPLETED_STEP
    app.frame(0)
    app.click(next(target.rect.center for target in app.view.click_targets if target.key == pygame.K_F6))
    assert app.confirmation == "api_source"
    assert app.api_source is not None
    source = "\n".join(app.api_source.lines())
    assert "def read(self)" in source and "self.text = text" in source
    assert "json.loads(record.read())" in app.api_source.explanation

    pygame.event.post(pygame.event.Event(pygame.TEXTINPUT, text="ignored"))
    pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_BACKSPACE))
    app.frame(0)
    assert "\n".join(app.api_source.lines()) == source
    assert app.editor.code.text == "# edit draft"
    app.key(pygame.K_ESCAPE)
    assert app.confirmation == "code_index"
    app.key(pygame.K_F11)
    assert not app.confirmation and app.editor.active


@pytest.mark.parametrize("key", [pygame.K_DOWN, pygame.K_s, pygame.K_UP, pygame.K_w])
@pytest.mark.parametrize("code_index", [False, True])
def test_vertical_keys_repeat_in_pause_menu_and_code_index(editing_app, key, code_index):
    app = editing_app
    if code_index:
        app.editor_key(pygame.K_F11, 0)
        app.index_entry = 8
    else:
        app.editor.close()
        app.switch(Scene.PAUSE, 5)

    def selected() -> int:
        return app.index_entry if code_index else app.selection

    direction = 1 if key in (pygame.K_DOWN, pygame.K_s) else -1
    start = selected()
    app.frame(0)
    pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=key))
    app.frame(0)
    assert selected() == start + direction
    app.frame(NAVIGATION_DELAY - 1)
    assert selected() == start + direction
    app.frame(NAVIGATION_INTERVAL + 1)
    assert selected() == start + 3 * direction
    pygame.event.post(pygame.event.Event(pygame.KEYUP, key=key))
    app.frame(NAVIGATION_DELAY)
    assert selected() == start + 3 * direction


def test_code_index_reads_physical_ws_in_an_editor_and_stops_on_release(editing_app, monkeypatch):
    app = editing_app
    app.editor.insert("# 下書き")
    events = []
    monkeypatch.setattr(pygame.key, "stop_text_input", lambda: events.append("stop"))
    monkeypatch.setattr(pygame.key, "start_text_input", lambda: events.append("start"))
    app.editor_key(pygame.K_F11, 0)
    assert events == ["stop"]

    def press(kind, scan):
        pygame.event.post(pygame.event.Event(kind, key=pygame.K_UNKNOWN, scancode=scan))
        app.frame(0)

    press(pygame.KEYDOWN, pygame.KSCAN_S)
    assert app.index_entry == 1
    app.frame(NAVIGATION_DELAY)
    assert app.index_entry == 2
    press(pygame.KEYUP, pygame.KSCAN_S)
    app.frame(NAVIGATION_DELAY)
    assert app.index_entry == 2
    press(pygame.KEYDOWN, pygame.KSCAN_W)
    assert app.index_entry == 1
    app.key(pygame.K_ESCAPE)
    assert events == ["stop", "start"] and app.editor.code.text == "# 下書き"


def test_code_index_repeat_stops_on_focus_loss_and_on_return_to_menu(editing_app):
    app = editing_app
    app.editor.close()
    app.switch(Scene.PAUSE)
    app.key(pygame.K_F11)
    app.frame(0)
    pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_DOWN))
    app.frame(0)
    assert app.index_entry == 1
    pygame.event.post(pygame.event.Event(pygame.WINDOWFOCUSLOST))
    app.frame(NAVIGATION_DELAY)
    assert app.index_entry == 1
    pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_DOWN))
    pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE))
    app.frame(NAVIGATION_DELAY)
    assert not app.confirmation and app.selection == 0


def test_explanation_style_can_be_selected_from_title_and_persists(editing_app):
    app = editing_app
    app.editor.close()
    app.switch(Scene.TITLE)
    app.frame(0)
    app.click(next(target.rect.center for target in app.view.click_targets if target.key == pygame.K_F2))
    assert app.confirmation == "explanations"
    app.frame(0)
    app.click(next(target.rect.center for target in app.view.click_targets if target.key == pygame.K_2))
    assert app.settings.detailed_explanations and not app.confirmation
    restarted = App(app.storage)
    assert restarted.settings.detailed_explanations
    lesson = restarted.battle_lesson.lesson
    assert "引数" in lesson.notes_for(True)[0]
    assert "引用符" in lesson.notes_for(False)[0]

    restarted.key(pygame.K_F2)
    restarted.key(pygame.K_LEFT)
    restarted.key(pygame.K_ESCAPE)
    assert restarted.settings.detailed_explanations
    restarted.key(pygame.K_F2)
    restarted.key(pygame.K_LEFT)
    restarted.key(pygame.K_RETURN)
    assert not restarted.storage.load_settings().detailed_explanations


def test_new_game_shows_story_and_runs_the_beginner_example(editing_app):
    app = editing_app
    app.editor.close()
    app.switch(Scene.TITLE)
    app.key(pygame.K_RETURN)
    assert app.game.scene == Scene.INTRO
    for _ in STORY:
        app.frame(0)
        next_button = next(target for target in app.view.click_targets if target.key == pygame.K_RETURN)
        app.click(next_button.rect.center)
    assert app.game.scene == Scene.TUTORIAL
    assert app.tutorial_editor.code.text == EXAMPLE
    app.frame(0)
    run = next(target for target in app.view.click_targets if target.key == pygame.K_F5)
    app.click(run.rect.center)
    assert app.tutorial_editor.error is None
    assert app.tutorial_editor.output == "おはよう\n5\n旅に出よう\n"
    app.frame(3 * TUTORIAL_STEP_MS)
    finish = next(target for target in app.view.click_targets if target.key == pygame.K_F10)
    app.click(finish.rect.center)
    assert app.game.scene == Scene.FIELD
    assert app.game.learning.level == 0
    assert not app.tutorial_editor.active


def test_battle_estimate_matches_actual_power_and_mp(editing_app):
    app = editing_app
    for name in ("intro", "power"):
        app.game.learning.topics[name].step = 4
    editor = app.editor
    editor.insert('cast("fire", int("5") + int("5"))')
    assert "計算中" in editor.estimate_label(app.game)
    app.frame(ESTIMATE_DELAY)
    assert editor.estimate_task is not None
    editor.estimate_task[1].result(timeout=5)
    app.frame(0)
    assert "消費MP 5" in editor.estimate_label(app.game) and "威力 13" in editor.estimate_label(app.game)
    assert "1行目" in editor.mp_advice(app.game) and "変数" in editor.mp_advice(app.game)
    assert "MP 5" in app.options(Scene.BATTLE)[1]
    editor.code.seek(0)
    editor.code.seek(len(editor.code.text), selecting=True)
    editor.insert('power = int("5")\ncast("fire", power + power)')
    editor.run_spell(app.game)
    assert "消費MP 4" in editor.estimate_label(app.game) and "威力 13" in editor.estimate_label(app.game)
    assert "繰り返していないので MP −1" in editor.mp_advice(app.game)
    assert "MP 4" in app.options(Scene.BATTLE)[1]
    assert app.game.battle.turn == 1
    app.game.player.mp = 4
    app.editor_key(pygame.K_F5, 0)
    assert app.game.player.mp == 0 and app.game.battle.enemy_hp == 17
    assert "最終ダメージ 13" in editor.message
    assert "火の魔法で 13 ダメージ！" in app.game.battle.messages

    editor.insert("\n# changed")
    assert "計算中" in editor.estimate_label(app.game)
    editor.estimate_worker.shutdown()


def test_branch_question_shows_surrounding_code_and_guides_indentation(editing_app, monkeypatch):
    app = editing_app
    enter_training(app, "branch", 2)
    assert app.battle_lesson.page == Page.QUESTION

    drawn_code = []
    original_code_text = app.view.code_text

    def record_code(value, *args, **kwargs):
        drawn_code.append(value)
        return original_code_text(value, *args, **kwargs)

    monkeypatch.setattr(app.view, "code_text", record_code)
    app.frame(0)
    assert ('if enemy.element == "water":' in drawn_code and '    print("水の相手")' in drawn_code
            and "else:" in drawn_code and "    □" in drawn_code)
    app.battle_lesson.choice = 1
    app.key(pygame.K_RETURN)
    assert app.battle_lesson.page == Page.CODE and not app.active_editor.code.text
    assert "字下げ" in app.editor_guides()[0].title

    app.frame(0)
    guide = next(target.rect.center for target in app.view.click_targets if target.key == pygame.K_F12)
    app.click(guide)
    assert app.confirmation == "editor_guide"
    app.frame(0)
    app.key(pygame.K_RETURN)
    assert app.editor_guides()[app.editor_guide_page].title.startswith("F5")
    app.key(pygame.K_RETURN)
    assert app.editor_guides()[app.editor_guide_page].title.startswith("F1")
    app.key(pygame.K_LEFT)
    assert app.editor_guide_page == 1
    app.key(pygame.K_ESCAPE)
    assert app.active_editor.active and app.battle_lesson.page == Page.CODE
    app.active_editor.insert('if enemy.element == "water":')
    app.editor_key(pygame.K_RETURN, 0)
    assert app.active_editor.code.text.endswith("\n    ")
    app.editor_key(pygame.K_TAB, pygame.KMOD_SHIFT)
    assert app.active_editor.code.text.endswith("\n")
