from pathlib import Path

from interpreter.evaluator import evaluate
from interpreter.quest_worker import QuestEvaluator
from learning.code_index import FUNCTIONS, SPELLS, SYMBOLS, THINKING
from learning.lessons import load_lessons
from learning.progress import LearningProgress
from magic.spells import ELEMENTS

LESSONS = load_lessons(Path(__file__).resolve().parents[1] / "data" / "lessons" / "prologue.json")


def test_lesson_examples_match_the_output_shown_in_the_book():
    for lesson in LESSONS:
        result = evaluate(lesson.sample, lesson.level)
        assert result.error is None
        assert result.output == lesson.sample_output


def test_code_index_examples_and_unlock_information():
    assert all(not entry.requirement(0, ()) for entry in SYMBOLS)
    assert FUNCTIONS[0].requirement(0, ()) and not FUNCTIONS[0].requirement(1, ())
    assert "ゲーム専用" in next(entry.kind for entry in FUNCTIONS if entry.name == "cast()")
    for entry in FUNCTIONS:
        if "街の依頼" in entry.kind:
            assert QuestEvaluator(5, {}).run(entry.example).output, entry.name
        elif "王国の復旧" not in entry.kind:
            result = evaluate(entry.example, entry.level, "water", enemy_analyzed=entry.name != "print(enemy)")
            assert result.error is None, entry.name
            if entry.name == "print(enemy)":
                assert result.analyzes_enemy and result.spell is None
    assert tuple(entry.element for entry in SPELLS) == ELEMENTS
    assert "序章をクリア" in next(entry.requirement(0, ()) for entry in SPELLS if entry.element == "wind")
    for entry in SPELLS:
        assert not entry.requirement(1, ELEMENTS)
        assert evaluate(entry.example, 1, elements=ELEMENTS).spell.element == entry.element
    assert QuestEvaluator(1, {"name": "ミラ"}).run(THINKING[0].example).output == "ミラ\n"
    assert evaluate(THINKING[2].example, 2).output == "5\n7\n"


def test_variable_exam_accepts_computed_values_but_requires_variable_use():
    task = LESSONS[1].exam
    assert task.accepts(evaluate('amount = 6 * 3\ncast("fire", amount)'))
    assert task.accepts(evaluate('amount = 6\ncast("fire", 3 * amount)'))
    assert not task.accepts(evaluate('name = "fire"\ncast(name, 18)'))
    assert not task.accepts(evaluate('cast("fire", 18)'))


def test_unlock_rejects_advanced_capabilities_before_lesson_completion():
    assert evaluate('print("Fire")', 0).error.kind == "未習得"
    assert evaluate('print("Fire"', 0).error.kind == "SyntaxError"
    assert evaluate('print("Fire")', 1).spell is None
    assert evaluate('cast("fire", 14)', 1).spell_level == 1
    for source in ('strength = 12', 'print(3 + 4)', 'print(int("4"))'):
        assert evaluate(source, 1).error.kind == "未習得"


def test_practical_feedback_identifies_the_failed_condition():
    intro, power = (lesson.exam for lesson in LESSONS)
    assert "出力がありません" in intro.mismatch(evaluate("# comment", 1))
    assert "2行" in intro.mismatch(evaluate('print("fire")\nprint(3)', 1))
    assert "余分な空白" in intro.mismatch(evaluate('print("fire ")', 1))
    assert "大文字と小文字" in intro.mismatch(evaluate('print("Fire")', 1))
    assert "つづり" in intro.mismatch(evaluate('print("fier")', 1))
    assert "指定された威力は18" in power.mismatch(evaluate('cast("fire", 12)'))
    assert "変数が使われていません" in power.mismatch(evaluate('cast("fire", 18)'))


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


def test_code_index_attack_examples_execute_at_their_unlock_levels():
    from learning.code_index import ATTACK_EXAMPLES

    for entry in FUNCTIONS:
        if entry.name in ATTACK_EXAMPLES:
            example = ATTACK_EXAMPLES[entry.name]
            enemy = "wind" if entry.name == "and / or / not" else "water"
            result = evaluate(example.code, max(1, entry.level), enemy, enemy_analyzed=False)
            assert result.error is None and result.spells, entry.name
