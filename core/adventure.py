"""章の攻略、道具、装備、スキルの保存可能な状態。"""

from dataclasses import dataclass, field

ITEMS = {"herb": ("薬草", 6), "charm": ("護りの護符", 12)}
SKILLS = ("focus", "guard")


@dataclass
class Adventure:
    gold: int = 12
    herbs: int = 1
    charm_owned: bool = False
    charm_equipped: bool = False
    side_reward: bool = False
    defeated: set[str] = field(default_factory=set)
    skills: set[str] = field(default_factory=set)
    guardians_defeated: set[str] = field(default_factory=set)

    def buy(self, item: str) -> str:
        name, price = ITEMS[item]
        if item == "charm" and self.charm_owned:
            return "護符はすでに持っています。"
        if item == "herb" and self.herbs >= 99:
            return "薬草は99個まで持てます。"
        if self.gold < price:
            return "所持金が足りません。"
        self.gold -= price
        if item == "herb":
            self.herbs += 1
        else:
            self.charm_owned = True
        return f"{name}を買いました。"

    def points(self, prologue_won: bool) -> int:
        return int(prologue_won) + len(self.defeated) - len(self.skills)

    def learn_skill(self, skill: str, prologue_won: bool) -> str:
        if skill in self.skills:
            return "このスキルは習得済みです。"
        if skill == "guard" and "focus" not in self.skills:
            return "先に「集中」を習得しましょう。"
        if self.points(prologue_won) <= 0:
            return "スキル点が足りません。章の番人を倒すと手に入ります。"
        self.skills.add(skill)
        return "スキルを習得しました。"

    def to_json(self) -> dict:
        return {
            "gold": self.gold, "herbs": self.herbs, "charm_owned": self.charm_owned,
            "charm_equipped": self.charm_equipped, "side_reward": self.side_reward,
            "defeated": sorted(self.defeated), "skills": sorted(self.skills),
            "guardians_defeated": sorted(self.guardians_defeated),
        }

    @classmethod
    def from_json(cls, data: object, worlds: set[str], prologue_won: bool,
                  guardians: set[str] | frozenset[str] = frozenset()) -> "Adventure":
        if not isinstance(data, dict):
            raise ValueError("冒険の記録の形式が不正です。")
        result = cls()
        for field_name, limit in (("gold", 10000), ("herbs", 99)):
            value = data.get(field_name, getattr(result, field_name))
            if type(value) is not int or not 0 <= value <= limit:
                raise ValueError("道具や所持金の記録が不正です。")
            setattr(result, field_name, value)
        for field_name in ("charm_owned", "charm_equipped", "side_reward"):
            value = data.get(field_name, False)
            if type(value) is not bool:
                raise ValueError("装備の記録が不正です。")
            setattr(result, field_name, value)
        for field_name, known in (("defeated", worlds), ("skills", set(SKILLS)), ("guardians_defeated", guardians)):
            values = data.get(field_name, [])
            if not isinstance(values, list) or any(type(value) is not str or value not in known for value in values):
                raise ValueError("討伐またはスキルの記録が不正です。")
            if len(values) != len(set(values)):
                raise ValueError("冒険の記録に重複があります。")
            setattr(result, field_name, set(values))
        if (
            not result.charm_owned and (result.charm_equipped or result.side_reward)
            or not prologue_won and result.defeated
            or "frost" in result.defeated and "archive" not in result.defeated
            or "loop-grove" in result.defeated and "frost" not in result.defeated
            or "spell-vault" in result.defeated and "loop-grove" not in result.defeated
            or "guard" in result.skills and "focus" not in result.skills
            or result.points(prologue_won) < 0
        ):
            raise ValueError("冒険の進み方が不正です。")
        return result
