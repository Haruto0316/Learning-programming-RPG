import pytest

from interpreter.evaluator import SOURCE_LIMIT, evaluate
from interpreter.worker import execute
from magic.spells import SPARK, fire


@pytest.mark.parametrize("source", ['print("fire")', "print('fi' + 're')", 'name = "fire"\nprint(name)'])
def test_printed_element_name_has_no_battle_effect(source):
    result = evaluate(source)
    assert result.spell is None
    assert result.output == "fire\n"
    assert result.error is None


def test_cast_uses_calculated_power():
    result = evaluate('power = int("10") + 4\nprint(power)\ncast("fire", power)')
    assert result.spell == fire(14)
    assert result.output == "14\n"


def test_worker_reports_executed_features_without_altering_spell_power():
    repeated = execute('power = int("10") + int("0")\ncast("fire", power)')
    assert set(repeated.features) == {"cast", "int", "variable"}
    assert repeated.spell == fire(10)
    other_path = evaluate('if False:\n    print(str(12))\nelse:\n    cast("fire", 10)', level=3)
    assert set(other_path.features) == {"cast", "if", "else"}
    assert other_path.spell == fire(10)


@pytest.mark.parametrize(
    ("source", "kind", "line"),
    [
        ('print("Fire"', "SyntaxError", 1),
        ("  print(1)", "IndentationError", 1),
        ("x = 4\nprint(missing)", "NameError", 2),
        ('print("x" + 4)', "TypeError", 1),
        ("print(4 / 0)", "ZeroDivisionError", 1),
        ('print("Fire")\ncast("fire", 31)', "ValueError", 2),
        ('cast("fire", 10)\ncast("fire", 10)', "発動回数の上限", 2),
        ("while True:\n    pass", "未解放", 1),
        ("import os", "使用不可", 1),
        ("print(x.real)", "使用不可", 1),
        ('open("records.json")', "未解放", 1),
        ("print(1000000000 * 1000000000)", "実行制限", 1),
        ("print(" + "+".join("1" for _ in range(60)) + ")", "実行制限", 1),
        ("#" * (SOURCE_LIMIT + 1), "実行制限", None),
    ],
)
def test_diagnostics_discard_effects(source, kind, line):
    result = evaluate(source)
    assert result.error is not None
    assert result.error.kind == kind
    assert result.error.line == line
    assert result.spell is None


def test_worker_can_return_effects_and_errors():
    assert execute('cast("Fire", 14)').spell == SPARK
    response = execute('print("Fire")\nprint(1 / 0)')
    assert response.output == "Fire\n"
    assert response.error.kind == "ZeroDivisionError"
    assert response.spell is None


def test_legacy_magic_name_casing_still_works():
    assert evaluate('cast("Fire", 14)', 1).spell == SPARK
    assert evaluate('cast("FIRE", 14)').spell == SPARK
    multiple = evaluate('print("Fire")\nprint("fire")', 1)
    assert multiple.error is None and multiple.output == "Fire\nfire\n"
    assert multiple.spell is None


def test_syntax_error_explains_the_missing_delimiter():
    response = evaluate('print("First")\nprint("Fire"')
    assert response.error.kind == "SyntaxError" and response.error.line == 2
    assert "閉じる括弧" in response.error.message
    assert response.output == ""
