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
    assert result.function_count == 3


def test_worker_reports_executed_features_without_altering_spell_power():
    repeated = execute('power = int("10") + int("0")\ncast("fire", power)')
    assert set(repeated.features) == {"cast", "int", "variable"}
    assert repeated.spell == fire(10)
    assert repeated.function_count == 2
    other_path = evaluate('if False:\n    print(str(12))\nelse:\n    cast("fire", 10)', level=3)
    assert set(other_path.features) == {"cast", "if", "else"}
    assert other_path.spell == fire(10)
    assert other_path.function_count == 1


def test_spell_efficiency_counts_repeated_calculations_only_on_executed_paths():
    source = 'for n in range(2):\n    cast("fire", n + 10)'
    distinct = evaluate(source, 4, enemy_analyzed=False)
    assert distinct.efficient_cast and distinct.spells == (fire(10), fire(11))
    repeated = evaluate(source.replace("n + 10", "1 + 10"), 4, enemy_analyzed=False)
    assert repeated.repeated_calculation_line == 2 and not repeated.efficient_cast
    branch = evaluate('if False:\n    x = 2 + 2\ncast("fire", 2 + 2)', 3, enemy_analyzed=False)
    assert branch.efficient_cast and branch.spell == fire(4)


def test_try_except_handles_the_named_error_after_chapter_seven_lesson():
    source = 'try:\n    power = int("火")\nexcept ValueError:\n    power = 12\ncast("fire", power)'
    assert evaluate(source, 7).error.kind == "未習得"
    handled = execute(source, 8)
    assert handled.error is None and handled.spell == fire(12) and handled.function_count == 2
    assert "except.ValueError" in handled.features
    ordinary = evaluate(source.replace('"火"', '"9"'), 8)
    assert ordinary.spell == fire(9) and "except.ValueError" not in ordinary.features
    wrong_handler = evaluate(source.replace("ValueError", "ZeroDivisionError"), 8)
    assert wrong_handler.error.kind == "ValueError" and not wrong_handler.spells

    division = evaluate("try:\n    print(6 // 0)\nexcept ZeroDivisionError:\n    print(4)", 8)
    assert division.error is None and division.output == "4\n"
    limited = evaluate("try:\n    while True:\n        pass\nexcept ValueError:\n    print(0)", 8)
    assert limited.error.kind == "実行制限" and limited.output == ""


def test_assert_stops_before_later_statements_and_preserves_print_output():
    source = 'print(6 * 2)\nassert 6 * 2 == 12\ncast("fire", 12)'
    assert evaluate(source, 7).error.kind == "未習得"
    passed = execute(source, 8)
    assert passed.error is None and passed.spell == fire(12) and passed.spell_level == 8
    assert "assert" in passed.features
    failed = evaluate(source.replace("== 12", "== 13"), 8)
    assert failed.error.kind == "AssertionError" and failed.error.line == 2
    assert failed.output == "12\n" and not failed.spells


def test_json_and_virtual_records_are_unlocked_and_isolated_per_run():
    source = 'import json\nimport record\nrecord.write(json.dumps({"hp": 18}))\nprint(json.loads(record.read())["hp"])'
    assert evaluate(source, 8).error.kind == "未習得"
    result = execute(source, 9)
    assert result.error is None and result.output == "18\n"
    assert {"json.dumps", "json.loads", "record.read", "record.write"}.issubset(result.features)
    missing = evaluate("import record\nrecord.read()", 9)
    assert missing.error.kind == "FileNotFoundError"
    corrupt = evaluate('import json\ntry:\n    json.loads("壊れた記録")\nexcept ValueError:\n    print("続行")', 9)
    assert corrupt.error is None and corrupt.output == "続行\n"


def test_loop_casts_are_bounded_and_returned_together():
    result = execute('for i in range(3):\n    cast("fire", 10)', 4)
    assert result.spells == (fire(10),) * 3 and result.spell_level == 4
    assert result.function_count == 2
    overflow = evaluate('for i in range(4):\n    cast("fire", 10)', 4)
    assert overflow.error.kind == "発動回数の上限" and not overflow.spells
    stalled = evaluate('cast("fire", 10)\nwhile True:\n    pass', 4)
    assert stalled.error.kind == "実行制限" and not stalled.spells


def test_custom_magic_uses_defaults_arguments_and_local_variables():
    source = ("bonus = 1\ndef power(base, extra=5):\n    bonus = extra\n    return base + bonus\n"
              'print(bonus)\ncast("fire", power(15))')
    assert evaluate(source, 5).error.kind == "未習得"
    result = execute(source, 6)
    assert result.error is None and result.output == "1\n"
    assert result.spells == (fire(20),) and result.spell_level == 6
    assert {"function", "argument", "default", "return", "scope"}.issubset(result.features)
    assert evaluate("def f(n):\n    return f(n)\nprint(f(0))", 6).error.kind == "実行制限"
    assert evaluate("def f(n):\n    return n\nf()", 6).error.kind == "TypeError"
    missing_local = "n = 2\ndef f():\n    print(n)\n    n = 3\nf()"
    assert evaluate(missing_local, 6).error.kind == "NameError"


def test_for_uses_a_player_chosen_name_for_each_value():
    source = '看板 = "朝市"\nfor 文字 in 看板:\n    print(文字)\nprint(文字)'
    result = execute(source, 4)
    assert result.error is None and result.output == "朝\n市\n市\n"
    assert "direct_for" in result.features
    assert evaluate(source, 3).error.kind == "未習得"
    result = evaluate('for 属性 in ["fire", "water"]:\n    cast(属性, 10)', 5, elements=("fire", "water"))
    assert tuple(spell.element for spell in result.spells) == ("fire", "water")


def test_explicit_spell_targets_are_unlocked_and_preserved_by_the_worker():
    source = 'for 敵番号 in [2, 1]:\n    cast("fire", 10, 敵番号)'
    result = execute(source, 5)
    assert result.error is None and tuple(spell.target for spell in result.spells) == (2, 1)
    assert evaluate('cast("fire", 10, 1)', 4).error.kind == "未習得"
    for invalid in ('"2"', "True", "3"):
        assert evaluate(f'cast("fire", 10, {invalid})', 5).error.kind == "ValueError"


def test_function_reused_in_a_loop_can_cast_multiple_times():
    result = evaluate('def strike(n):\n    cast("fire", n)\nfor i in range(3):\n    strike(10)', 6)
    assert result.spells == (fire(10),) * 3 and "reuse" in result.features
    bad_break = evaluate("def stop():\n    break\nfor i in range(3):\n    stop()", 6)
    assert bad_break.error.kind == "SyntaxError"


def test_collections_are_unlocked_and_bounded():
    source = 'spells = ["fire"]\nspells.append("water")\nprint(spells[1])'
    assert evaluate(source, 4).error.kind == "未習得"
    result = execute(source, 5)
    assert result.output == "water\n" and {"list", "append", "index"}.issubset(result.features)
    assert evaluate("print([1][2])", 5).error.kind == "取り出せない値"
    assert evaluate("items = []\nitems.append(items)", 5).error.kind == "TypeError"
    oversized = "items = []\nfor i in range(17):\n    items.append(i)"
    assert evaluate(oversized, 5).error.kind == "実行制限"


def test_loop_break_and_continue_target_the_innermost_loop():
    result = evaluate("for i in range(2):\n    for j in range(3):\n        if j == 0:\n            continue\n"
                      "        print(i, j)\n        break\n    print(i)", 4)
    assert result.error is None and result.output == "0 1\n0\n1 1\n1\n"
    assert {"for", "range", "break", "continue"}.issubset(result.features)


@pytest.mark.parametrize(
    ("source", "kind", "line"),
    [
        ('print("Fire"', "SyntaxError", 1),
        ("  print(1)", "IndentationError", 1),
        ("x = 4\nprint(missing)", "NameError", 2),
        ('print("x" + 4)', "TypeError", 1),
        ("print(4 / 0)", "ZeroDivisionError", 1),
        ('print("Fire")\ncast("fire", 31)', "ValueError", 2),
        ('cast("ice", 14)', "ValueError", 1),
        ('cast("fire", 10)\ncast("fire", 10)', "発動回数の上限", 2),
        ("while True:\n    pass", "未習得", 1),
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


def test_class_instances_inherit_constructor_and_override_methods():
    source = """class Fox:
    def __init__(self, power):
        self.power = power
    def strike(self):
        return self.power
class StarFox(Fox):
    def strike(self):
        return self.power + 4
a = Fox(10)
b = StarFox(13)
a.power = 8
print(a.strike())
print(b.power)
cast("wind", b.strike())"""
    assert evaluate(source, 6).error.kind == "未習得"
    result = execute(source, 7)
    assert result.error is None and result.output == "8\n13\n"
    assert result.spell.damage == 17 and result.spell.element == "wind" and result.spell_level == 7
    assert {"field", "field_read", "constructor", "method", "inheritance", "instances"} <= set(result.features)


def test_class_scope_keeps_fields_and_methods_in_the_game_instance():
    source = "class Fox:\n    pass\nfox = Fox()\n"
    assert evaluate(source + "print(fox.power)", 7).error.kind == "AttributeError"
    assert evaluate(source + "print((1).real)", 7).error.kind == "TypeError"
    assert evaluate(source + "fox.power = [1]", 7).error.kind == "TypeError"
    assert evaluate("class Fox:\n    def call():\n        return 1", 7).error.kind == "TypeError"
    named_receiver = "class 狐:\n    def __init__(本体, 威力):\n        本体.威力 = 威力\n    def 攻撃(本体):\n        return 本体.威力\nprint(狐(14).攻撃())"
    assert evaluate(named_receiver, 7).output == "14\n"
    recursion = "class Fox:\n    def call(self):\n        return self.call()\nFox().call()"
    assert evaluate(recursion, 7).error.kind == "実行制限"


def test_lesson_modules_expose_only_the_named_functions():
    source = ('from spell_math import boost as add\nimport math as numbers\n'
              'cast("fire", add(8, numbers.isqrt(36)))')
    assert evaluate(source, 7).error.kind == "未習得"
    result = execute(source, 8)
    assert result.spell == fire(14) and result.spell_level == 8
    assert {"from_import", "import_alias", "spell_math.boost", "math.isqrt"} <= set(result.features)
    assert evaluate("from math import cos", 8).error.kind == "ImportError"
    assert evaluate("import math\nprint(math.cos(0))", 8).error.kind == "AttributeError"
    assert evaluate("import math\nprint(math.isqrt(-4))", 8).error.kind == "ValueError"
