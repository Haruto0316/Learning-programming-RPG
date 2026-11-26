from pathlib import Path

from interpreter.evaluator import evaluate
from learning.lessons import load_lessons
from learning.progress import LearningProgress

LESSONS = load_lessons(Path(__file__).resolve().parents[1] / "data" / "lessons" / "prologue.json")


def test_variable_exam_accepts_computed_values_but_requires_variable_use():
    task = LESSONS[1].exam
    assert task.accepts(evaluate('amount = 6 * 3\ncast("fire", amount)'))
    assert task.accepts(evaluate('amount = 6\ncast("fire", 3 * amount)'))
    assert not task.accepts(evaluate('name = "fire"\ncast(name, 18)'))
    assert not task.accepts(evaluate('cast("fire", 18)'))


def test_unlock_rejects_advanced_capabilities_before_lesson_completion():
    assert evaluate('print("Fire")', 0).error.kind == "未習得"
    assert evaluate('print("Fire"', 0).error.kind == "SyntaxError"
    assert evaluate('print("Fire")', 1).spell_level == 1
    for source in ('strength = 12', 'print(3 + 4)', 'cast("fire", 10)', 'print(int("4"))'):
        assert evaluate(source, 1).error.kind == "未習得"


def test_learning_milestones_depend_on_application_and_review():
    intro, power = LESSONS
    progress = LearningProgress()
    assert progress.state(intro, False) == "未習得"
    assert progress.state(intro, True) == "学習中"
    assert progress.state(power, True) == "未習得"
    progress.topics["intro"].step = 4
    assert progress.state(intro, True) == "習得済み"
    assert progress.state(power, True) == "学習中"
    progress.apply_spell(1)
    assert progress.state(intro, True) == "応用可能"
    progress.topics["intro"].reviewed = True
    restored = LearningProgress.from_json(progress.to_json(), True)
    assert restored.state(intro, True) == "習熟済み"
