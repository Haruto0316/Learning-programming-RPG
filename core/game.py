"""Pygame に依存しないフィールド・会話・ターン進行。"""

from dataclasses import dataclass, field
from enum import Enum, auto

from learning.progress import LearningProgress
from magic.spells import Spell
from world.map_data import Position, World

MAX_HP = 36
MAX_MP = 12
ENEMY_MAX_HP = 30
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


class Game:
    def __init__(self, world: World) -> None:
        self.world = world
        self.scene = Scene.TITLE
        self.player = Player(world.start)
        self.met_npc = False
        self.won_battle = False
        self.battle: Battle | None = None
        self.dialogue: tuple[str, ...] = ()
        self.dialogue_index = 0
        self.result = ""
        self.learning = LearningProgress()
        self.practice_stats: tuple[int, int] | None = None

    def new_game(self) -> None:
        self.resume(Player(self.world.start), False, False)

    def resume(self, player: Player, met_npc: bool, won_battle: bool, learning: LearningProgress | None = None) -> None:
        self.player = player
        self.met_npc = met_npc
        self.won_battle = won_battle
        self.learning = learning if learning is not None else LearningProgress()
        self.practice_stats = None
        self.battle = None
        self.scene = Scene.FIELD

    def move(self, dx: int, dy: int) -> None:
        if self.scene != Scene.FIELD or abs(dx) + abs(dy) != 1:
            return
        self.player.facing = (dx, dy)
        x, y = self.player.position
        target = (x + dx, y + dy)
        if self.world.walkable(target):
            self.player.position = target
            if target == self.world.encounter and not self.won_battle:
                self.battle = Battle(messages=["結界スライムが現れた！"], retreat_position=(x, y))
                self.scene = Scene.BATTLE

    def begin_practice(self) -> bool:
        if self.scene != Scene.FIELD or not self.won_battle or self.learning.level < 1:
            return False
        self.practice_stats = (self.player.hp, self.player.mp)
        self.player.hp, self.player.mp = MAX_HP, MAX_MP
        self.battle = Battle(messages=["詠唱の練習を始めよう。"])
        self.scene = Scene.BATTLE
        return True

    def talk(self) -> None:
        if self.scene == Scene.FIELD and self.world.near_npc(self.player.position):
            self.met_npc = True
            self.dialogue = self.world.npc.after if self.won_battle else self.world.npc.dialogue
            self.dialogue_index = 0
            self.scene = Scene.DIALOGUE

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
        if isinstance(action, Spell) and self.player.mp < action.mp:
            battle.messages = ["MPが足りない。攻撃するか、防御で回復しよう。"]
            return False

        damage = action.damage if isinstance(action, Spell) else 0
        if action == Action.ATTACK:
            if battle.staff_attacks >= MAX_STAFF_ATTACKS:
                battle.messages = ["杖攻撃は1戦で3回まで。魔法で攻撃しよう。"]
                return False
            damage = min(STAFF_DAMAGE, battle.enemy_hp - (ENEMY_MAX_HP + 1) // 2)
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
                self.player.mp -= action.mp
            battle.enemy_hp = max(0, battle.enemy_hp - damage)
            battle.messages.append(f"結界スライムに {damage} ダメージ！")

        if battle.enemy_hp == 0:
            self.won_battle = True
            self.result = "結界スライムを倒した！"
            self.scene = Scene.RESULT
            return True

        damage = 2 if action == Action.GUARD else 6
        self.player.hp = max(0, self.player.hp - damage)
        battle.messages.append(f"結界スライムの反撃。{damage} ダメージを受けた。")
        if self.player.hp == 0:
            self.result = "詠唱の練習を終えた。" if self.practice_stats else "力尽きた。村の入口で手当てを受けた。"
            self.scene = Scene.RESULT
        else:
            battle.turn += 1
        return True

    def leave_result(self) -> None:
        if self.practice_stats is not None:
            self.player.hp, self.player.mp = self.practice_stats
            self.practice_stats = None
        elif self.player.hp == 0:
            self.player = Player(self.world.start)
        self.battle = None
        self.scene = Scene.FIELD
