"""組み込みレッスンと、出力・魔法効果に基づく判定。"""

import json
from dataclasses import dataclass
from pathlib import Path

from interpreter.evaluator import Outcome
from magic.spells import COUNTER, ELEMENT_NAMES, FIRE_NAME, WATER_NAME

EXAM_STEP = 3
COMPLETED_STEP = 4


def expected_output(value: str) -> str:
    return "表示 " + (" → ".join(f"「{line}」" for line in value.splitlines()) if value else "なし")


@dataclass(frozen=True)
class Question:
    prompt: str
    options: list[str]
    answer: int
    hint: str
    context: str = ""


@dataclass(frozen=True)
class Task:
    prompt: str
    output: str | None
    power: int | None
    hints: list[str]
    match_weakness: bool = False
    context: str = ""
    repeat_casts: int = 0
    required_features: tuple[str, ...] = ()

    def expected_result(self) -> str:
        if self.output is not None:
            return expected_output(self.output)
        if self.match_weakness:
            return f"相手が水 → 風（wind）／ 火 → 水（water）　威力{self.power}"
        repetitions = f" ×{self.repeat_casts}回" if self.repeat_casts else ""
        return f"火（fire） 威力{self.power}{repetitions}"

    def accepts(self, result: Outcome) -> bool:
        return result.error is None and self.mismatch(result) is None

    def mismatch(self, result: Outcome, enemy_element: str = WATER_NAME) -> str | None:
        """実行できたコードが満たさなかった課題条件を返す。"""
        if not set(self.required_features).issubset(result.features):
            return "この問題で練習する書き方を使いましょう。左の説明やヒントを確認できます。"
        if self.repeat_casts:
            if not {"for", "range"}.issubset(result.features):
                return "for と range() を使って、同じ命令を繰り返しましょう。"
            if len(result.spells) != self.repeat_casts:
                return f"魔法が{len(result.spells)}回でした。{self.repeat_casts}回になるよう range() を直しましょう。"
            if any(spell.element != FIRE_NAME or spell.damage != self.power for spell in result.spells):
                return f"繰り返しの中で威力{self.power}の火の魔法を使いましょう。"
            return None
        if self.output is not None:
            actual = result.output
            if actual == self.output:
                return None
            if not actual:
                return "出力がありません。print()で指定された文字を表示しましょう。"
            actual_lines = len(actual.removesuffix("\n").split("\n"))
            expected_lines = len(self.output.removesuffix("\n").split("\n"))
            if actual_lines != expected_lines:
                return f"出力は{actual_lines}行でした。指定された{expected_lines}行だけを出力しましょう。"
            if actual.strip() == self.output.strip():
                return "出力の前後に余分な空白があります。引用符の内側を確認しましょう。"
            if actual.casefold() == self.output.casefold():
                return "出力の大文字と小文字が違います。問題文と同じにしましょう。"
            return "出力された文字が違います。つづりを問題文と見比べましょう。"
        if self.match_weakness:
            expected = COUNTER[enemy_element]
            opponent = ELEMENT_NAMES[enemy_element]
            if result.spell is None or result.spell.element != expected:
                return f"相手が{opponent}のときは {expected} を選びましょう。"
            if result.spell.damage != self.power:
                return f"相手が{opponent}のときの威力は{self.power}にしましょう。"
            return None
        if result.spell is None or result.spell_level != 2:
            return "この課題ではcast()で火の魔法を組み立てましょう。"
        if result.spell.damage != self.power:
            return f"魔法の威力は{result.spell.damage}でした。指定された威力は{self.power}です。"
        if not result.variable_power:
            return "変数が使われていません。cast() のかっこの右側に、威力を覚えさせた名前を書きましょう。"
        return None


@dataclass(frozen=True)
class CodeReference:
    code: str
    description: str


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
    sample_output: str
    questions: tuple[Question, ...]
    exam: Task
    review: Task
    sample_enemy: str | None = None
    references: tuple[CodeReference, ...] = ()
    detailed_notes: tuple[str, ...] = ()
    required_clear: str | None = None

    def notes_for(self, detailed: bool) -> tuple[str, ...]:
        return self.detailed_notes if detailed and self.detailed_notes else tuple(self.notes)


def load_lessons(path: Path) -> tuple[Lesson, ...]:
    rows = json.loads(path.read_text(encoding="utf-8"))
    return tuple(Lesson(**{
        **row,
        "questions": tuple(Question(**question) for question in row["questions"]),
        "references": tuple(CodeReference(**reference) for reference in row.get("references", [])),
        "detailed_notes": tuple(row.get("detailed_notes", [])),
        "exam": Task(**row["exam"]),
        "review": Task(**row["review"]),
    }) for row in rows)
