import pytest

from interpreter.evaluator import SOURCE_LIMIT, evaluate
from interpreter.worker import execute
from magic.spells import SPARK, fire


@pytest.mark.parametrize("source", ['print("Fire")', "print('Fi' + 're')", 'name = "Fire"\nprint(name)'])
def test_fire_is_triggered_by_result(source):
    result = evaluate(source)
    assert result.spell == SPARK
    assert result.output == "Fire\n"
    assert result.error is None


def test_cast_uses_calculated_power():
    result = evaluate('power = int("10") + 4\nprint(power)\ncast("fire", power)')
    assert result.spell == fire(14)
    assert result.output == "14\n"


@pytest.mark.parametrize(
    ("source", "kind", "line"),
    [
        ('print("Fire"', "SyntaxError", 1),
        ("  print(1)", "IndentationError", 1),
        ("x = 4\nprint(missing)", "NameError", 2),
        ('print("x" + 4)', "TypeError", 1),
        ("print(4 / 0)", "ZeroDivisionError", 1),
        ('print("Fire")\ncast("fire", 31)', "ValueError", 2),
        ('print("Fire")\nprint("Fire")', "発動回数の上限", None),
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
    assert execute('print("Fire")').spell == SPARK
    response = execute("print(1 / 0)")
    assert response.error.kind == "ZeroDivisionError"
    assert response.spell is None
