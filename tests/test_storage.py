import json

import pytest

from core.game import Game
from magic.spells import SPARK, fire
from persistence.storage import MAX_BYTES, SPELL_HISTORY, SPELL_SLOTS, NewerVersion, Settings, Storage, StorageError
from test_game import MAP
from world.map_data import World


def test_spell_slots_and_bounded_revision_history(tmp_path):
    storage = Storage(tmp_path)
    storage.save_spell(1, 'print("Fire")', SPARK)
    for power in range(1, 7):
        storage.save_spell(0, f'cast("fire", {power})', fire(power))
    storage.save_spell(0, 'cast("fire", 6)', fire(6))
    first, second, third, *new_slots = Storage(tmp_path).load_spells()
    assert [spell.damage for spell in first] == [6, 5, 4, 3][:SPELL_HISTORY]
    assert second[0].source == 'print("Fire")'
    assert third == [] and len(new_slots) == SPELL_SLOTS - 3 and not any(new_slots)


def test_legacy_element_does_not_hide_saved_code_or_other_slots(tmp_path):
    storage = Storage(tmp_path)
    storage.save_spell(1, 'cast("fire", 14)', SPARK)
    data = json.loads(storage.spells_path.read_bytes())
    legacy = 'cast("ice", 12)'
    data["slots"] = data["slots"][:3]
    data["slots"][0] = [{"source": legacy, "damage": 12, "mp": 4, "element": "ice"}]
    storage.spells_path.write_text(json.dumps(data), encoding="utf-8")
    first, second, *_ = storage.load_spells()
    assert first[0].source == legacy and first[0].element is None
    assert second[0].element == "fire"
    storage.save_spell(0, 'cast("fire", 14)', SPARK)
    assert [record.source for record in storage.load_spells()[0]] == ['cast("fire", 14)', legacy]


@pytest.fixture
def saved(tmp_path):
    world = World.load(MAP)
    game = Game(world)
    game.new_game()
    storage = Storage(tmp_path)
    storage.save(game)
    return game, storage


def test_round_trip_at_game_start(saved):
    game, storage = saved
    restored = Game(game.world)
    assert storage.load(restored) is False
    assert restored.player == game.player
    assert restored.scene == game.scene


@pytest.mark.parametrize("automatic", [False, True])
@pytest.mark.parametrize("missing", [False, True])
def test_recovers_previous_save_and_preserves_backup(saved, automatic, missing):
    game, storage = saved
    start = game.player.position
    primary, backup = storage.save_files(automatic)
    storage.save(game, automatic=automatic)
    game.move(1, 0)
    storage.save(game, automatic=automatic)
    previous = backup.read_bytes()
    if missing:
        primary.unlink()
    else:
        primary.write_bytes(b"{")
    assert storage.has_save(automatic=automatic)
    assert storage.load(game, automatic=automatic) is True
    assert game.player.position == start
    game.move(1, 0)
    assert game.player.position != start
    storage.save(game, automatic=automatic)
    assert backup.read_bytes() == previous
    assert storage.load(game, automatic=automatic) is False


@pytest.mark.parametrize("invalid", [True, -1, 37, None])
def test_rejects_invalid_hp_without_applying_data(saved, invalid):
    game, storage = saved
    original = game.player
    data = json.loads(storage.save_path.read_bytes())
    data["player"]["hp"] = invalid
    storage.save_path.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(StorageError):
        storage.load(game)
    assert game.player is original


def test_rejects_large_save(saved):
    game, storage = saved
    storage.save_path.write_bytes(b" " * (MAX_BYTES + 1))
    with pytest.raises(StorageError):
        storage.load(game)


def test_incompatible_version_is_protected(saved):
    game, storage = saved
    storage.save(game)  # 互換性のあるバックアップがあっても読み込みを拒否する。
    raw = b'{"version": 2}'
    storage.save_path.write_bytes(raw)
    with pytest.raises(NewerVersion):
        storage.load(game)
    with pytest.raises(NewerVersion):
        storage.save(game)
    assert storage.save_path.read_bytes() == raw


@pytest.mark.parametrize("automatic", [False, True])
def test_incompatible_backup_is_protected(saved, automatic):
    game, storage = saved
    primary, backup = storage.save_files(automatic)
    storage.save(game, automatic=automatic)
    original = primary.read_bytes()
    raw = b'{"version": 2}'
    backup.write_bytes(raw)
    assert storage.load(game, automatic=automatic) is False
    with pytest.raises(NewerVersion):
        storage.save(game, automatic=automatic)
    assert primary.read_bytes() == original

    primary.unlink()
    assert storage.has_save(automatic=automatic)
    with pytest.raises(NewerVersion):
        storage.load(game, automatic=automatic)
    with pytest.raises(NewerVersion):
        storage.save(game, automatic=automatic)
    assert not primary.exists()
    assert backup.read_bytes() == raw


def test_settings_round_trip_and_rejects_invalid_value(tmp_path):
    storage = Storage(tmp_path)
    assert storage.load_settings() == Settings()
    configured = Settings(True, 2, 0)
    storage.save_settings(configured)
    assert storage.load_settings() == configured
    storage.settings_path.write_bytes(b'{"version":1,"fullscreen":false,"resolution":99}')
    with pytest.raises(StorageError):
        storage.load_settings()


def test_legacy_settings_default_to_audible_bgm(tmp_path):
    storage = Storage(tmp_path)
    storage.settings_path.write_bytes(b'{"version":1,"fullscreen":true,"resolution":2}')
    assert storage.load_settings() == Settings(True, 2, 60)


def test_legacy_save_keeps_world_progress_and_allows_spell_practice(saved):
    game, storage = saved
    data = json.loads(storage.save_path.read_bytes())
    data.pop("learning")
    data["won_battle"] = True
    data["player"]["mp"] = 0
    storage.save_path.write_text(json.dumps(data), encoding="utf-8")
    storage.load(game)
    assert game.won_battle and game.learning.level == 0 and game.player.mp == 0
    assert not game.begin_practice()
    game.met_npc = True
    game.learning.topics["intro"].step = 4
    assert game.begin_practice()
    for _ in range(3):
        assert game.act(SPARK)
    game.leave_result()
    assert game.player.hp == 36 and game.player.mp == 0
