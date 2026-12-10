from dataclasses import replace
from pathlib import Path

import pytest

from core.game import MAX_HP, MAX_MP, Action, Game, Scene
from magic.spells import SPARK, fire
from world.map_data import World

MAP = Path(__file__).resolve().parents[1] / "data" / "maps" / "village.json"


@pytest.fixture
def game() -> Game:
    game = Game(replace(World.load(MAP), encounter=(19, 4), study=None))
    game.new_game()
    return game


def enter_battle(game: Game) -> None:
    x, y = game.world.encounter
    game.player.position = x, y - 1
    game.move(0, 1)
    assert game.scene == Scene.BATTLE


def test_wall_and_npc_block_movement(game: Game) -> None:
    start = game.player.position
    game.move(0, 1)
    game.move(0, -1)
    assert game.player.position == start
    assert game.player.facing == (0, -1)
    x, y = game.world.npc.position
    game.player.position = x, y + 1
    game.move(0, -1)
    assert game.player.position == (x, y + 1)
    game.talk()
    assert game.scene == Scene.DIALOGUE
    assert game.met_npc


def test_player_faces_each_movement_direction(game: Game) -> None:
    game.player.position = (8, 10)
    for direction, destination in [
        ((1, 0), (9, 10)), ((-1, 0), (8, 10)),
        ((0, -1), (8, 9)), ((0, 1), (8, 10)),
    ]:
        game.move(*direction)
        assert game.player.position == destination
        assert game.player.facing == direction


def test_mp_insufficient_does_not_consume_turn(game: Game) -> None:
    enter_battle(game)
    game.player.mp = 3
    battle = game.battle
    assert battle is not None
    game.act(SPARK)
    assert (game.player.hp, game.player.mp, battle.turn) == (MAX_HP, 3, 1)
    assert "足りない" in battle.messages[0]
    game.act(Action.GUARD)
    assert (game.player.hp, game.player.mp, battle.turn) == (MAX_HP - 2, 5, 2)
    game.act(SPARK)
    assert (game.player.hp, game.player.mp, battle.turn, battle.enemy_hp) == (MAX_HP - 8, 1, 3, 16)


def test_defeat_returns_to_start_and_allows_retry(game: Game) -> None:
    enter_battle(game)
    game.player.hp = 1
    game.act(Action.ATTACK)
    assert game.scene == Scene.RESULT
    assert not game.won_battle
    game.leave_result()
    assert (game.player.position, game.player.hp, game.player.mp) == (game.world.start, MAX_HP, MAX_MP)
    enter_battle(game)


def test_victory_skips_counterattack_and_disables_reencounter(game: Game) -> None:
    enter_battle(game)
    game.act(SPARK)
    game.act(SPARK)
    game.act(SPARK)
    assert game.scene == Scene.RESULT
    assert game.won_battle and game.player.hp == MAX_HP - 12
    game.leave_result()
    game.move(0, -1)
    game.move(0, 1)
    assert game.scene == Scene.FIELD


def test_group_spells_resolve_each_enemy_and_wait_for_both_to_be_defeated(game: Game) -> None:
    enter_battle(game)
    battle = game.battle
    gold = game.adventure.gold
    assert not game.act(replace(SPARK, target=2))
    assert game.player.mp == MAX_MP and battle.turn == 1

    battle.enemy_hp = 14
    battle.companion = replace(battle.enemy, hp=12, hit=3, element="wind", reward=5)
    battle.companion_hp = 12
    assert game.act((replace(SPARK, target=1), replace(fire(4), target=2)))
    assert (battle.enemy_hp, battle.companion_hp, battle.last_spell_damage) == (0, 6, 20)
    assert battle.effects == ("fire", "defeat", "fire", "counter")
    assert battle.effect_targets == (1, 1, 2, 2)
    assert game.player.hp == MAX_HP - 3
    assert game.scene == Scene.BATTLE and game.adventure.gold == gold

    mp = game.player.mp
    assert not game.act(replace(SPARK, target=1))
    assert game.player.mp == mp and battle.turn == 2
    assert game.act(SPARK)
    assert game.scene == Scene.RESULT and game.result_won
    assert battle.last_spell_damage == 6 and game.adventure.gold == gold + 15


def test_staff_uses_at_most_three_attacks_and_new_battle_restores_uses(game: Game) -> None:
    enter_battle(game)
    battle = game.battle
    for hp in (25, 20, 15):
        assert game.act(Action.ATTACK)
        assert battle.enemy_hp == hp
    assert battle.staff_attacks == 3
    assert not game.act(Action.ATTACK)
    assert (battle.turn, battle.enemy_hp, game.player.hp, game.player.mp) == (4, 15, 18, MAX_MP)
    game.act(Action.FLEE)
    enter_battle(game)
    assert game.battle.staff_attacks == 0


def test_spell_damage_includes_element_and_caps_at_remaining_hp(game: Game) -> None:
    enter_battle(game)
    battle = game.battle
    battle.enemy = replace(battle.enemy, element="wind")
    assert game.spell_cost(fire(16), function_count=2) == 7
    assert game.spell_cost(fire(16), function_count=3) == 8
    assert game.spell_cost(fire(10), function_count=3) == 7
    assert game.act(fire(10), function_count=3)
    assert battle.last_spell_damage == 24
    assert battle.enemy_hp == 6 and game.player.mp == 18
    assert game.act(SPARK)
    assert game.scene == Scene.RESULT and battle.last_spell_damage == 6


def test_staff_stops_at_half_hp_even_with_attacks_left(game: Game) -> None:
    enter_battle(game)
    battle = game.battle
    game.act(SPARK)
    assert game.act(Action.ATTACK)
    assert battle.enemy_hp == 15
    assert not game.act(Action.ATTACK)
    assert (battle.staff_attacks, battle.turn) == (1, 3)
    assert game.act(SPARK)
    assert battle.enemy_hp == 1
    assert not game.act(Action.ATTACK)
    assert game.act(SPARK) and game.won_battle


def test_town_gear_changes_staff_damage_and_protection(game: Game) -> None:
    game.adventure.gear_owned.update(("staff", "armor"))
    game.adventure.equip_gear("staff")
    game.adventure.equip_gear("armor")
    enter_battle(game)
    assert game.act(Action.ATTACK)
    assert game.battle.enemy_hp == 23
    assert game.player.hp == MAX_HP - 5
    assert game.act(Action.ATTACK)
    assert game.act(Action.ATTACK)
    assert game.battle.enemy_hp == 15 and game.battle.staff_attacks == 3
