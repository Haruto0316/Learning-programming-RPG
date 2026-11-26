"""戦闘が受け取る呪文の効果とコスト。"""

from dataclasses import dataclass

FIRE_NAME = "fire"
WIND_NAME = "wind"
ELEMENTS = (FIRE_NAME, WIND_NAME)
SPELL_LABELS = {FIRE_NAME: "火の魔法", WIND_NAME: "風の魔法"}


@dataclass(frozen=True)
class Spell:
    damage: int
    mp: int
    element: str = FIRE_NAME

    @property
    def name(self) -> str:
        return SPELL_LABELS[self.element]


SPARK = Spell(14, 4)
GUST = Spell(14, 4, WIND_NAME)
MAX_POWER = 30


def fire(power: int) -> Spell:
    return elemental_spell(FIRE_NAME, power)


def elemental_spell(element: str, power: int) -> Spell:
    if type(power) is not int or not 1 <= power <= MAX_POWER:
        raise ValueError("威力には 1〜30 の整数を指定してください。")
    return Spell(power, 2 + (power + 6) // 7, element)
