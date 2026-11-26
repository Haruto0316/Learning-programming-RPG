"""魔導書の閲覧、練習問題、実践・復習の進行を管理する。"""

from enum import Enum, auto

from core.game import Game
from editor.buffer import CodeBuffer
from interpreter.worker import execute
from learning.lessons import COMPLETED_STEP, EXAM_STEP, Lesson, Task
from persistence.storage import Storage
from ui.spell_input import SpellInput


class Page(Enum):
    INDEX = auto()
    SAMPLE = auto()
    QUESTION = auto()
    CODE = auto()
    SUCCESS = auto()


class Journal:
    def __init__(self, lessons: tuple[Lesson, ...], storage: Storage) -> None:
        self.lessons = lessons
        self.editor = SpellInput(storage)
        self.page = Page.INDEX
        self.index = 0
        self.choice = 0
        self.review = False
        self.hint_level = 0
        self.feedback = ""
        self.sample_output = ""
        self.query = ""
        self.searching = False
        self.favorites_only = False
        self.drafts: dict[tuple[str, bool], CodeBuffer] = {}

    @property
    def lesson(self) -> Lesson:
        return self.lessons[self.index]

    @property
    def task(self) -> Task:
        return self.lesson.review if self.review else self.lesson.exam

    def reset(self) -> None:
        self.editor.reset()
        self.drafts.clear()
        self.index = 0
        self.query = ""
        self.favorites_only = False
        self.index_page()

    def index_page(self) -> None:
        self.editor.close()
        self.page = Page.INDEX
        self.feedback = ""
        self.sample_output = ""
        self.review = False
        self.hint_level = 0
        self.searching = False

    def entries(self, game: Game) -> tuple[int, ...]:
        query = self.query.casefold().strip()
        return tuple(
            index for index, lesson in enumerate(self.lessons)
            if query in f"{lesson.title} {lesson.category} {lesson.goal}".casefold()
            and (not self.favorites_only or game.learning.topics[lesson.id].favorite)
        )

    def move_index(self, game: Game, offset: int) -> None:
        entries = self.entries(game)
        if entries:
            if self.index in entries:
                self.index = entries[(entries.index(self.index) + offset) % len(entries)]
            else:
                self.index = entries[0]

    def recommended(self, game: Game) -> str:
        available = [lesson for lesson in self.lessons if game.learning.available(lesson, game.met_npc)]
        if not available:
            return "次の目標  ミラに話しかける"
        for lesson in available:
            topic = game.learning.topics[lesson.id]
            if not topic.learned:
                return f"次の目標  {lesson.title}"
            if not topic.applied:
                return f"次の目標  {lesson.title}の魔法を戦闘で使う"
        weakest = max(available, key=lambda lesson: (
            not game.learning.topics[lesson.id].reviewed,
            game.learning.topics[lesson.id].attempts - game.learning.topics[lesson.id].correct,
        ))
        return f"おすすめの復習  {weakest.title}"

    def open_lesson(self, game: Game, *, review: bool = False) -> None:
        if self.index not in self.entries(game):
            return
        lesson = self.lesson
        topic = game.learning.topics[lesson.id]
        if not game.learning.available(lesson, game.met_npc):
            self.feedback = lesson.requirements
            return
        if review and not topic.learned:
            self.feedback = "レッスンに合格すると復習できます。"
            return
        self.hint_level = 0
        self.feedback = ""
        if topic.learned:
            self.review = True
            self.open_code()
        elif topic.step == EXAM_STEP:
            self.open_code()
        elif topic.step:
            self.page = Page.QUESTION
            self.choice = 0
        else:
            self.page = Page.SAMPLE

    def open_code(self) -> None:
        self.page = Page.CODE
        self.editor.code = self.drafts.setdefault((self.lesson.id, self.review), CodeBuffer())
        self.editor.error = None
        self.editor.output = ""
        self.editor.message = ""
        self.editor.start(load_saved=False)

    def hint(self, game: Game) -> None:
        if self.page == Page.QUESTION:
            if self.hint_level == 0:
                game.learning.topics[self.lesson.id].hints += 1
            self.hint_level = 1
        elif self.page == Page.CODE and self.hint_level < len(self.task.hints):
            self.hint_level += 1
            game.learning.topics[self.lesson.id].hints += 1

    def advance(self, game: Game) -> None:
        topic = game.learning.topics[self.lesson.id]
        if self.page == Page.SAMPLE:
            result = execute(self.lesson.sample, self.lesson.level)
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
            self.hint_level = 0
            self.feedback = "正解です。"
            if topic.step == EXAM_STEP:
                self.open_code()
        elif self.page == Page.SUCCESS:
            self.index_page()

    def submit(self, game: Game) -> None:
        result = execute(self.editor.code.text, self.lesson.level)
        self.editor.error = result.error
        self.editor.output = result.output
        topic = game.learning.topics[self.lesson.id]
        passed = self.task.accepts(result)
        topic.record(passed, result.error.kind if result.error else "")
        if not passed:
            self.editor.message = "課題で指定された結果をもう一度確認しましょう。"
            return
        if self.review:
            topic.reviewed = True
        else:
            topic.step = COMPLETED_STEP
        self.feedback = "復習に合格しました。" if self.review else "合格しました。戦闘で新しい詠唱が使えます。"
        self.editor.close()
        self.page = Page.SUCCESS

    def update_time(self, game: Game, elapsed_ms: int) -> None:
        if self.page in (Page.SAMPLE, Page.QUESTION, Page.CODE):
            game.learning.topics[self.lesson.id].elapsed_ms += min(elapsed_ms, 250)
