"""戦闘が受け取る呪文の効果とコスト。"""

from dataclasses import dataclass, replace

FIRE_NAME = "fire"
WIND_NAME = "wind"
ELEMENT_NAMES = {FIRE_NAME: "火", "ice": "氷", WIND_NAME: "風", "lightning": "雷",
                 "light": "光", "rock": "岩", "dark": "闇", "water": "水"}
ELEMENTS = tuple(ELEMENT_NAMES)
SPELL_LABELS = {element: f"{name}の魔法" for element, name in ELEMENT_NAMES.items()}
CHAPTER_REWARDS = (("ice", WIND_NAME), ("lightning", "rock", "water"), ("light", "dark"))

# 得意と苦手を1つずつにする。左隣が右隣に有利。
_MATCHUP_RING = (WIND_NAME, FIRE_NAME, "ice", "rock", "lightning", "water", "light", "dark")
ADVANTAGE = dict(zip(_MATCHUP_RING, _MATCHUP_RING[1:] + _MATCHUP_RING[:1]))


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

    @property
    def name(self) -> str:
        return SPELL_LABELS[self.element]


BASIC_SPELLS = {element: Spell(14, 4, element) for element in ELEMENTS}
SPARK = BASIC_SPELLS[FIRE_NAME]
GUST = BASIC_SPELLS[WIND_NAME]
MAX_POWER = 30
POWER_PER_FUNCTION = 3
MAX_FUNCTION_BONUS = 4
MAX_COMBAT_POWER = MAX_POWER + POWER_PER_FUNCTION * MAX_FUNCTION_BONUS


def combat_spell(spell: Spell, function_count: int) -> Spell:
    bonus = min(MAX_FUNCTION_BONUS, max(0, function_count - 1))
    return replace(spell, damage=spell.damage + POWER_PER_FUNCTION * bonus, mp=spell.mp + bonus) if bonus else spell


def fire(power: int) -> Spell:
    return elemental_spell(FIRE_NAME, power)


def elemental_spell(element: str, power: int) -> Spell:
    if element not in ELEMENTS:
        raise ValueError("指定できる魔法の属性は8種類です。")
    if type(power) is not int or not 1 <= power <= MAX_POWER:
        raise ValueError("威力には 1〜30 の整数を指定してください。")
    return Spell(power, 2 + (power + 6) // 7, element)
