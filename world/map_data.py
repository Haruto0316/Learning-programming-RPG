"""タイルマップと会話の読み込み。"""

import json
from dataclasses import dataclass
from pathlib import Path

Position = tuple[int, int]


@dataclass(frozen=True)
class NPC:
    name: str
    position: Position
    dialogue: tuple[str, ...]
    after: tuple[str, ...]


@dataclass(frozen=True)
class World:
    id: str
    name: str
    tiles: tuple[str, ...]
    start: Position
    npc: NPC
    encounter: Position

    @classmethod
    def load(cls, path: Path) -> "World":
        data = json.loads(path.read_text(encoding="utf-8"))
        npc = data["npc"]
        return cls(
            data["id"], data["name"], tuple(data["tiles"]), tuple(data["start"]),
            NPC(npc["name"], tuple(npc["position"]), tuple(npc["dialogue"]), tuple(npc["after"])),
            tuple(data["encounter"]),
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
