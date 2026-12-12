"""地形変更でキャラクターや以前のセーブを取り残さないことを確認する。"""

import json
from pathlib import Path

import pygame
import pytest

from core.game import Game
from persistence.storage import Storage, StorageError
from ui.field_art import Landscape, PALETTES
from ui.view import TILE
from world.map_data import World

MAPS = Path(__file__).resolve().parents[1] / "data" / "maps"


@pytest.mark.parametrize("path", sorted(MAPS.glob("*.json")), ids=lambda path: path.stem)
def test_landscape_and_routes(path):
    world = World.load(path)
    assert world.theme in PALETTES
    landscape = Landscape(world)
    assert landscape.render(TILE).get_size() == (24 * TILE, 13 * TILE)

    # 他のマップに移動してしまう出口の先は、通路に数えない。
    exits = {portal.position for portal in world.exits}
    todo = [world.start]
    seen = set()
    while todo:
        x, y = point = todo.pop()
        if point in seen or not world.walkable(point):
            continue
        seen.add(point)
        if point not in exits:
            todo.extend([(x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)])
    assert exits.union(world.campfires) <= seen
    assert all(any(person in world.nearby_people(pos) for pos in seen - exits) for person in world.people)
    assert seen == {(x, y) for y, row in enumerate(world.tiles)
                    for x in range(len(row)) if world.walkable((x, y))}


def test_village_bridge_and_repeat_visit():
    village = World.load(MAPS / "village.json")
    art = Landscape(village)
    for x in (10, 11):
        assert art.bridge(x, 3) and village.walkable((x, 3))
        assert not village.walkable((x, 2)) and not village.walkable((x, 4))
    assert (pygame.image.tobytes(art.render(TILE), "RGB")
            == pygame.image.tobytes(Landscape(village).render(TILE), "RGB"))


def test_only_legacy_save_on_new_building_moves_to_entrance(tmp_path):
    game = Game(World.load(MAPS / "village.json"))
    game.new_game()
    game.met_npc = True
    game.player.hp -= 2
    storage = Storage(tmp_path)
    storage.save(game)
    data = json.loads(storage.save_path.read_bytes())
    data["player"].update(x=6, y=2)
    storage.save_path.write_text(json.dumps(data), encoding="utf-8")
    restored = Game(game.world)
    with pytest.raises(StorageError):
        storage.load(restored)
    del data["map_layout"]
    storage.save_path.write_text(json.dumps(data), encoding="utf-8")
    storage.load(restored)
    assert restored.player.position == game.world.start
    assert restored.player.hp == game.player.hp and restored.met_npc
    data["player"].update(x=0, y=0)
    storage.save_path.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(StorageError):
        storage.load(restored)
