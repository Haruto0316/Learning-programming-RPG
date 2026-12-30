"""Pygame に依存しないフィールド・会話・ターン進行。"""

from dataclasses import dataclass, field
from enum import Enum, auto

from core.adventure import MAX_HP, MAX_MP, Adventure
from interpreter.evaluator import LESSON_TITLES, Outcome
from learning.battle_trials import BOSS_TRIALS, TRIALS, Trial, boss_answer_key
from learning.lessons import COMPLETED_STEP
from learning.progress import LESSON_IDS, LearningProgress
from learning.side_quests import QUEST_TOWNS, QUESTS
from magic.spells import CHAPTER_REWARDS, ELEMENTS, FIRE_NAME, Spell, damage_factor, element_unlock_hint
from world.map_data import Enemy, Guardian, NPC, Position, World

ENEMY_MAX_HP = Enemy().hp
STAFF_DAMAGE = 5
MAX_STAFF_ATTACKS = 3
STARTING_SPELL_SLOTS = 3
CHAPTER_AREAS = ("archive", "frost", "loop-grove", "spell-vault", "wind-tower", "familiar-garden", "echo-library", "memory-vault",
                 "citadel-road", "demon-castle")
TOWN_AREAS = tuple(QUEST_TOWNS)
LEGACY_PROLOGUE_TRIALS = ("print", "cast")


class Scene(Enum):
    TITLE = auto()
    FIELD = auto()
    DIALOGUE = auto()
    BOSS_OFFER = auto()
    BATTLE = auto()
    RESULT = auto()
    PAUSE = auto()
    SETTINGS = auto()
    BATTLE_LESSON = auto()
    SHOP = auto()
    INVENTORY = auto()
    SKILLS = auto()
    QUESTS = auto()
    CODE_QUEST = auto()
    DEVELOPER = auto()
    CODE_EDITOR = auto()
    BUILDER = auto()
    INTRO = auto()
    TUTORIAL = auto()


class Action(Enum):
    ATTACK = "杖で攻撃"
    GUARD = "防御（MP +2）"
    FLEE = "逃げる"
    HERB = "薬草を使う"
    ANALYZE = "敵を調べる"


@dataclass
class Player:
    position: Position
    hp: int = MAX_HP
    mp: int = MAX_MP
    facing: Position = (0, 1)


@dataclass
class Battle:
    enemy_hp: int = ENEMY_MAX_HP
    turn: int = 1
    messages: list[str] = field(default_factory=list)
    retreat_position: Position | None = None
    staff_attacks: int = 0
    enemy: Enemy = Enemy()
    guardian_id: str = ""
    trials: tuple[Trial, ...] = ()
    trial_index: int = 0
    ward: bool = False
    show_hint: bool = False
    analyzed: bool = False
    last_spell_damage: int | None = None
    spell_output: str = ""
    effects: tuple[str, ...] = ()
    effect_ms: int = 0
    companion: Enemy | None = None
    companion_hp: int = 0
    effect_targets: tuple[int, ...] = ()
    is_boss: bool = False
    limited: bool = False
    mistakes: int = 0
    bonus: str = ""

    @property
    def gate_hp(self) -> int:
        if self.is_boss and self.trial_index < len(self.trials):
            return self.enemy.hp * (3 - self.trial_index) // 4
        return 0

    @property
    def at_gate(self) -> bool:
        return self.gate_hp > 0 and self.enemy_hp == self.gate_hp

    @property
    def hint_available(self) -> bool:
        return not self.is_boss or self.mistakes >= 2

    @property
    def gate_status(self) -> str:
        attempts = f"あと{3 - self.mistakes}回" if self.limited else "回数無制限"
        return f"残りHP {75 - 25 * self.trial_index}% の試練  {self.trial_index + 1}/3　{attempts}"

    def damage_target(self, target: int, amount: int) -> int:
        if target == 1:
            dealt = min(amount, self.enemy_hp - self.gate_hp)
            self.enemy_hp -= dealt
        else:
            dealt = min(amount, self.companion_hp)
            self.companion_hp -= dealt
        return dealt

    @property
    def active_target(self) -> int:
        return 2 if self.enemy_hp <= 0 and self.companion_hp > 0 else 1

    @property
    def active_enemy(self) -> Enemy:
        return self.companion if self.active_target == 2 and self.companion is not None else self.enemy

    def target_hp(self, target: int) -> int:
        return self.enemy_hp if target == 1 else self.companion_hp

    def target_element(self, target: int) -> str:
        enemy = self.companion if target == 2 and self.companion is not None else self.enemy
        return enemy.alternate if self.turn % 2 == 0 and enemy.alternate else enemy.element

    def target_error(self, spells: tuple[Spell, ...]) -> str:
        for spell in spells:
            target = spell.target
            if target is None:
                continue
            if type(target) is not int or target not in (1, 2) or (target == 2 and self.companion is None):
                return f"敵{target}はこの戦闘にいません。"
            if self.target_hp(target) <= 0:
                return f"敵{target}はもう倒れています。残っている敵を選びましょう。"
        return ""

    @property
    def trial(self) -> Trial | None:
        if self.is_boss and not self.at_gate:
            return None
        return self.trials[self.trial_index] if self.trial_index < len(self.trials) else None

    @property
    def element(self) -> str:
        return self.target_element(self.active_target)

    @property
    def visible_name(self) -> str:
        return self.active_enemy.name if self.analyzed else "敵"


class Game:
    def __init__(self, world: World, extra_worlds: tuple[World, ...] = ()) -> None:
        self.world = world
        self.home = world
        self.worlds = {area.id: area for area in (world, *extra_worlds)}
        self.scene = Scene.TITLE
        self.player = Player(world.start)
        self.met_npc = False
        self.won_battle = False
        self.battle: Battle | None = None
        self.dialogue: tuple[str, ...] = ()
        self.speaker: NPC | None = None
        self.dialogue_index = 0
        self.result = ""
        self.result_won = False
        self.result_unlocks: tuple[str, ...] = ()
        self.result_quest = ""
        self.field_message = ""
        self.learning = LearningProgress()
        self.adventure = Adventure()
        self.debug_elements = False
        self.debug_infinite_mp = False
        self.practice_stats: tuple[int, int] | None = None
        self.study_retreat: Position | None = None

    def restore_health_and_mana(self) -> None:
        self.player.hp, self.player.mp = self.adventure.max_hp, self.adventure.max_mp

    def learn_skill(self, key: str) -> str:
        hp, mp = self.adventure.max_hp, self.adventure.max_mp
        message = self.adventure.learn_skill(key, self.won_battle)
        self.player.hp += self.adventure.max_hp - hp
        self.player.mp += self.adventure.max_mp - mp
        return message

    def new_game(self) -> None:
        self.resume(Player(self.home.start), False, False, world_id=self.home.id)

    def resume(self, player: Player, met_npc: bool, won_battle: bool, learning: LearningProgress | None = None,
               world_id: str | None = None, adventure: Adventure | None = None) -> None:
        self.world = self.worlds[world_id] if world_id is not None else self.home
        self.player = player
        self.met_npc = met_npc
        self.won_battle = won_battle
        self.learning = learning if learning is not None else LearningProgress()
        self.adventure = adventure if adventure is not None else Adventure()
        self.debug_elements = False
        self.field_message = ""
        self.practice_stats = None
        self.study_retreat = None
        self.battle = None
        self.scene = Scene.FIELD

    @property
    def area_cleared(self) -> bool:
        return self.won_battle if self.world == self.home else self.world.id in self.adventure.defeated

    @property
    def can_rematch(self) -> bool:
        area = self.world.id
        return area in CHAPTER_AREAS and area in self.adventure.defeated and area not in self.adventure.boss_gear

    @property
    def remaining_guardians(self) -> tuple[Guardian, ...]:
        cleared = self.area_cleared
        return tuple(guardian for guardian in self.world.guardians
                     if (not cleared or guardian.available_after_clear)
                     and f"{self.world.id}:{guardian.trial}" not in self.adventure.guardians_defeated)

    @property
    def training_guardian(self) -> Guardian | None:
        if not self.world.guardians or self.area_cleared:
            return None
        first = self.world.guardians[0]
        return first if self.learning.level + 1 == first.enemy.lesson else None

    @property
    def study_position(self) -> Position | None:
        return self.world.study if not self.won_battle or self.learning.level < 1 else None

    @property
    def finished(self) -> bool:
        return CHAPTER_AREAS[-1] in self.adventure.defeated

    @property
    def spell_slot_count(self) -> int:
        return STARTING_SPELL_SLOTS + sum(area in self.adventure.defeated for area in CHAPTER_AREAS)

    @property
    def unlocked_elements(self) -> tuple[str, ...]:
        if self.debug_elements:
            return ELEMENTS
        clears = (self.won_battle, "archive" in self.adventure.defeated)
        return (FIRE_NAME, *(element for cleared, reward in zip(clears, CHAPTER_REWARDS) if cleared for element in reward))

    def objective(self) -> str:
        if self.scene == Scene.BATTLE_LESSON:
            if self.battle is None:
                return "朝市の街や封印書庫へ進む" if self.won_battle else "本のアイコンでコードの問題を解く"
            return "最初の敵との戦闘で、新しいコードを練習する"
        if self.battle is not None:
            if self.scene == Scene.RESULT:
                return "戦闘結果を確認する"
            if self.battle.at_gate:
                return self.battle.gate_status
            if self.battle.trial:
                return f"コード問題を解いて{self.battle.visible_name}の盾を外す"
            return f"{self.battle.visible_name}を倒す" if self.practice_stats is None else "詠唱を練習する"
        if not self.met_npc:
            return "村で記録係ミラに話しかける"
        if self.study_position is not None:
            return "「練習」と書かれた本の場所に行き、コードの問題に合格する"
        if self.training_guardian is not None:
            return "「練習」と書かれたモンスターの場所に行き、コードを試す"
        if self.remaining_guardians and self.learning.level >= self.remaining_guardians[0].enemy.lesson:
            if self.area_cleared:
                return f"{self.world.name}で追加されたコード問題に挑戦できる"
            return f"{self.world.name}の結界を守る魔物を倒す（残り{len(self.remaining_guardians)}体）"
        if not self.won_battle:
            return "東の結界でBOSSを倒す"
        if self.finished:
            return "魔王を倒した。王国の復旧で、王国の暮らしを取り戻そう"
        if "citadel-road" in self.adventure.defeated:
            return "魔王を倒す" if self.world.id == "demon-castle" else "王都への街道の東から魔王の城へ進む"
        if "memory-vault" in self.adventure.defeated:
            if self.world.id == "citadel-road":
                return "王都を塞ぐ巨像を倒す"
            if self.world.id == "harbor-town":
                return "港町で旅支度をして、東から王都への街道へ進む"
            return "水晶庫の東から記録の港町へ進む"
        if "echo-library" in self.adventure.defeated:
            if self.world.id == "memory-vault":
                return "記憶の水晶庫のBOSSを倒す"
            if self.world.id == "crystal-town":
                return "街で旅支度をして、東から記憶の水晶庫へ進む"
            return "反響の書院の東から水晶の街へ進む"
        if "familiar-garden" in self.adventure.defeated:
            return ("反響の書院のBOSSを倒す" if self.world.id == "echo-library" else
                    "星灯りの庭の東から反響の書院へ進む")
        if "wind-tower" in self.adventure.defeated:
            return ("星灯りの庭のBOSSを倒す" if self.world.id == "familiar-garden" else
                    "風鳴りの塔の東から星灯りの庭へ進む")
        if "spell-vault" in self.adventure.defeated:
            if self.world.id == "wind-tower":
                return "風鳴りの塔のBOSSを倒す"
            if self.world.id == "forge-town":
                return "街で旅支度をして、東から風鳴りの塔へ進む"
            return "工房の東にある灯火の街から風鳴りの塔へ進む"
        if "loop-grove" in self.adventure.defeated:
            return ("魔法の工房のBOSSを倒す" if self.world.id == "spell-vault" else
                    "こだまの森の東から魔法の工房へ進む")
        if "frost" in self.adventure.defeated:
            if self.world.id == "canal-town":
                return "街で旅支度をして、東からこだまの森へ進む"
            if self.world.id != "loop-grove":
                return "氷の回廊の東から水路の街へ進む"
            return "こだまの森のBOSSを倒す"
        if "archive" not in self.adventure.defeated:
            if self.world.id == "archive":
                return "封印書庫のBOSSを倒す"
            if self.world.id == "dawn-town":
                return "朝市の街で依頼を受ける。次の章へは村経由で封印書庫へ"
            return "東の出口から朝市の街か封印書庫へ進む"
        if self.world.id == "frost":
            return "氷の回廊のBOSSを倒す"
        if self.world == self.home:
            return "村の東の出口から封印書庫へ進む"
        return "封印書庫の東の出口から氷の回廊へ進む"

    @property
    def chapter(self) -> str:
        if self.finished:
            return "最終章クリア"
        if "citadel-road" in self.adventure.defeated:
            return "最終章・魔王の城"
        if "memory-vault" in self.adventure.defeated:
            return "第9章・王都への街道"
        if "echo-library" in self.adventure.defeated:
            return "第8章・記憶の水晶庫"
        if "familiar-garden" in self.adventure.defeated:
            return "第7章・反響の書院"
        if "wind-tower" in self.adventure.defeated:
            return "第6章・星灯りの庭"
        if "spell-vault" in self.adventure.defeated:
            return "第5章・風鳴りの塔"
        if "loop-grove" in self.adventure.defeated:
            return "第4章・魔法の工房"
        if "frost" in self.adventure.defeated:
            return "第3章・こだまの森"
        if "archive" in self.adventure.defeated:
            return "第2章・氷の回廊"
        return "第1章・封印書庫" if self.won_battle else "序章・旅立ちの村"

    def move(self, dx: int, dy: int) -> None:
        if self.scene != Scene.FIELD or abs(dx) + abs(dy) != 1:
            return
        self.player.facing = (dx, dy)
        self.field_message = ""
        x, y = self.player.position
        target = (x + dx, y + dy)
        if not self.world.walkable(target):
            return
        portal = next((link for link in self.world.exits if link.position == target), None)
        if portal is not None and portal.destination in self.worlds:
            if ((portal.guard == "prologue" and not self.won_battle)
                or (portal.guard not in ("", "prologue") and portal.guard not in self.adventure.defeated)):
                self.field_message = ("マップの「練習」でコードの問題に合格すると、この出口が開きます。"
                                      if portal.guard == "prologue" else "番人を倒すと、この出口が開きます。")
                return
            if self.learning.level < portal.lesson:
                self.field_message = f"マップの「練習」で「{LESSON_TITLES[portal.lesson - 1]}」に合格すると、先へ進めます。"
                return
            self.world = self.worlds[portal.destination]
            self.player.position = portal.arrival
            return
        if target == self.study_position:
            self.study_retreat = self.player.position
            self.player.position = target
            self.scene = Scene.BATTLE_LESSON
            self.met_npc = True
            return
        guardian = next((entry for entry in self.remaining_guardians if entry.position == target), None)
        boss = target == self.world.encounter and (not self.area_cleared or self.can_rematch)
        if boss and not self.area_cleared and self.remaining_guardians:
            self.field_message = f"BOSSの結界が閉じている。守護モンスターは残り{len(self.remaining_guardians)}体です。"
            return
        if guardian is not None or boss:
            enemy = guardian.enemy if guardian is not None else self.world.enemy
            training = guardian is not None and guardian == self.training_guardian
            if self.learning.level < enemy.lesson and not training:
                lesson = LESSON_TITLES[enemy.lesson - 1]
                self.field_message = f"「練習」と書かれたモンスターと「{lesson}」を練習してから挑戦しましょう。"
                return
            trials = (TRIALS[guardian.trial],) if guardian is not None else (
                BOSS_TRIALS[self.world.id] if self.world.guardians else ())
            self.battle = Battle(enemy_hp=enemy.hp, messages=["敵が現れた！"],
                                 retreat_position=(x, y), enemy=enemy, trials=trials,
                                 guardian_id=f"{self.world.id}:{guardian.trial}" if guardian else "",
                                 companion=self.world.companion if boss else None,
                                 companion_hp=self.world.companion.hp if boss and self.world.companion else 0,
                                 is_boss=boss and self.world != self.home)
            self.scene = Scene.BATTLE_LESSON if training else Scene.BATTLE
            if boss and trials:
                self.scene = Scene.BOSS_OFFER
            if training:
                self.met_npc = True
        self.player.position = target

    def choose_boss_mode(self, *, limited: bool) -> None:
        if self.scene == Scene.BOSS_OFFER and self.battle:
            self.battle.limited = limited or self.can_rematch
            self.battle.messages = ["HP 75%・50%・25% で試練開始！"]
            self.scene = Scene.BATTLE

    def begin_practice(self) -> bool:
        if self.scene != Scene.FIELD or self.world != self.home or not self.won_battle or self.learning.level < 1:
            return False
        self.practice_stats = (self.player.hp, self.player.mp)
        self.restore_health_and_mana()
        self.battle = Battle(messages=["詠唱の練習を始めよう。"])
        self.scene = Scene.BATTLE
        return True

    def talk(self, person: NPC | None = None) -> None:
        if self.scene != Scene.FIELD:
            return
        nearby = self.world.nearby_people(self.player.position)
        if not nearby or (person is not None and person not in nearby):
            return
        x, y = self.player.position
        dx, dy = self.player.facing
        self.speaker = person or next((npc for npc in nearby if npc.position == (x + dx, y + dy)), nearby[0])
        if self.speaker.merchant:
            self.scene = Scene.SHOP
            return
        if self.speaker.quest_board and self.world.id in QUESTS:
            cleared = self.adventure.code_quests.get(self.world.id, 0)
            if cleared == len(QUESTS[self.world.id]):
                self.dialogue = self.speaker.after
            else:
                self.dialogue = (self.speaker.dialogue[cleared],)
            self.dialogue_index = 0
            self.scene = Scene.DIALOGUE
            return
        self.met_npc = True
        self.dialogue = self.speaker.after if self.area_cleared and self.study_position is None else self.speaker.dialogue
        self.dialogue_index = 0
        self.scene = Scene.DIALOGUE

    def rest_at_campfire(self) -> bool:
        if self.scene != Scene.FIELD or not self.world.near_campfire(self.player.position):
            return False
        self.restore_health_and_mana()
        return True

    def advance_dialogue(self) -> None:
        self.dialogue_index += 1
        if self.dialogue_index >= len(self.dialogue):
            if self.speaker and self.speaker.quest_board and self.world.id in QUESTS:
                self.scene = Scene.CODE_QUEST
            else:
                self.scene = Scene.FIELD

    def leave_battle_lesson(self) -> None:
        if self.scene != Scene.BATTLE_LESSON:
            return
        retreat = self.battle.retreat_position if self.battle is not None else self.study_retreat
        self.player.position = retreat or self.world.start
        self.study_retreat = None
        self.leave_result()

    def complete_prologue_study(self) -> None:
        self.result = "序章クリア！"
        self.result_quest = ""
        self.result_unlocks = ()
        if self.won_battle:
            return
        before = self.unlocked_elements
        self.won_battle = True
        # Preserve the original chapter's gold, including rewards already earned in older saves.
        old_guardians = sum(f"{self.home.id}:{trial}" in self.adventure.guardians_defeated for trial in LEGACY_PROLOGUE_TRIALS)
        self.adventure.gold = min(10000, self.adventure.gold + 16 - 3 * old_guardians)
        self.result_quest = "メインクエ達成  はじめての火花"
        self.result_unlocks = tuple(element for element in self.unlocked_elements if element not in before)

    def answer_trial(self, outcome: Outcome, source: str = "") -> bool:
        battle = self.battle
        if self.scene != Scene.BATTLE or battle is None or battle.trial is None:
            return False
        if not battle.trial.accepts(outcome, battle.element):
            if battle.at_gate:
                battle.mistakes += 1
                if battle.limited and battle.mistakes >= 3:
                    self.fail_boss_trial(battle)
            return False
        if source:
            key = battle.guardian_id or boss_answer_key(self.world.id, battle.trial_index)
            self.learning.answers[key] = source
        battle.trial_index += 1
        battle.mistakes = 0
        battle.show_hint = False
        battle.ward = True
        if battle.is_boss:
            battle.messages = ["正解！ 次の反撃を1回防げます。"]
            return True
        battle.messages = ["正解！ 次の反撃を1回防げます。",
                           "敵の盾が外れました！" if battle.trial is None else "次のコード問題に進みます。"]
        return True

    def fail_boss_trial(self, battle: Battle) -> None:
        battle.trial_index += 1
        battle.mistakes = 0
        battle.show_hint = battle.ward = False
        damage = max(1, battle.enemy.hit * 2 - self.adventure.protection)
        battle.effects, battle.effect_targets, battle.effect_ms = ("counter",), (1,), 0
        battle.last_spell_damage = None
        battle.spell_output = ""
        battle.messages = [f"3回失敗！ BOSSの強攻撃で {damage} ダメージ！"]
        self.take_damage(damage)

    @property
    def guard_mp(self) -> int:
        return 2 + int("flow" in self.adventure.skills)

    @property
    def herb_healing(self) -> int:
        return 18 + 6 * int("balm" in self.adventure.skills)

    def act(self, action: Action | Spell | tuple[Spell, ...], *, summoned: bool = False, analysis_cost: int = 0,
            function_count: int = 1, efficient: bool = False, spell_output: str = "") -> bool:
        battle = self.battle
        if self.scene != Scene.BATTLE or battle is None:
            return False
        if action == Action.FLEE:
            if battle.retreat_position is not None:
                x, y = self.player.position
                previous_x, previous_y = battle.retreat_position
                self.player.position = battle.retreat_position
                self.player.facing = (previous_x - x, previous_y - y)
            self.leave_result()
            return True
        if battle.at_gate:
            battle.messages = ["試練の間は敵も動きません。コード問題に答えましょう。"]
            return False
        spells = action if isinstance(action, tuple) else (action,) if isinstance(action, Spell) else ()
        if isinstance(action, tuple) and not spells:
            return False
        if battle.trial is not None and (spells or action == Action.ATTACK):
            battle.messages = ["敵は盾で守られています。コード問題を解きましょう。"]
            return False
        if target_error := battle.target_error(spells):
            battle.messages = [target_error]
            return False
        cost = self.payable_mp(self.spell_cost(spells, function_count, efficient=efficient) + analysis_cost)
        if cost > self.player.mp:
            battle.messages = ["MPが足りない。防御で回復しよう。"]
            return False
        locked = next((spell.element for spell in spells if spell.element not in self.unlocked_elements), None)
        if locked is not None:
            battle.messages = [element_unlock_hint(locked) if locked in ELEMENTS else "この属性は使えません。"]
            return False

        damage = 0
        effects = ["summon"] if summoned and spells else []
        target = battle.active_target
        effect_targets = [target] if summoned and spells else []
        if action == Action.ATTACK:
            if battle.is_boss:
                battle.messages = ["BOSS戦では杖で攻撃できません。cast() で魔法を使おう。"]
                return False
            if battle.staff_attacks >= MAX_STAFF_ATTACKS:
                battle.messages = ["杖攻撃は1戦で3回まで。魔法で攻撃しよう。"]
                return False
            power = STAFF_DAMAGE + self.adventure.staff_bonus + int("staff" in self.adventure.skills)
            damage = min(power, battle.target_hp(target) - (battle.active_enemy.hp + 1) // 2)
            if damage <= 0:
                message = "杖で削れるのは敵HPの半分まで。" if battle.analyzed else "杖ではこれ以上削れない。"
                battle.messages = [message + "魔法で攻撃しよう。"]
                return False
            battle.staff_attacks += 1
            effects.append("staff")
            effect_targets.append(target)

        battle.messages = []
        battle.last_spell_damage = None
        battle.spell_output = spell_output if spells else ""
        if action == Action.ANALYZE:
            self.player.mp -= cost
            battle.analyzed = True
            battle.messages.append("敵の情報を表示しました。")
        elif action == Action.HERB:
            hp_before = self.player.hp
            battle.messages.append(self.use_herb())
            if self.player.hp == hp_before:
                return False
        elif action == Action.GUARD:
            self.player.mp = min(self.adventure.max_mp, self.player.mp + self.guard_mp)
            battle.messages.append("身を守り、魔力を整えた。")
        else:
            damage_by_target = {1: 0, 2: 0}
            if spells:
                self.player.mp -= cost
                for index, spell in enumerate(spells):
                    target = spell.target or battle.active_target
                    effects.append(spell.element)
                    effect_targets.append(target)
                    factor = damage_factor(spell.element, battle.target_element(target))
                    power = self.spell_power(spell, function_count) * factor // 2
                    if factor == 3 and "edge" in self.adventure.skills:
                        power += 2
                    if index == 0:
                        power += self.adventure.magic_bonus
                    dealt = battle.damage_target(target, power)
                    damage_by_target[target] += dealt
                    if battle.companion is not None and dealt and not battle.target_hp(target):
                        effects.append("defeat")
                        effect_targets.append(target)
                damage = sum(damage_by_target.values())
                if battle.analyzed and len(spells) == 1 and factor != 2:
                    battle.messages.append("有利な属性（1.5倍）" if factor == 3 else "不利な属性（0.5倍）")
            else:
                damage = battle.damage_target(target, damage)
            attack = "連続魔法" if len(spells) > 1 else spells[0].name if spells else "杖"
            if spells:
                battle.last_spell_damage = damage
            battle.messages.append(f"{attack}で {damage} ダメージ！" if spells or battle.analyzed else f"{attack}が当たった！")
            if battle.companion is not None and len(spells) > 1 and damage:
                battle.messages.append(" ／ ".join(f"敵{index}に {dealt}" for index, dealt in damage_by_target.items() if dealt))

        if battle.at_gate:
            battle.turn += 1
            battle.ward = False
            battle.effects, battle.effect_targets, battle.effect_ms = tuple(effects), tuple(effect_targets), 0
            battle.messages.append("試練が始まった！ 答えている間は攻撃されません。")
            return True

        if battle.enemy_hp == 0 and battle.companion_hp == 0:
            if battle.companion is None:
                effects.append("defeat")
                effect_targets.append(target)
            battle.effects = tuple(effects)
            battle.effect_targets = tuple(effect_targets)
            battle.effect_ms = 0
            self.result_quest = ""
            self.result_unlocks = ()
            reward = battle.enemy.reward + (battle.companion.reward if battle.companion else 0) + 2 * int("bounty" in self.adventure.skills)
            rematch = battle.is_boss and self.can_rematch
            if battle.guardian_id:
                self.adventure.guardians_defeated.add(battle.guardian_id)
                self.adventure.gold = min(10000, self.adventure.gold + reward)
            elif self.practice_stats is None and not self.area_cleared:
                before = self.unlocked_elements
                if self.world == self.home:
                    self.won_battle = True
                else:
                    self.adventure.defeated.add(self.world.id)
                self.adventure.gold = min(10000, self.adventure.gold + reward)
                self.result_quest = f"メインクエ達成  {battle.visible_name}の討伐"
                self.result_unlocks = tuple(element for element in self.unlocked_elements if element not in before)
            if battle.is_boss and battle.limited and self.can_rematch:
                battle.bonus = self.adventure.grant_boss_bonus(self.world.id)
            if rematch:
                self.result = "3回制の再挑戦に勝利！"
            elif self.practice_stats is not None:
                self.result = "詠唱の練習に勝利！"
            elif battle.guardian_id:
                remaining = len(self.remaining_guardians)
                if self.area_cleared:
                    self.result = "追加の守護モンスターを倒した！"
                else:
                    self.result = (f"守護モンスターを倒した！ 残り{remaining}体" if remaining
                                   else "結界が破れた！ BOSSに挑戦できます。")
            else:
                chapter = ("序章" if self.world == self.home else "最終章" if self.world.id == CHAPTER_AREAS[-1]
                           else f"第{CHAPTER_AREAS.index(self.world.id) + 1}章")
                self.result = f"{chapter}クリア！"
            self.result_won = True
            self.scene = Scene.RESULT
            return True

        heavy = battle.active_enemy.alternate and battle.turn % 3 == 0
        hit = battle.active_enemy.hit + (2 - int("brace" in self.adventure.skills) if heavy else 0)
        damage = 2 - int("guard" in self.adventure.skills) if action == Action.GUARD else hit
        damage = 0 if battle.ward else max(1, damage - self.adventure.protection)
        battle.ward = False
        battle.effects = (*effects, "counter" if damage else "block")
        battle.effect_targets = (*effect_targets, battle.active_target)
        battle.effect_ms = 0
        battle.messages.append(f"{battle.visible_name}の反撃。{damage} ダメージを受けた。" if damage else "コード問題の力で反撃を防ぎました！")
        self.take_damage(damage)
        return True

    def take_damage(self, damage: int) -> None:
        self.player.hp = max(0, self.player.hp - damage)
        if self.player.hp == 0:
            self.result_won = False
            self.result_quest = ""
            self.result_unlocks = ()
            self.result = "詠唱の練習を終えた。" if self.practice_stats else "力尽きた。入口で手当てを受けた。"
            self.scene = Scene.RESULT
        elif self.battle:
            self.battle.turn += 1

    @staticmethod
    def spell_power(spell: Spell, function_count: int = 1) -> int:
        extra = max(0, function_count - 1)
        return spell.damage * 13**extra // 10**extra

    def spell_cost(self, spells: Spell | tuple[Spell, ...], function_count: int = 1, *, efficient: bool = False) -> int:
        if isinstance(spells, Spell):
            spells = (spells,)
        reduction = int("focus" in self.adventure.skills)
        chain = "chain" in self.adventure.skills
        base = sum(max(1, spell.mp - reduction - int(chain and index > 0)) for index, spell in enumerate(spells))
        extra = max(0, function_count - 1)
        # 1.25倍を重ねた後で、端数を一度だけ切り上げる。
        divisor = 4**extra
        cost = (base * 5**extra + divisor - 1) // divisor
        return max(len(spells), cost - int(efficient))

    def payable_mp(self, cost: int) -> int:
        return 0 if self.debug_infinite_mp else cost

    def use_herb(self) -> str:
        if not self.adventure.herbs:
            return "薬草を持っていません。"
        if self.player.hp == self.adventure.max_hp:
            return "HPはすでに満タンです。"
        hp_before = self.player.hp
        self.adventure.herbs -= 1
        self.player.hp = min(self.adventure.max_hp, self.player.hp + self.herb_healing)
        return f"薬草でHPが{self.player.hp - hp_before}回復しました。"

    def equip_charm(self) -> str:
        if not self.adventure.charm_owned:
            return "村の道具屋で護符を買えます。"
        self.adventure.charm_equipped = not self.adventure.charm_equipped
        return "護符を装備しました。" if self.adventure.charm_equipped else "護符を外しました。"

    def claim_side_quest(self) -> str:
        if self.adventure.side_reward:
            return "報酬は受け取り済みです。"
        if not self.adventure.charm_equipped:
            return "護りの護符を買い、アイテム一覧の「装備」から「アクセサリー」を選びましょう。"
        self.adventure.side_reward = True
        self.adventure.gold = min(10000, self.adventure.gold + 8)
        self.adventure.herbs = min(99, self.adventure.herbs + 1)
        return "旅支度を達成しました。8G、薬草1個、スキルポイント1を受け取りました。"

    def prepare_developer_stage(self, world_id: str) -> None:
        area = self.worlds[world_id]
        chapter = (self.home.id, *CHAPTER_AREAS).index(world_id)
        learning = LearningProgress()
        for name in LESSON_IDS[:chapter + 1 if chapter in (1, 2) else chapter]:
            learning.topics[name].step = COMPLETED_STEP
        adventure = Adventure(defeated=set(CHAPTER_AREAS[:max(0, chapter - 1)]))
        self.resume(Player(area.start), chapter > 0, chapter > 0, learning, world_id, adventure)

    def leave_result(self) -> None:
        if self.practice_stats is not None:
            self.player.hp, self.player.mp = self.practice_stats
            self.practice_stats = None
        elif self.player.hp == 0:
            self.player = Player(self.world.start, self.adventure.max_hp, self.adventure.max_mp)
        elif (self.scene == Scene.RESULT and self.battle and self.battle.is_boss
              and self.can_rematch and self.battle.retreat_position):
            # 無制限で勝った後は再挑戦の印がプレイヤーに隠れない位置へ戻す。
            self.player.position = self.battle.retreat_position
        self.battle = None
        self.scene = Scene.FIELD
