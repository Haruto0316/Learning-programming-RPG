"""街のコード依頼のエディターと進行。"""

from core.game import Game
from editor.buffer import CodeBuffer
from interpreter.evaluator import Outcome
from interpreter.quest_worker import execute_quest
from learning.side_quests import QUEST_TOWNS, QUESTS, CodeQuest
from persistence.storage import Storage
from ui.spell_input import SpellInput


class CodeQuestBoard:
    def __init__(self, storage: Storage) -> None:
        self.editor = SpellInput(storage)
        self.town = ""
        self.index = 0
        self.hint = False
        self.adventure = None
        self.drafts: dict[tuple[str, int], CodeBuffer] = {}

    @property
    def tasks(self) -> tuple[CodeQuest, ...]:
        return QUESTS[self.town]

    @property
    def task(self) -> CodeQuest:
        return self.tasks[self.index]

    def cleared(self, game: Game) -> int:
        return game.adventure.code_quests.get(self.town, 0)

    def open(self, game: Game) -> None:
        if self.adventure is not game.adventure:
            self.adventure = game.adventure
            self.drafts.clear()
        self.town = game.world.id
        self.select(game, min(self.cleared(game), len(self.tasks) - 1))

    def select(self, game: Game, index: int) -> None:
        if not 0 <= index < len(self.tasks) or index > self.cleared(game):
            return
        self.index = index
        self.hint = False
        self.editor.code = self.drafts.setdefault((self.town, index), CodeBuffer())
        self.editor.clear_result()
        self.editor.start(load_saved=False)

    def submit(self, game: Game) -> bool:
        _, level = QUEST_TOWNS[self.town]
        report = execute_quest(self.editor.code.text, self.task, level)
        self.editor.show_result(Outcome(output=report.output, error=report.error))
        self.editor.message = report.message
        if not report.passed:
            return False
        game.learning.answers[f"side:{self.town}:{self.index}"] = self.editor.code.text
        if self.index == self.cleared(game):
            game.adventure.code_quests[self.town] = self.index + 1
            self.editor.message += "\n依頼達成！ スキルポイント +1"
            return self.index + 1 == len(self.tasks)
        return False
