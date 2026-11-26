"""戦闘が受け取る呪文の効果とコスト。"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Spell:
    damage: int
    mp: int


SPARK = Spell(14, 4)
FIRE_NAME = "fire"
MAX_POWER = 30


def fire(power: int) -> Spell:
    if type(power) is not int or not 1 <= power <= MAX_POWER:
        raise ValueError("威力には 1〜30 の整数を指定してください。")
    return Spell(power, 2 + (power + 6) // 7)
