"""章の攻略、道具、装備、スキルの保存可能な状態。"""

from dataclasses import dataclass, field

from core.skills import SKILLS
from learning.side_quests import QUEST_TOWNS, QUESTS

ITEMS = {"herb": ("薬草", 6), "charm": ("護りの護符", 12),
         "armor": ("旅人の外套", 18), "staff": ("職人の杖", 20)}
GEAR = ("armor", "staff")
BOSS_GEAR = {
    "armor": ("星守の外套", "敵から受けるダメージを3減らします。護符と一緒に使えます。"),
    "staff": ("竜刻の杖", "杖の攻撃で与えるダメージが5増えます。"),
}
EQUIPMENT_SLOTS = (("胴体", "armor"), ("アクセサリー", "charm"), ("武器", "staff"))
ITEM_EFFECTS = {
    "herb": "薬草を使うとHPが回復します。戦闘中にも使えます。",
    "charm": "装備すると、敵の反撃で受けるダメージが1減ります。",
    "armor": "装備すると、敵の反撃で受けるダメージが1減ります。護符と一緒に使えます。",
    "staff": "装備すると、杖の攻撃で与えるダメージが2増えます。",
}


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
    gear_owned: set[str] = field(default_factory=set)
    gear_equipped: set[str] = field(default_factory=set)
    code_quests: dict[str, int] = field(default_factory=dict)
    skill_ranks: dict[str, int] = field(default_factory=dict)

    boss_gear: set[str] = field(default_factory=set)

    def gear_name(self, item: str) -> str:
        return BOSS_GEAR[item][0] if item in self.boss_gear else ITEMS[item][0]

    @property
    def protection(self) -> int:
        armor = 3 if "armor" in self.boss_gear else 1
        return int(self.charm_equipped) + (armor if "armor" in self.gear_equipped else 0)

    @property
    def staff_bonus(self) -> int:
        return (5 if "staff" in self.boss_gear else 2) if "staff" in self.gear_equipped else 0

    @property
    def boss_bonus(self) -> str:
        gear = next((item for item in GEAR if item not in self.boss_gear), None)
        if gear:
            return BOSS_GEAR[gear][0]
        return "薬草3個（持てない分は1個6G）"

    def grant_boss_bonus(self) -> str:
        for item in GEAR:
            if item not in self.boss_gear:
                self.boss_gear.add(item)
                self.gear_owned.add(item)
                state = "装備中" if item in self.gear_equipped else "アイテム一覧で装備"
                return f"{self.gear_name(item)}（{state}）"
        count = min(3, 99 - self.herbs)
        self.herbs += count
        gold = self.gold
        self.gold = min(10000, gold + (3 - count) * 6)
        return f"薬草 {count}個" + (f" ＋ {self.gold - gold}G" if count < 3 else "")

    def buy(self, item: str) -> str:
        name, price = ITEMS[item]
        if item == "charm" and self.charm_owned:
            return "護符はすでに持っています。"
        if item == "herb" and self.herbs >= 99:
            return "薬草は99個まで持てます。"
        if item in self.gear_owned:
            return f"{name}はすでに持っています。"
        if self.gold < price:
            return "所持金が足りません。"
        self.gold -= price
        if item == "herb":
            self.herbs += 1
        elif item == "charm":
            self.charm_owned = True
        else:
            self.gear_owned.add(item)
        return f"{name}を買いました。"

    def equip_gear(self, item: str) -> str:
        name = self.gear_name(item)
        if item not in self.gear_owned:
            return f"街の店で{name}を買えます。"
        if item in self.gear_equipped:
            self.gear_equipped.remove(item)
            return f"{name}を外しました。"
        self.gear_equipped.add(item)
        return f"{name}を装備しました。"

    def skill_rank(self, skill: str) -> int:
        return self.skill_ranks.get(skill, int(skill in self.skills))

    def points(self, prologue_won: bool) -> int:
        earned = int(prologue_won) + len(self.defeated) + int(self.side_reward) + sum(self.code_quests.values())
        return earned - sum(self.skill_rank(skill) for skill in self.skills)

    def learn_skill(self, skill: str, prologue_won: bool) -> str:
        definition = SKILLS[skill]
        rank = self.skill_rank(skill)
        if rank >= definition.max_rank:
            return "このスキルは最大ランクです。" if definition.max_rank > 1 else "このスキルは習得済みです。"
        parent = definition.parent
        if parent is not None and parent not in self.skills:
            return f"先に「{SKILLS[parent].name}」を習得しましょう。"
        if self.points(prologue_won) <= 0:
            return "スキルポイントが足りません。クエストをクリアすると手に入ります。"
        self.skills.add(skill)
        if definition.max_rank > 1:
            self.skill_ranks[skill] = rank + 1
            return f"「{definition.name}」がランク{rank + 1}になりました。"
        return "スキルを習得しました。"

    def to_json(self) -> dict:
        return {
            "gold": self.gold, "herbs": self.herbs, "charm_owned": self.charm_owned,
            "charm_equipped": self.charm_equipped, "side_reward": self.side_reward,
            "defeated": sorted(self.defeated), "skills": sorted(self.skills),
            "guardians_defeated": sorted(self.guardians_defeated),
            "boss_gear": sorted(self.boss_gear),
            "gear_owned": sorted(self.gear_owned), "gear_equipped": sorted(self.gear_equipped),
            "code_quests": dict(self.code_quests), "skill_ranks": dict(self.skill_ranks),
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
        for field_name, known in (("defeated", worlds), ("skills", set(SKILLS)), ("guardians_defeated", guardians),
                                  ("boss_gear", GEAR), ("gear_owned", GEAR), ("gear_equipped", GEAR)):
            values = data.get(field_name, [])
            if not isinstance(values, list) or any(type(value) is not str or value not in known for value in values):
                raise ValueError("討伐またはスキルの記録が不正です。")
            if len(values) != len(set(values)):
                raise ValueError("冒険の記録に重複があります。")
            setattr(result, field_name, set(values))
        code_quests = data.get("code_quests", {})
        if not isinstance(code_quests, dict):
            raise ValueError("コード依頼の記録が不正です。")
        for town, count in code_quests.items():
            if town not in QUESTS or type(count) is not int or not 1 <= count <= len(QUESTS[town]):
                raise ValueError("コード依頼の進み方が不正です。")
            chapter, _ = QUEST_TOWNS[town]
            if not (prologue_won if chapter == "prologue" else chapter in result.defeated):
                raise ValueError("コード依頼の街がまだ開いていません。")
        result.code_quests = dict(code_quests)
        skill_ranks = data.get("skill_ranks", {})
        if not isinstance(skill_ranks, dict) or any(
            skill not in result.skills or type(rank) is not int or not 1 <= rank <= SKILLS[skill].max_rank
            or SKILLS[skill].max_rank == 1 for skill, rank in skill_ranks.items()
        ):
            raise ValueError("スキルのランクが不正です。")
        result.skill_ranks = dict(skill_ranks)
        if (
            not result.charm_owned and (result.charm_equipped or result.side_reward)
            or not result.boss_gear.issubset(result.gear_owned) or len(result.boss_gear) > len(result.defeated)
            or not result.gear_equipped.issubset(result.gear_owned)
            or not prologue_won and result.defeated
            or "frost" in result.defeated and "archive" not in result.defeated
            or "loop-grove" in result.defeated and "frost" not in result.defeated
            or "spell-vault" in result.defeated and "loop-grove" not in result.defeated
            or "wind-tower" in result.defeated and "spell-vault" not in result.defeated
            or "familiar-garden" in result.defeated and "wind-tower" not in result.defeated
            or "echo-library" in result.defeated and "familiar-garden" not in result.defeated
            or "memory-vault" in result.defeated and "echo-library" not in result.defeated
            or "citadel-road" in result.defeated and "memory-vault" not in result.defeated
            or "demon-castle" in result.defeated and "citadel-road" not in result.defeated
            or any(SKILLS[skill].parent and SKILLS[skill].parent not in result.skills for skill in result.skills)
            or result.points(prologue_won) < 0
        ):
            raise ValueError("冒険の進み方が不正です。")
        return result
