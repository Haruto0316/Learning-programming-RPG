"""スキルの効果、解放条件、表示順。"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Skill:
    name: str
    effect: str
    parent: str | None
    branch: str
    position: tuple[int, int]


SKILLS = {
    "focus": Skill("集中", "魔法1回ごとに消費MPを1減らします。最低1MPは使います。", None, "魔法", (409, 538)),
    "guard": Skill("護身", "防御を選んだとき、受けるダメージを1減らします。", "focus", "守り", (232, 430)),
    "brace": Skill("踏ん張り", "敵の強い反撃で受けるダメージを1減らします。", "guard", "守り", (232, 316)),
    "balm": Skill("薬草の手当て", "薬草1個で回復するHPが18から24に増えます。", "brace", "守り", (232, 202)),
    "flow": Skill("息を整える", "防御で回復するMPが2から3に増えます。", "focus", "魔法", (409, 430)),
    "chain": Skill("連続詠唱", "1ターンに魔法を続けて使うと、2発目以降の消費MPをさらに1減らします。", "flow", "魔法", (409, 316)),
    "edge": Skill("属性の心得", "有利な属性で攻撃すると、魔法1回ごとにダメージを2追加します。", "chain", "魔法", (409, 202)),
    "staff": Skill("杖の練習", "杖のダメージを1増やします。回数と削れるHPの上限はそのままです。", "focus", "旅", (587, 430)),
    "bounty": Skill("討伐の報酬", "旅の戦闘で敵を倒すと、報酬が2G増えます。", "staff", "旅", (587, 316)),
}
