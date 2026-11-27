from collections import deque
import pygame
import pytest

from core.game import MAX_HP, MAX_MP, Action, Scene
from interpreter.evaluator import evaluate
from learning.lessons import COMPLETED_STEP, EXAM_STEP
from magic.spells import ELEMENTS, damage_factor
from persistence.storage import Storage
from ui.app import App
from ui.journal import Page
from ui.view import LOGICAL_SIZE

BRANCH_SOURCE = 'if enemy.element == "ice":\n    cast("fire", 16)\nelse:\n    cast("wind", 16)'
MOVES = ((pygame.K_UP, (0, -1)), (pygame.K_DOWN, (0, 1)),
         (pygame.K_LEFT, (-1, 0)), (pygame.K_RIGHT, (1, 0)))


@pytest.fixture
def app(monkeypatch, tmp_path):
    monkeypatch.setenv("SDL_VIDEODRIVER", "dummy")
    monkeypatch.setenv("SDL_AUDIODRIVER", "dummy")
    game_app = App(Storage(tmp_path))
    try:
        game_app.key(pygame.K_RETURN)
        yield game_app
    finally:
        pygame.quit()


def walk_to(app, target):
    """マップの通行判定と実際の移動処理を使い、目的のマスへ進む。"""
    game = app.game
    area = game.world
    pending = deque([(game.player.position, ())])
    seen = {game.player.position}
    hazards = {link.position for link in area.exits} | {area.encounter}
    while pending:
        (x, y), path = pending.popleft()
        if (x, y) == target:
            for key in path:
                app.move(key)
            return
        for key, (dx, dy) in MOVES:
            point = (x + dx, y + dy)
            if point not in seen and area.walkable(point) and (point == target or point not in hazards):
                seen.add(point)
                pending.append((point, (*path, key)))
    pytest.fail(f"{area.id} 内の {target} に到達できません。")


def cast(app, source):
    game = app.game
    result = evaluate(source, game.learning.level, game.battle.element, game.unlocked_elements)
    assert result.error is None and result.spell is not None
    if game.player.mp < game.spell_cost(result.spell):
        assert game.act(Action.GUARD)
    else:
        assert game.act(result.spell)
        game.learning.apply_spell(result.spell_level)


def clear(app, source, attempts):
    for _ in range(attempts):
        cast(app, source)
        if app.game.scene == Scene.RESULT:
            break
    assert app.game.scene == Scene.RESULT and app.game.result_won
    app.view.draw(app)
    app.key(pygame.K_RETURN)
    assert app.game.scene == Scene.FIELD
    app.frame(0)


def test_prologue_to_chapter_two_and_separate_autosave(app):
    game = app.game
    assert game.unlocked_elements == ("fire",)
    assert "ミラ" in game.objective()
    for world in game.worlds.values():
        assert len(world.tiles) == 13 and all(len(row) == 24 for row in world.tiles)
        for link in world.exits:
            assert world.walkable(link.position)
            assert game.worlds[link.destination].walkable(link.arrival)

    walk_to(app, (22, 6))
    assert game.world == game.home and "番人" in app.notice
    app.storage.save(game)
    walk_to(app, (7, 9))
    game.talk()
    while game.scene == Scene.DIALOGUE:
        game.advance_dialogue()
    game.learning.topics["intro"].step = 4
    walk_to(app, game.world.encounter)
    clear(app, 'print("fire")', 3)
    assert game.result_unlocks == ("ice", "wind")
    assert game.result_quest.startswith("メインクエ達成")
    assert "威力を変える" in game.objective()

    walk_to(app, (22, 6))
    assert game.world == game.home and "威力を変える" in app.notice
    game.learning.topics["power"].step = 4
    walk_to(app, (7, 9))
    app.switch(Scene.PAUSE, app.pause_index(Scene.SHOP))
    app.key(pygame.K_RETURN)
    assert game.scene == Scene.SHOP
    app.selection = 1
    app.key(pygame.K_RETURN)
    assert game.adventure.charm_owned
    app.selection = 2
    app.key(pygame.K_RETURN)
    assert (game.player.hp, game.player.mp) == (MAX_HP, MAX_MP)
    app.key(pygame.K_ESCAPE)
    app.selection = app.pause_index(Scene.INVENTORY)
    app.key(pygame.K_RETURN)
    app.selection = 1
    app.key(pygame.K_RETURN)
    assert game.adventure.charm_equipped
    app.key(pygame.K_ESCAPE)
    app.selection = app.pause_index(Scene.SKILLS)
    app.key(pygame.K_RETURN)
    app.key(pygame.K_RETURN)
    assert game.adventure.skills == {"focus"}
    app.key(pygame.K_ESCAPE)
    app.selection = app.pause_index(Scene.QUESTS)
    app.key(pygame.K_RETURN)
    app.selection = 1
    app.key(pygame.K_RETURN)
    assert game.adventure.side_reward
    assert app.confirmation == "quest_reward"
    app.frame(0)
    click_key(app, pygame.K_RETURN)
    assert not app.confirmation and game.scene == Scene.QUESTS
    app.key(pygame.K_ESCAPE)
    app.key(pygame.K_ESCAPE)

    walk_to(app, (22, 6))
    assert game.world.id == "archive"
    app.frame(0)
    assert app.storage.has_save(automatic=True)
    walk_to(app, game.world.encounter)
    assert game.battle.enemy.name == "書庫の石番"
    clear(app, 'cast("fire", 30)', 2)
    assert game.result_unlocks == ("lightning", "rock", "water")
    walk_to(app, (22, 6))
    assert game.world.id == "frost"
    walk_to(app, game.world.encounter)
    assert game.scene == Scene.FIELD and "相手に合わせて選ぶ" in app.notice
    app.open_journal()
    app.journal.index = 2
    game.learning.topics["branch"].step = EXAM_STEP
    app.journal.open_lesson(game)
    app.journal.editor.insert('cast("fire", 16)')
    app.journal.submit(game)
    assert app.journal.page == Page.CODE and "火のとき" in app.journal.editor.message
    app.journal.editor.code.anchor = 0
    app.journal.editor.insert(BRANCH_SOURCE)
    app.journal.submit(game)
    assert app.journal.page == Page.SUCCESS and game.learning.level == 3
    app.close_journal()
    walk_to(app, game.world.encounter)
    assert game.battle.element == "ice"
    clear(app, BRANCH_SOURCE, 15)
    assert game.finished and game.chapter == "第2章クリア"
    assert game.result_unlocks == ("light", "dark")

    app.storage.load(game)
    assert game.world == game.home and not game.won_battle
    app.storage.load(game, automatic=True)
    assert game.world.id == "frost" and game.finished
    assert game.adventure.charm_equipped and game.adventure.skills == {"focus"}
    assert game.learning.level == 3 and game.learning.topics["branch"].applied
    assert set(game.unlocked_elements) == set(ELEMENTS)


def test_conditions_change_spell_without_exposing_host_objects():
    assert evaluate(BRANCH_SOURCE, 2, "ice").error.kind == "未習得"
    assert evaluate(BRANCH_SOURCE, 3, "ice").spell.element == "fire"
    assert evaluate(BRANCH_SOURCE, 3, "fire").spell.element == "wind"
    assert evaluate("print(enemy.name)", 3, "fire").error.kind == "使用不可"
    result = evaluate('if not False and (True or missing):\n    print("yes")\nelif True:\n    print("no")', 3)
    assert result.error is None and result.output == "yes\n"


def click_key(app, key):
    target = next(target for target in app.view.click_targets if target.key == key)
    x, y = target.rect.center
    viewport = app.viewport()
    position = (viewport.x + x * viewport.width // LOGICAL_SIZE[0],
                viewport.y + y * viewport.height // LOGICAL_SIZE[1])
    pygame.event.post(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=position))
    app.frame(0)


def test_all_maps_offer_clickable_rest_and_save_restored_stats(app):
    game = app.game
    game.met_npc = game.won_battle = True
    game.adventure.defeated.add("archive")
    for topic in game.learning.topics.values():
        topic.step = 4
    for world in game.worlds.values():
        assert world.campfires and all(world.walkable(position) for position in world.campfires)
        game.world = world
        game.player.position = world.start
        game.player.hp, game.player.mp = 11, 3
        app.key(pygame.K_c)
        assert (game.player.hp, game.player.mp) == (11, 3)
        walk_to(app, world.campfires[0])
        app.frame(0)
        click_key(app, pygame.K_c)
        assert (game.player.hp, game.player.mp) == (MAX_HP, MAX_MP)
        assert "焚火" in app.notice
    game.player.hp = 2
    app.storage.load(game, automatic=True)
    assert game.world.id == "frost" and game.player.hp == MAX_HP and game.player.mp == MAX_MP


def test_fourth_hint_can_return_to_earlier_hints_without_double_counting(app):
    app.game.met_npc = True
    topic = app.game.learning.topics["intro"]
    topic.step = EXAM_STEP
    app.open_journal()
    app.journal.open_lesson(app.game)
    app.frame(0)
    for _ in range(4):
        click_key(app, pygame.K_F1)
    assert app.journal.hint_level == 4 and topic.hints == 4
    for _ in range(3):
        click_key(app, pygame.K_F2)
    assert app.journal.hint_level == 1 and topic.hints == 4
    click_key(app, pygame.K_F1)
    assert app.journal.hint_level == 2 and topic.hints == 4


def test_wind_attack_via_worker_affects_hp_and_names_its_element(app):
    assert evaluate('print("wind")', 2).spell is None
    game = app.game
    game.met_npc = game.won_battle = True
    game.adventure.defeated.add("archive")
    for topic in game.learning.topics.values():
        topic.step = 4
    game.world = game.worlds["frost"]
    game.player.position = game.world.start
    walk_to(app, game.world.encounter)
    assert not game.rest_at_campfire()
    game.act(Action.GUARD)
    assert game.battle.element == "fire"
    app.editor.start()
    app.editor.insert('cast("wind", 16)')
    app.editor.shortcut(pygame.K_F6, game)
    assert app.storage.load_spells()[0][0].element == "wind"
    app.editor.shortcut(pygame.K_F5, game)
    assert game.battle.enemy_hp == 32
    assert "風の魔法" in app.editor.message
    assert "風の魔法で 24 ダメージ" in " ".join(game.battle.messages)
    app.editor.code.anchor = 0
    app.editor.insert('print("wind")')
    app.editor.shortcut(pygame.K_F5, game)
    assert game.battle.enemy_hp == 18
    assert game.learning.topics["branch"].applied


def test_element_matchups_are_balanced_and_reciprocal():
    assert len(ELEMENTS) == 8
    for attack in ELEMENTS:
        assert sorted(damage_factor(attack, defend) for defend in ELEMENTS) == [1, 2, 2, 2, 2, 2, 2, 3]
        assert damage_factor(attack, attack) == damage_factor(attack, "neutral") == 2
        for defend in ELEMENTS:
            assert damage_factor(attack, defend) + damage_factor(defend, attack) == 4


def test_chapter_lock_and_disadvantage_in_combat(app):
    game = app.game
    game.prepare_developer_stage("archive")
    walk_to(app, game.world.encounter)
    app.editor.start()
    app.editor.insert('cast("lightning", 15)')
    app.editor.shortcut(pygame.K_F5, game)
    assert app.editor.error.kind == "未解放の属性" and "第1章" in app.editor.error.message
    assert (game.battle.enemy_hp, game.battle.turn, game.player.mp) == (42, 1, MAX_MP)
    app.editor.code.anchor = 0
    app.editor.insert('print("lightning")')
    app.editor.shortcut(pygame.K_F5, game)
    assert app.editor.output == "lightning\n"
    assert "第1章" in app.editor.message and game.battle.turn == 1
    app.editor.code.anchor = 0
    app.editor.insert('print("ice")')
    app.editor.shortcut(pygame.K_F5, game)
    assert game.battle.enemy_hp == 21

    game.prepare_developer_stage("frost")
    walk_to(app, game.world.encounter)
    app.editor.start()
    app.editor.insert('cast("rock", 15)')
    app.editor.shortcut(pygame.K_F5, game)
    assert game.battle.enemy_hp == 49
    assert "不利な属性（0.5倍）" in game.battle.messages


def test_developer_menu_uses_a_separate_save(monkeypatch, tmp_path):
    monkeypatch.setenv("SDL_VIDEODRIVER", "dummy")
    monkeypatch.setenv("SDL_AUDIODRIVER", "dummy")
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    normal = App()
    try:
        normal.key(pygame.K_RETURN)
        normal.key(pygame.K_F12)
        assert normal.game.scene == Scene.FIELD
        normal.save()
        original = normal.storage.save_path.read_bytes()

        developer = App(dev_mode=True)
        assert developer.storage.save_path.parent == normal.storage.save_path.parent / "developer"
        developer.key(pygame.K_RETURN)
        developer.frame(0)
        click_key(developer, pygame.K_F12)
        assert developer.game.scene == Scene.DEVELOPER
        developer.selection = 2
        developer.key(pygame.K_RETURN)
        assert developer.game.world.id == "frost" and developer.game.scene == Scene.FIELD
        developer.key(pygame.K_F12)
        developer.selection = 3
        developer.key(pygame.K_RETURN)
        assert set(developer.game.unlocked_elements) == set(ELEMENTS)
        assert all(topic.step == COMPLETED_STEP for topic in developer.game.learning.topics.values())
        developer.key(pygame.K_ESCAPE)
        developer.frame(0)
        developer.save()
        assert normal.storage.save_path.read_bytes() == original
        developer.storage.load(developer.game)
        assert developer.game.world.id == "frost"
        assert not developer.game.debug_elements
        assert "dark" not in developer.game.unlocked_elements
    finally:
        pygame.quit()
