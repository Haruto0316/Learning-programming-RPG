"""スキルの効果、解放条件、表示順。"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Skill:
    name: str
    effect: str
    parent: str | None
    branch: str
    position: tuple[int, int]
    max_rank: int = 1
    hp: int = 0
    mp: int = 0


SKILLS = {
    "focus": Skill("集中", "魔法1回ごとに消費MPを1減らします。最低1MPは使います。", None, "魔法", (409, 538)),
    "guard": Skill("護身", "防御を選んだとき、受けるダメージを1減らします。", "focus", "守り", (232, 448)),
    "brace": Skill("踏ん張り", "敵の強い反撃で受けるダメージを1減らします。", "guard", "守り", (232, 366)),
    "balm": Skill("薬草の手当て", "薬草1個で回復するHPが18から24に増えます。", "brace", "守り", (232, 284)),
    "flow": Skill("息を整える", "防御で回復するMPが2から3に増えます。", "focus", "魔法", (409, 448)),
    "chain": Skill("連続詠唱", "1ターンに魔法を続けて使うと、2発目以降の消費MPをさらに1減らします。", "flow", "魔法", (409, 366)),
    "edge": Skill("属性の心得", "有利な属性で攻撃すると、魔法1回ごとにダメージを2追加します。", "chain", "魔法", (409, 284)),
    "staff": Skill("杖の練習", "通常戦で杖のダメージを1増やします。BOSS戦では杖で攻撃できません。", "focus", "旅", (587, 448)),
    "bounty": Skill("討伐の報酬", "旅の戦闘で敵を倒すと、報酬が2G増えます。", "staff", "旅", (587, 366)),
    # 旧セーブの終点3つのランクをそのまま引き継ぐ。
    "vigor": Skill("最大HPアップ", "1ランクごとに最大HPが3増えます。", "balm", "守り", (232, 202), 10, hp=3),
    "potency": Skill("最大MPアップ", "1ランクごとに最大MPが2増えます。", "edge", "魔法", (409, 202), 10, mp=2),
    "fortune": Skill("HP・MPアップ", "1ランクごとに最大HPと最大MPが1ずつ増えます。", "bounty", "旅", (587, 284), 10, hp=1, mp=1),
}
