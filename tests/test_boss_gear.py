"""3回制の章別報酬、装備効果、旧セーブの互換性。"""

from pathlib import Path

import pytest

from core.adventure import Adventure, BOSS_GEAR
from core.game import Action, Battle, CHAPTER_AREAS, Game, MAX_HP, Scene
from magic.spells import fire
from world.map_data import Enemy, World

MAPS = Path(__file__).resolve().parents[1] / "data" / "maps"


def test_rewards_are_distinct_and_stronger_in_later_chapters():
    assert set(BOSS_GEAR) == set(CHAPTER_AREAS)
    assert len({gear.name for gear in BOSS_GEAR.values()}) == len(CHAPTER_AREAS)
    adventure = Adventure(gear_owned={"armor", "staff"}, gear_equipped={"armor", "staff"})
    for index, area in enumerate(CHAPTER_AREAS):
        before = adventure.protection, adventure.staff_bonus, adventure.magic_bonus
        adventure.defeated.add(area)
        result = adventure.grant_boss_bonus(area)
        item = BOSS_GEAR[area]
        assert item.name in result and "装備中" in result
        assert adventure.gear_name(item.slot) == item.name
        after = adventure.protection, adventure.staff_bonus, adventure.magic_bonus
        if index % 2 == 0:
            assert after[0] > before[0] and after[1:] == before[1:]
        else:
            assert after[0] == before[0] and after[1] > before[1] and after[2] > before[2]
        assert Adventure.from_json(adventure.to_json(), set(CHAPTER_AREAS), True) == adventure
    assert len(adventure.boss_gear) == 10
    assert after == (6, 7, 5)


@pytest.mark.parametrize("area", CHAPTER_AREAS)
def test_first_limited_win_depends_only_on_boss(area):
    world = World.load(MAPS / "village.json")
    game = Game(world, tuple(World.load(f) for f in MAPS.glob("*.json") if f.stem != "village"))
    game.world = game.worlds[area]
    game.won_battle = True
    game.adventure.defeated.update(CHAPTER_AREAS[:CHAPTER_AREAS.index(area)])
    game.battle = Battle(enemy=game.world.enemy, enemy_hp=1, is_boss=True, limited=True)
    game.scene = Scene.BATTLE
    assert game.act(fire(14)) and game.result_won
    assert game.adventure.boss_gear == {area}
    assert BOSS_GEAR[area].name in game.battle.bonus
    assert not game.adventure.gear_equipped
    game.adventure.equip_gear(BOSS_GEAR[area].slot)
    assert Adventure.from_json(game.adventure.to_json(), set(CHAPTER_AREAS), True) == game.adventure


def test_legacy_rewards_keep_their_stats_and_accept_upgrades():
    save = {"gear_owned": ["armor", "staff"], "boss_gear": ["armor", "staff"],
            "gear_equipped": ["armor", "staff"], "defeated": ["archive", "frost"]}
    adventure = Adventure.from_json(save, set(CHAPTER_AREAS), True)
    assert adventure.gear_name("armor") == "星守の外套"
    assert adventure.gear_name("staff") == "竜刻の杖"
    assert (adventure.protection, adventure.staff_bonus, adventure.magic_bonus) == (3, 5, 0)
    # 旧装備が2つあっても、クリア済みの2章で新しい装備を回収できる。
    for area in CHAPTER_AREAS[:2]:
        adventure.grant_boss_bonus(area)
    assert Adventure.from_json(adventure.to_json(), set(CHAPTER_AREAS), True) == adventure
    adventure.defeated.update(CHAPTER_AREAS[2:6])
    adventure.grant_boss_bonus("spell-vault")
    assert adventure.staff_bonus == 5
    adventure.grant_boss_bonus("familiar-garden")
    assert adventure.gear_name("staff") == "星樹の杖" and adventure.magic_bonus == 3
    assert Adventure.from_json(adventure.to_json(), set(CHAPTER_AREAS), True) == adventure
    save["boss_gear"] = ["demon-castle"]
    with pytest.raises(ValueError):
        Adventure.from_json(save, set(CHAPTER_AREAS), True)


def test_boss_staff_adds_magic_damage_once_per_turn_without_stacking():
    game = Game(World.load(MAPS / "village.json"))
    game.scene = Scene.BATTLE
    game.battle = Battle(enemy=Enemy(hp=100, hit=9), enemy_hp=100)
    for area in CHAPTER_AREAS:
        game.adventure.grant_boss_bonus(area)
    game.adventure.equip_gear("staff")
    game.adventure.equip_gear("armor")
    assert game.act(Action.ATTACK)
    assert game.battle.enemy_hp == 88 and game.player.hp == MAX_HP - 3
    assert game.act((fire(10), fire(10))) and game.battle.last_spell_damage == 25
    assert game.act(fire(10)) and game.battle.last_spell_damage == 15
    game.adventure.equip_gear("staff")
    assert game.act(fire(10)) and game.battle.last_spell_damage == 10
