"""タイルマップと会話の読み込み。"""

import json
from dataclasses import dataclass
from pathlib import Path

from magic.spells import FIRE_NAME

Position = tuple[int, int]


@dataclass(frozen=True)
class NPC:
    name: str
    position: Position
    dialogue: tuple[str, ...]
    after: tuple[str, ...]


@dataclass(frozen=True)
class Enemy:
    name: str = "結界スライム"
    hp: int = 30
    hit: int = 6
    element: str = FIRE_NAME
    alternate: str = ""
    reward: int = 10
    lesson: int = 0


@dataclass(frozen=True)
class Portal:
    position: Position
    destination: str
    arrival: Position
    guard: str = ""
    lesson: int = 0


@dataclass(frozen=True)
class Guardian:
    trial: str
    position: Position
    enemy: Enemy


@dataclass(frozen=True)
class World:
    id: str
    name: str
    tiles: tuple[str, ...]
    start: Position
    npc: NPC
    encounter: Position
    enemy: Enemy = Enemy()
    exits: tuple[Portal, ...] = ()
    theme: str = "village"
    campfires: tuple[Position, ...] = ()
    guardians: tuple[Guardian, ...] = ()

    @classmethod
    def load(cls, path: Path) -> "World":
        data = json.loads(path.read_text(encoding="utf-8"))
        npc = data["npc"]
        return cls(
            data["id"], data["name"], tuple(data["tiles"]), tuple(data["start"]),
            NPC(npc["name"], tuple(npc["position"]), tuple(npc["dialogue"]), tuple(npc["after"])),
            tuple(data["encounter"]),
            Enemy(**data.get("enemy", {})),
            tuple(Portal(tuple(row["position"]), row["destination"], tuple(row["arrival"]),
                         row.get("guard", ""), row.get("lesson", 0)) for row in data.get("exits", [])),
            data.get("theme", "village"),
            tuple(tuple(position) for position in data.get("campfires", [])),
            tuple(Guardian(row["trial"], tuple(row["position"]), Enemy(**row["enemy"]))
                  for row in data.get("guardians", [])),
        )

    def walkable(self, position: Position) -> bool:
        x, y = position
        return (
            0 <= y < len(self.tiles) and 0 <= x < len(self.tiles[y])
            and self.tiles[y][x] == "." and position != self.npc.position
        )

    def near_npc(self, position: Position) -> bool:
        x, y = position
        nx, ny = self.npc.position
        return abs(x - nx) + abs(y - ny) == 1

    def near_campfire(self, position: Position) -> bool:
        x, y = position
        return any(abs(x - cx) + abs(y - cy) <= 1 for cx, cy in self.campfires)
