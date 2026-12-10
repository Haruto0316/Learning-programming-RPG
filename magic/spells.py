"""戦闘が受け取る呪文の効果とコスト。"""

from dataclasses import dataclass

FIRE_NAME = "fire"
WIND_NAME = "wind"
WATER_NAME = "water"
ELEMENT_NAMES = {FIRE_NAME: "火", WATER_NAME: "水", WIND_NAME: "風"}
ELEMENTS = tuple(ELEMENT_NAMES)
SPELL_LABELS = {element: f"{name}の魔法" for element, name in ELEMENT_NAMES.items()}
CHAPTER_REWARDS = ((WIND_NAME,), (WATER_NAME,))

ADVANTAGE = {FIRE_NAME: WIND_NAME, WIND_NAME: WATER_NAME, WATER_NAME: FIRE_NAME}
COUNTER = {defender: attack for attack, defender in ADVANTAGE.items()}


def damage_factor(attack: str, defender: str) -> int:
    """0.5倍単位の倍率。整数でダメージを計算できる。"""
    if ADVANTAGE.get(attack) == defender:
        return 3
    if ADVANTAGE.get(defender) == attack:
        return 1
    return 2


def element_unlock_hint(element: str) -> str:
    if element == FIRE_NAME:
        return "火は「はじめての火花」を学ぶと使えます。"
    chapter = next(index for index, reward in enumerate(CHAPTER_REWARDS) if element in reward)
    name = "序章" if chapter == 0 else f"第{chapter}章"
    return f"{ELEMENT_NAMES[element]}は{name}をクリアすると使えます。"


@dataclass(frozen=True)
class Spell:
    damage: int
    mp: int
    element: str = FIRE_NAME
    target: int | None = None

    @property
    def name(self) -> str:
        return SPELL_LABELS[self.element]


SPARK = Spell(14, 4)
MAX_POWER = 30
# 以前の版で作った保存枠の表示を読み込むための上限。
MAX_COMBAT_POWER = 42


def fire(power: int) -> Spell:
    return elemental_spell(FIRE_NAME, power)


def elemental_spell(element: str, power: int, target: int | None = None) -> Spell:
    if element not in ELEMENTS:
        raise ValueError("魔法の属性は火（fire）、水（water）、風（wind）です。")
    if type(power) is not int or not 1 <= power <= MAX_POWER:
        raise ValueError("威力には 1〜30 の整数を指定してください。")
    return Spell(power, 2 + (power + 6) // 7, element, target)
