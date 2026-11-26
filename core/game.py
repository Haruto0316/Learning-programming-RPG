"""Pygame に依存しないフィールド・会話・ターン進行。"""

from dataclasses import dataclass, field
from enum import Enum, auto

from core.adventure import Adventure
from learning.progress import LearningProgress
from magic.spells import Spell
from world.map_data import Enemy, Position, World

MAX_HP = 36
MAX_MP = 12
ENEMY_MAX_HP = Enemy().hp
STAFF_DAMAGE = 5
MAX_STAFF_ATTACKS = 3


class Scene(Enum):
    TITLE = auto()
    FIELD = auto()
    DIALOGUE = auto()
    BATTLE = auto()
    RESULT = auto()
    PAUSE = auto()
    SETTINGS = auto()
    LEARNING = auto()
    SHOP = auto()
    INVENTORY = auto()
    SKILLS = auto()
    QUESTS = auto()


class Action(Enum):
    ATTACK = "杖で攻撃"
    GUARD = "防御（MP +2）"
    FLEE = "逃げる"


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

    @property
    def element(self) -> str:
        return self.enemy.alternate if self.turn % 2 == 0 and self.enemy.alternate else self.enemy.element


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
        self.dialogue_index = 0
        self.result = ""
        self.result_won = False
        self.field_message = ""
        self.learning = LearningProgress()
        self.adventure = Adventure()
        self.practice_stats: tuple[int, int] | None = None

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
        self.field_message = ""
        self.practice_stats = None
        self.battle = None
        self.scene = Scene.FIELD

    @property
    def area_cleared(self) -> bool:
        return self.won_battle if self.world == self.home else self.world.id in self.adventure.defeated

    @property
    def finished(self) -> bool:
        return "frost" in self.adventure.defeated

    @property
    def chapter(self) -> str:
        if self.finished:
            return "第2章クリア"
        if "archive" in self.adventure.defeated:
            return "第2章・氷環の守護者"
        return "第1章・封印書庫" if self.won_battle else "序章・東の結界"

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
                self.field_message = "番人を倒すと、この出口が開きます。"
                return
            if self.learning.level < portal.lesson:
                self.field_message = "魔導書の「威力を変える」に合格すると、先へ進めます。"
                return
            self.world = self.worlds[portal.destination]
            self.player.position = portal.arrival
            return
        if target == self.world.encounter and not self.area_cleared:
            enemy = self.world.enemy
            if self.learning.level < enemy.lesson:
                self.field_message = "魔導書の「相手に合わせて選ぶ」に合格してから挑戦しましょう。"
                return
            self.battle = Battle(enemy_hp=enemy.hp, messages=[f"{enemy.name}が現れた！"],
                                 retreat_position=(x, y), enemy=enemy)
            self.scene = Scene.BATTLE
        self.player.position = target

    def begin_practice(self) -> bool:
        if self.scene != Scene.FIELD or self.world != self.home or not self.won_battle or self.learning.level < 1:
            return False
        self.practice_stats = (self.player.hp, self.player.mp)
        self.player.hp, self.player.mp = MAX_HP, MAX_MP
        self.battle = Battle(messages=["詠唱の練習を始めよう。"])
        self.scene = Scene.BATTLE
        return True

    def talk(self) -> None:
        if self.scene == Scene.FIELD and self.world.near_npc(self.player.position):
            self.met_npc = True
            self.dialogue = self.world.npc.after if self.area_cleared else self.world.npc.dialogue
            self.dialogue_index = 0
            self.scene = Scene.DIALOGUE

    def rest_at_campfire(self) -> bool:
        if self.scene != Scene.FIELD or not self.world.near_campfire(self.player.position):
            return False
        self.player.hp, self.player.mp = MAX_HP, MAX_MP
        return True

    def advance_dialogue(self) -> None:
        self.dialogue_index += 1
        if self.dialogue_index >= len(self.dialogue):
            self.scene = Scene.FIELD

    def act(self, action: Action | Spell) -> bool:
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
        if isinstance(action, Spell) and self.player.mp < self.spell_cost(action):
            battle.messages = ["MPが足りない。防御で回復しよう。"]
            return False

        damage = action.damage if isinstance(action, Spell) else 0
        if action == Action.ATTACK:
            if battle.staff_attacks >= MAX_STAFF_ATTACKS:
                battle.messages = ["杖攻撃は1戦で3回まで。魔法で攻撃しよう。"]
                return False
            damage = min(STAFF_DAMAGE, battle.enemy_hp - (battle.enemy.hp + 1) // 2)
            if damage <= 0:
                battle.messages = ["杖で削れるのは敵HPの半分まで。魔法で攻撃しよう。"]
                return False
            battle.staff_attacks += 1

        battle.messages = []
        if action == Action.GUARD:
            self.player.mp = min(MAX_MP, self.player.mp + 2)
            battle.messages.append("身を守り、魔力を整えた。")
        else:
            if isinstance(action, Spell):
                self.player.mp -= self.spell_cost(action)
                if (action.element, battle.element) in (("fire", "ice"), ("wind", "fire")):
                    damage += damage // 2
                    battle.messages.append("弱点に命中！")
                elif action.element == battle.element:
                    damage = max(1, damage // 2)
            battle.enemy_hp = max(0, battle.enemy_hp - damage)
            attack = action.name if isinstance(action, Spell) else "杖"
            battle.messages.append(f"{attack}で {damage} ダメージ！")

        if battle.enemy_hp == 0:
            if self.practice_stats is None:
                if self.world == self.home:
                    self.won_battle = True
                else:
                    self.adventure.defeated.add(self.world.id)
                self.adventure.gold += battle.enemy.reward
            self.result = "第2章クリア！ 回廊に静けさが戻った。" if self.world.id == "frost" and self.finished else f"{battle.enemy.name}を倒した！"
            self.result_won = True
            self.scene = Scene.RESULT
            return True

        heavy = battle.enemy.alternate and battle.turn % 3 == 0
        hit = battle.enemy.hit + (2 if heavy else 0)
        damage = 2 - int("guard" in self.adventure.skills) if action == Action.GUARD else hit
        damage = max(1, damage - int(self.adventure.charm_equipped))
        self.player.hp = max(0, self.player.hp - damage)
        battle.messages.append(f"{battle.enemy.name}の反撃。{damage} ダメージを受けた。")
        if self.player.hp == 0:
            self.result_won = False
            self.result = "詠唱の練習を終えた。" if self.practice_stats else "力尽きた。村の入口で手当てを受けた。"
            self.scene = Scene.RESULT
        else:
            battle.turn += 1
        return True

    def spell_cost(self, spell: Spell) -> int:
        return max(1, spell.mp - int("focus" in self.adventure.skills))

    def use_herb(self) -> str:
        if not self.adventure.herbs:
            return "薬草を持っていません。"
        if self.player.hp == MAX_HP:
            return "HPはすでに満タンです。"
        self.adventure.herbs -= 1
        self.player.hp = min(MAX_HP, self.player.hp + 18)
        return "薬草でHPを回復しました。"

    def equip_charm(self) -> str:
        if not self.adventure.charm_owned:
            return "村の商店で護符を買えます。"
        self.adventure.charm_equipped = not self.adventure.charm_equipped
        return "護符を装備しました。" if self.adventure.charm_equipped else "護符を外しました。"

    def claim_side_quest(self) -> str:
        if self.adventure.side_reward:
            return "報酬は受け取り済みです。"
        if not self.adventure.charm_equipped:
            return "護りの護符を買い、道具袋から装備しましょう。"
        self.adventure.side_reward = True
        self.adventure.gold += 8
        self.adventure.herbs = min(99, self.adventure.herbs + 1)
        return "準備完了。お礼に8Gと薬草を受け取りました。"

    def leave_result(self) -> None:
        if self.practice_stats is not None:
            self.player.hp, self.player.mp = self.practice_stats
            self.practice_stats = None
        elif self.player.hp == 0:
            self.player = Player(self.world.start)
        self.battle = None
        self.scene = Scene.FIELD
