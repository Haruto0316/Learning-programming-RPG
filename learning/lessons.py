"""組み込みレッスンと、出力・魔法効果に基づく判定。"""

import json
from dataclasses import dataclass
from pathlib import Path

from interpreter.evaluator import Outcome

EXAM_STEP = 3
COMPLETED_STEP = 4


@dataclass(frozen=True)
class Question:
    prompt: str
    options: list[str]
    answer: int
    hint: str


@dataclass(frozen=True)
class Task:
    prompt: str
    output: str | None
    power: int | None
    hints: list[str]

    def accepts(self, result: Outcome) -> bool:
        if result.error:
            return False
        if self.output is not None:
            return result.output == self.output
        return (
            result.spell is not None and result.spell.damage == self.power
            and result.spell_level == 2 and result.variable_power
        )


@dataclass(frozen=True)
class Lesson:
    id: str
    title: str
    category: str
    goal: str
    requirements: str
    prerequisite: str | None
    level: int
    notes: list[str]
    sample: str
    questions: tuple[Question, ...]
    exam: Task
    review: Task


def load_lessons(path: Path) -> tuple[Lesson, ...]:
    rows = json.loads(path.read_text(encoding="utf-8"))
    return tuple(Lesson(**{
        **row,
        "questions": tuple(Question(**question) for question in row["questions"]),
        "exam": Task(**row["exam"]),
        "review": Task(**row["review"]),
    }) for row in rows)
