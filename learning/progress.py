"""学習結果の集計と、戦闘で使える基礎構文の解放状態。"""

from dataclasses import asdict, dataclass, field

from interpreter.evaluator import Rejected, read_source
from learning.lessons import COMPLETED_STEP, Lesson

LESSON_IDS = ("intro", "power", "branch", "loops", "collections", "functions", "classes", "modules", "combinations",
              "coordination", "creation")
LEGACY_RECORD_ANSWERS = {
    "lesson:records": "世界の記録の実践試験",
    "memory-vault:record_json": "辞書とJSON",
    "memory-vault:record_slot": "文字の記録",
    "memory-vault:record_corrupt": "壊れた記録",
    "memory-vault:record_missing": "記録がないとき",
    "memory-vault:boss:0": "記憶の水晶庫の旧ボス問題1",
    "memory-vault:boss:1": "記憶の水晶庫の旧ボス問題2",
    "side:harbor-town:0": "昨日の入荷を読む",
    "side:harbor-town:2": "港の月報を記録",
}


@dataclass
class LessonProgress:
    step: int = 0
    applied: bool = False
    reviewed: bool = False
    favorite: bool = False
    attempts: int = 0
    correct: int = 0
    hints: int = 0
    elapsed_ms: int = 0
    errors: dict[str, int] = field(default_factory=dict)

    @property
    def learned(self) -> bool:
        return self.step == COMPLETED_STEP

    def record(self, passed: bool, error: str = "") -> None:
        self.attempts += 1
        if passed:
            self.correct += 1
        if error:
            self.errors[error] = self.errors.get(error, 0) + 1


class LearningProgress:
    def __init__(self, topics: dict[str, LessonProgress] | None = None, answers: dict[str, str] | None = None) -> None:
        self.topics = topics if topics is not None else {name: LessonProgress() for name in LESSON_IDS}
        self.answers = answers if answers is not None else {}

    @property
    def level(self) -> int:
        for level, name in enumerate(LESSON_IDS):
            if not self.topics[name].learned:
                return level
        return len(LESSON_IDS)

    def available(self, lesson: Lesson, met_npc: bool, cleared: set[str] | frozenset[str] = frozenset()) -> bool:
        return (met_npc and (lesson.prerequisite is None or self.topics[lesson.prerequisite].learned)
                and (lesson.required_clear is None or lesson.required_clear in cleared))

    def state(self, lesson: Lesson, met_npc: bool, cleared: set[str] | frozenset[str] = frozenset()) -> str:
        topic = self.topics[lesson.id]
        if not self.available(lesson, met_npc, cleared):
            return "未習得"
        if not topic.learned:
            return "学習中"
        if not topic.applied:
            return "習得済み"
        return "習熟済み" if topic.reviewed else "応用可能"

    def apply_spell(self, level: int) -> None:
        if 1 <= level <= self.level:
            self.topics[LESSON_IDS[level - 1]].applied = True

    def to_json(self) -> dict:
        return {**{key: asdict(topic) for key, topic in self.topics.items()}, "answers": dict(self.answers)}

    @classmethod
    def from_json(cls, data: object, met_npc: bool) -> "LearningProgress":
        if not isinstance(data, dict):
            raise ValueError("学習記録の形式が不正です。")
        topics: dict[str, LessonProgress] = {}
        for key in LESSON_IDS:
            row = data.get(key, {})
            if key == "combinations" and key not in data:
                previous = data.get("records")
                if isinstance(previous, dict) and previous.get("step") == COMPLETED_STEP:
                    row = {"step": COMPLETED_STEP}
            if not isinstance(row, dict):
                raise ValueError("レッスンの形式が不正です。")
            # 未知の項目を無視し、旧セーブにない項目は既定値で補う。
            topic = LessonProgress(**{name: row[name] for name in asdict(LessonProgress()) if name in row})
            numbers = (topic.attempts, topic.correct, topic.hints, topic.elapsed_ms)
            if (
                type(topic.step) is not int or not 0 <= topic.step <= COMPLETED_STEP
                or any(type(value) is not bool for value in (topic.applied, topic.reviewed, topic.favorite))
                or any(type(value) is not int or value < 0 or value > 10**12 for value in numbers)
                or topic.correct > topic.attempts or ((topic.applied or topic.reviewed) and not topic.learned)
                or not isinstance(topic.errors, dict) or len(topic.errors) > 32
                or any(not isinstance(kind, str) or len(kind) > 32 or type(count) is not int
                       or not 1 <= count <= topic.attempts for kind, count in topic.errors.items())
            ):
                raise ValueError("学習記録に不正な値があります。")
            topics[key] = topic
        if (
            (not met_npc and any(topic.step for topic in topics.values()))
            or any(topics[current].step and not topics[previous].learned
                   for previous, current in zip(LESSON_IDS, LESSON_IDS[1:]))
        ):
            raise ValueError("レッスンの順番が不正です。")
        answers = data.get("answers", {})
        if not isinstance(answers, dict) or len(answers) > 128:
            raise ValueError("解答の記録の形式が不正です。")
        for key, source in answers.items():
            if not isinstance(key, str) or len(key) > 100 or not isinstance(source, str):
                raise ValueError("解答の記録の形式が不正です。")
            try:
                read_source(source)
            except Rejected as error:
                raise ValueError("解答の記録のサイズが不正です。") from error
        if "records" in data and "combinations" not in data:
            answers = {f"legacy:{key}" if key in LEGACY_RECORD_ANSWERS else key: source for key, source in answers.items()}
        return cls(topics, answers)
