"""Run the introduction, practice, and exam in a chapter's first encounter."""

from enum import Enum, auto

from core.game import Game
from editor.buffer import CodeBuffer
from interpreter.worker import execute
from learning.lessons import COMPLETED_STEP, EXAM_STEP, Lesson, Task
from magic.spells import FIRE_NAME, WATER_NAME
from persistence.storage import Storage
from ui.spell_input import SpellInput


class Page(Enum):
    SAMPLE = auto()
    QUESTION = auto()
    CODE = auto()
    SUCCESS = auto()


class BattleLesson:
    def __init__(self, lessons: tuple[Lesson, ...], storage: Storage) -> None:
        self.lessons = lessons
        self.editor = SpellInput(storage)
        self.page = Page.SAMPLE
        self.index = 0
        self.choice = 0
        self.hint_level = 0
        self.highest_hint = 0
        self.feedback = ""
        self.sample_output = ""
        self.drafts: dict[str, CodeBuffer] = {}

    @property
    def lesson(self) -> Lesson:
        return self.lessons[self.index]

    @property
    def task(self) -> Task:
        return self.lesson.exam

    def reset(self) -> None:
        self.editor.reset()
        self.drafts.clear()

    def start(self, game: Game) -> None:
        self.index = game.battle.enemy.lesson - 1 if game.battle is not None else 0
        self.choice = 0
        self.feedback = self.sample_output = ""
        self.reset_hints()
        step = game.learning.topics[self.lesson.id].step
        if step == COMPLETED_STEP and game.battle is None:
            game.complete_prologue_study()
            self.editor.clear_result()
            self.page = Page.SUCCESS
        elif step == EXAM_STEP:
            self.open_code()
        else:
            self.page = Page.QUESTION if step else Page.SAMPLE

    def open_code(self) -> None:
        self.page = Page.CODE
        self.editor.code = self.drafts.setdefault(self.lesson.id, CodeBuffer())
        self.editor.clear_result()
        self.editor.start(load_saved=False)

    def reset_hints(self) -> None:
        self.hint_level = self.highest_hint = 0

    def hint(self, game: Game, offset: int = 1) -> None:
        if self.page not in (Page.QUESTION, Page.CODE) or (not self.hint_level and offset < 0):
            return
        limit = 1 if self.page == Page.QUESTION else len(self.task.hints)
        self.hint_level = max(1, min(limit, self.hint_level + offset))
        if self.hint_level > self.highest_hint:
            self.highest_hint = self.hint_level
            game.learning.topics[self.lesson.id].hints += 1

    def advance(self, game: Game) -> None:
        topic = game.learning.topics[self.lesson.id]
        if self.page == Page.SAMPLE:
            result = execute(self.lesson.sample, self.lesson.level, self.lesson.sample_enemy or FIRE_NAME)
            if result.error:
                self.feedback = result.error.message
                return
            output = " / ".join(result.output.splitlines())
            self.sample_output = f"実行結果  {output}"
            topic.step = 1
            self.page = Page.QUESTION
            self.choice = 0
        elif self.page == Page.QUESTION:
            question = self.lesson.questions[topic.step - 1]
            passed = self.choice == question.answer
            topic.record(passed)
            if not passed:
                self.feedback = "もう一度考えてみましょう。F1でヒントを表示できます。"
                return
            topic.step += 1
            self.choice = 0
            self.reset_hints()
            self.feedback = "正解です。"
            if topic.step == EXAM_STEP:
                self.open_code()

    def submit(self, game: Game) -> None:
        cases = (WATER_NAME, FIRE_NAME) if self.task.match_weakness else (FIRE_NAME,)
        for element in cases:
            result = execute(self.editor.code.text, self.lesson.level, element)
            mismatch = self.task.mismatch(result, element) if result.error is None else None
            if result.error or mismatch:
                break
        self.editor.show_result(result)
        topic = game.learning.topics[self.lesson.id]
        passed = result.error is None and mismatch is None
        topic.record(passed, result.error.kind if result.error else "")
        if not passed:
            if mismatch:
                self.editor.message = mismatch
            return
        game.learning.answers[f"lesson:{self.lesson.id}"] = self.editor.code.text
        topic.step = COMPLETED_STEP
        if game.battle is None:
            game.complete_prologue_study()
            self.feedback = "合格しました。東の道が開きました。"
        else:
            self.feedback = "合格しました。覚えたコードを、この敵との戦闘で使いましょう。"
        self.editor.close()
        self.page = Page.SUCCESS

    def update_time(self, game: Game, elapsed_ms: int) -> None:
        if self.page in (Page.SAMPLE, Page.QUESTION, Page.CODE):
            game.learning.topics[self.lesson.id].elapsed_ms += min(elapsed_ms, 250)
