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
    merchant: bool = False
    quest_board: bool = False

    @classmethod
    def load(cls, data: dict) -> "NPC":
        return cls(data["name"], tuple(data["position"]), tuple(data["dialogue"]),
                   tuple(data.get("after", data["dialogue"])), data.get("merchant", False), data.get("quest_board", False))


@dataclass(frozen=True)
class Enemy:
    name: str = "結界スライム"
    hp: int = 30
    hit: int = 6
    element: str = FIRE_NAME
    alternate: str = ""
    reward: int = 10
    lesson: int = 0
    greeting: str = ""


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
    available_after_clear: bool = False


@dataclass(frozen=True)
class World:
    id: str
    name: str
    tiles: tuple[str, ...]
    start: Position
    npc: NPC
    encounter: Position | None
    enemy: Enemy = Enemy()
    exits: tuple[Portal, ...] = ()
    theme: str = "village"
    campfires: tuple[Position, ...] = ()
    guardians: tuple[Guardian, ...] = ()
    residents: tuple[NPC, ...] = ()
    study: Position | None = None
    companion: Enemy | None = None

    @property
    def people(self) -> tuple[NPC, ...]:
        return (self.npc, *self.residents)

    @classmethod
    def load(cls, path: Path) -> "World":
        data = json.loads(path.read_text(encoding="utf-8"))
        return cls(
            data["id"], data["name"], tuple(data["tiles"]), tuple(data["start"]),
            NPC.load(data["npc"]),
            tuple(data["encounter"]) if "encounter" in data else None,
            Enemy(**data.get("enemy", {})),
            tuple(Portal(tuple(row["position"]), row["destination"], tuple(row["arrival"]),
                         row.get("guard", ""), row.get("lesson", 0)) for row in data.get("exits", [])),
            data.get("theme", "village"),
            tuple(tuple(position) for position in data.get("campfires", [])),
            tuple(Guardian(row["trial"], tuple(row["position"]), Enemy(**row["enemy"]), row.get("available_after_clear", False))
                  for row in data.get("guardians", [])),
            tuple(NPC.load(row) for row in data.get("residents", [])),
            tuple(data["study"]) if "study" in data else None,
            Enemy(**data["companion"]) if "companion" in data else None,
        )

    def walkable(self, position: Position) -> bool:
        x, y = position
        return (
            0 <= y < len(self.tiles) and 0 <= x < len(self.tiles[y])
            and self.tiles[y][x] == "." and all(position != person.position for person in self.people)
        )

    def near_npc(self, position: Position) -> bool:
        return bool(self.nearby_people(position))

    def nearby_people(self, position: Position) -> tuple[NPC, ...]:
        x, y = position
        return tuple(person for person in self.people
                     if abs(x - person.position[0]) + abs(y - person.position[1]) == 1)

    def near_campfire(self, position: Position) -> bool:
        x, y = position
        return any(abs(x - cx) + abs(y - cy) <= 1 for cx, cy in self.campfires)
