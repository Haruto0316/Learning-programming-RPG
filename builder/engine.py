"""制作コードのテスト。許可した関数だけを専用ワーカーで評価する。"""

import ast
import json
from collections.abc import Callable
from dataclasses import asdict, dataclass
from multiprocessing.connection import Connection

from builder.missions import COMBAT_INDEX, FALLBACKS, LEARNING_STEPS, MISSIONS, SPELL_DAMAGE_INDEX, Mission
from builder.runtime import (ENEMY_HP, ENEMY_NAME, FIRE_SPELL, FOREST_QUEST, GUIDE, HERB_HEALING, HERB_NAME, HERO_ATTACK, HERO_HP,
                             HERO_MP, HERO_NAME, advance, cast_spell, decode_save, quest_intro, use_herb, victory_lines)
from interpreter.evaluator import LOOP_LIMIT, OUTPUT_LIMIT, Diagnostic, Evaluator, Rejected, Value, fail, read_source
from interpreter.limits import apply_memory_limit
from interpreter.worker import bounded_request

ALLOWED = (
    ast.Module, ast.FunctionDef, ast.arguments, ast.arg, ast.Return, ast.If, ast.Assign, ast.Expr, ast.Name,
    ast.Load, ast.Store, ast.Constant, ast.Call, ast.BinOp, ast.Add, ast.Sub, ast.Mult,
    ast.FloorDiv, ast.Mod, ast.UnaryOp, ast.UAdd, ast.USub, ast.Not,
    ast.Compare, ast.Eq, ast.NotEq, ast.Lt, ast.LtE, ast.Gt, ast.GtE, ast.BoolOp, ast.And, ast.Or, ast.For,
    ast.Dict, ast.Subscript, ast.In, ast.NotIn,
)
FUNCTIONS = {"min": min, "max": max}
BUILDER_REPLY_LIMIT = 64 * 1024


class ProjectEvaluator(Evaluator):
    def __init__(self, tree: ast.Module, mission: Mission, level: int, *, damage: Callable[[int, int], Value] | None = None) -> None:
        # 未解放のファイルに使うお手本も、その課題に必要な書き方で動かす。
        super().__init__(max(mission.level, level))
        self.validate_tree(tree)
        self.mission = mission
        members = tree.body
        self.project_calls = dict(FUNCTIONS)
        self.json_member = {"encode_save": "dumps", "load_saved": "loads"}.get(mission.function)
        json_nodes: set[ast.AST] = set()
        import_nodes: set[ast.AST] = set()
        if damage is not None:
            match members:
                case [ast.ImportFrom(module="combat", level=0, names=[ast.alias(name="damage", asname=None)]) as imported, *rest]:
                    members = rest
                    import_nodes.update((imported, *imported.names))
                    self.project_calls["damage"] = damage
                case _:
                    fail("読み込みの書き方", members[0] if members else tree,
                         "最初に combat.py の damage() を読み込みます。", "1行目に from combat import damage と書きます。")
        if self.json_member is not None:
            match members:
                case [ast.Import(names=[ast.alias(name="json", asname=None)]) as imported, *rest]:
                    members = rest
                    import_nodes.update((imported, *imported.names))
                case _:
                    fail("読み込みの書き方", tree, "最初に json を読み込みます。", "1行目に import json と書きます。")
            for node in ast.walk(tree):
                if (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                        and isinstance(node.func.value, ast.Name) and node.func.value.id == "json"
                        and node.func.attr == self.json_member and not node.keywords):
                    json_nodes.update((node, node.func))
                if isinstance(node, ast.Try) and self.json_member == "loads" and not node.orelse and not node.finalbody:
                    match node.handlers:
                        case [ast.ExceptHandler(type=ast.Name(id="ValueError"), name=None) as handler]:
                            json_nodes.update((node, handler))
        allowed_calls = {*self.project_calls, "print"}
        function_name, params = mission.function, mission.parameters
        if mission.fields:
            if (len(tree.body) != 1 or not isinstance(tree.body[0], ast.ClassDef)
                    or tree.body[0].name != mission.function or tree.body[0].bases or tree.body[0].keywords
                    or tree.body[0].decorator_list or tree.body[0].type_params):
                fail("クラスの書き方", tree, f"class {mission.function}: で始めます。", "このファイルには課題のクラスを1つ書きます。")
            members = tree.body[0].body
            function_name, params = "__init__", ("self", *params)
        expected = f"def {function_name}({', '.join(params)}):"
        if len(members) != 1 or not isinstance(members[0], ast.FunctionDef):
            fail("関数の書き方", tree, f"{expected} を書きます。", "ひな形の行を確認しましょう。")
        function = members[0]
        args = function.args
        names = tuple(arg.arg for arg in args.args)
        if (function.name != function_name or len(names) != len(params) or len(names) != len(set(names))
                or args.posonlyargs or args.kwonlyargs or args.defaults or args.vararg or args.kwarg
                or function.decorator_list or function.returns or function.type_params
                or any(arg.annotation for arg in args.args)):
            fail("関数の書き方", function, f"呼び出される名前は {function_name}、受け取る値は{len(params)}個です。",
                 f"見本は {expected} です。かっこの中の名前は自分で選べます。")
        for name in names:
            if name.startswith("_") or name in allowed_calls or name in ("range", "json"):
                self.unsupported(function)
        loop_ranges = set()
        for loop in (node for node in ast.walk(tree) if isinstance(node, ast.For)):
            self.require(4, loop)
            match loop:
                case ast.For(target=ast.Name(), iter=ast.Call(func=ast.Name(id="range"), keywords=[]), orelse=[]):
                    loop_ranges.add(loop.iter)
                case ast.For(target=ast.Name(), orelse=[]):
                    pass
                case _:
                    self.unsupported(loop)
        for node in ast.walk(tree):
            if node in import_nodes or node in json_nodes:
                continue
            if isinstance(node, ast.Attribute) and mission.fields:
                if not isinstance(node.value, ast.Name) or node.value.id != names[0] or node.attr not in mission.fields:
                    self.unsupported(node)
            elif not isinstance(node, ALLOWED) and not (mission.fields and node is tree.body[0]):
                self.unsupported(node)
            if isinstance(node, ast.Call) and node not in loop_ranges and (
                not isinstance(node.func, ast.Name) or node.func.id not in allowed_calls
            ):
                self.unsupported(node)
            if isinstance(node, ast.Expr) and not (
                isinstance(node.value, ast.Call) and isinstance(node.value.func, ast.Name) and node.value.func.id == "print"
            ):
                self.unsupported(node)
            if isinstance(node, ast.Assign):
                targets = (ast.Name, ast.Attribute) if mission.fields else (ast.Name,)
                if len(node.targets) != 1 or not isinstance(node.targets[0], targets):
                    self.unsupported(node)
            if isinstance(node, ast.Name) and (node.id.startswith("_") or
                    isinstance(node.ctx, ast.Store) and (node.id in allowed_calls or node.id in ("range", "json"))):
                self.unsupported(node)
            if isinstance(node, (ast.Dict, ast.Subscript, ast.In, ast.NotIn)):
                self.require(5, node)
            elif isinstance(node, (ast.If, ast.Compare, ast.BoolOp, ast.Not)) or (
                isinstance(node, ast.Constant) and type(node.value) is bool
            ):
                self.require(3, node)
            elif isinstance(node, (ast.Assign, ast.BinOp)) or (
                isinstance(node, ast.Call) and node.func.id != "print"
            ):
                self.require(2, node)
        self.function = function
        self.parameters = names
        if mission.fields:
            self.define_class(tree.body[0])

    def invoke(self, *inputs: Value) -> Value:
        self.iterations = 0
        self.output = ""
        self.features.discard("damage")
        self.features.discard(f"json.{self.json_member}")
        if self.mission.fields:
            instance = self.construct(self.classes[self.mission.function], list(inputs), self.function)
            for field in self.mission.fields:
                if field not in instance.fields:
                    fail("値がありません", self.function, f"self.{field} に値が入っていません。", "受け取った値を self. の後ろの名前に入れましょう。")
            return tuple(instance.fields[field] for field in self.mission.fields)
        self.values = dict(zip(self.parameters, inputs))
        found, value = self.return_value(self.function.body)
        if not found:
            fail("答えがありません", self.function, "return の後ろに答えを書きます。", "if の条件に合わないときも、答えが出るか確認しましょう。")
        if "damage" in self.project_calls and "damage" not in self.features:
            fail("関数が呼ばれていません", self.function, "読み込んだ damage() を使いましょう。", "damage(hp, power) でHPと威力を渡します。")
        if self.json_member is not None and f"json.{self.json_member}" not in self.features:
            fail("関数が呼ばれていません", self.function, f"json.{self.json_member}() を使いましょう。", self.mission.hints[0])
        return value

    def return_value(self, statements: list[ast.stmt]) -> tuple[bool, Value]:
        for statement in statements:
            self.tick(statement)
            if isinstance(statement, ast.Return):
                return True, self.value(statement.value) if statement.value is not None else None
            if isinstance(statement, ast.If):
                found, value = self.return_value(statement.body if self.value(statement.test) else statement.orelse)
                if found:
                    return True, value
            elif isinstance(statement, ast.For):
                for value in self.for_values(statement):
                    self.iterations += 1
                    if self.iterations > LOOP_LIMIT:
                        fail("実行制限", statement, "繰り返しは合計64回までです。", "回数や一覧の中身を減らしてください。")
                    self.values[statement.target.id] = value
                    found, value = self.return_value(statement.body)
                    if found:
                        return True, value
            elif isinstance(statement, ast.Try):
                try:
                    found, value = self.return_value(statement.body)
                except Rejected as error:
                    if error.diagnostic.kind != "ValueError":
                        raise
                    found, value = self.return_value(statement.handlers[0].body)
                if found:
                    return True, value
            else:
                super().statements([statement])
        return False, None

    def value(self, node: ast.expr) -> Value:
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
            return self.call_record_module("json", node.func.attr, node.args, node)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in self.project_calls:
            self.tick(node)
            name = node.func.id
            hint = "例  damage(hp, power)" if name == "damage" else "例  max(0, amount)"
            if len(node.args) != 2:
                fail("数が必要です", node, f"{name}() のかっこの中には数を2つ書きます。", hint)
            first, second = (self.value(arg) for arg in node.args)
            if type(first) is not int or type(second) is not int:
                fail("値の種類", node, f"{name}() には整数を渡します。", hint)
            self.features.add(name)
            return self.project_calls[name](first, second)
        return super().value(node)

    @staticmethod
    def unsupported(node: ast.AST) -> None:
        fail("使用不可", node, "この書き方は王国の復旧では使えません。", "F4の「書き方・魔法」で使える書き方を見られます。")

    def require(self, level: int, node: ast.AST) -> None:
        if self.level < level:
            _, lesson = LEARNING_STEPS[level - 1]
            fail("未習得", node, "この書き方はまだ使えません。", f"戦闘チュートリアルの「{lesson}」を終えましょう。")


@dataclass(frozen=True)
class Report:
    summary: str
    output: str = ""
    error: Diagnostic | None = None

    @property
    def passed(self) -> bool:
        return self.error is None


def _verify(index: int, source: bytes, level: int) -> Report:
    mission = MISSIONS[index]
    evaluator = None
    printed = ""
    try:
        damage = (ProjectEvaluator(ast.parse(FALLBACKS[COMBAT_INDEX]), MISSIONS[COMBAT_INDEX], level).invoke
                  if index == SPELL_DAMAGE_INDEX else None)
        evaluator = ProjectEvaluator(ast.parse(source.decode("utf-8")), mission, level, damage=damage)
        if index == 0:
            name = evaluator.invoke()
            if type(name) is not str or not name.strip() or len(name) > 24 or not name.isprintable():
                return Report("タイトルを確認してください。", evaluator.output, Diagnostic(
                    "テスト不合格", None, "タイトルは1〜24文字の文字列にします。", "半角の引用符でゲーム名を囲みます。"))
            return Report("タイトルの表示に合格しました。", evaluator.output + name)
        if mission.function == "restoration_message":
            message = evaluator.invoke()
            if type(message) is not str or not message.strip() or len(message) > 28 or not message.isprintable():
                return Report("復旧後の文を確認してください。", evaluator.output, Diagnostic(
                    "テスト不合格", None, "表示する一文は1〜28文字にします。", "半角の引用符で、書いた一文を囲みます。"))
            return Report("復旧後の一文のテストに合格しました。", evaluator.output + message)
        for inputs, expected in mission.cases:
            actual = evaluator.invoke(*inputs)
            printed = printed or evaluator.output
            if mission.function == "encode_save" and type(actual) is str:
                try:
                    actual = json.loads(actual)
                except ValueError:
                    pass
            fields_match = not mission.fields or all(type(value) is type(wanted) for value, wanted in zip(actual, expected))
            if isinstance(actual, dict) and isinstance(expected, dict):
                fields_match = actual.keys() == expected.keys() and all(type(actual[key]) is type(value) for key, value in expected.items())
            if not fields_match or type(actual) is not type(expected) or actual != expected:
                call = f"{mission.function}{inputs}"
                output = evaluator.output or printed
                return Report("テストが不合格でした。", f"{output}{call}\n結果 {str(actual)[:30]}\n期待 {expected}",
                              Diagnostic("テスト不合格", None, f"{call} の答えを確認しましょう。", f"期待する値は {expected!r} です。"))
        return Report(f"全{len(mission.cases)}件に合格しました。", printed + "\n".join(
            f"{mission.function}{inputs} → {expected}" for inputs, expected in mission.cases))
    except Rejected as error:
        output = (evaluator.output if evaluator is not None else "") or printed
        return Report("コードを確認してください。", output, error.diagnostic)
    except SyntaxError as error:
        return Report("コードを確認してください。", error=Diagnostic(
            "SyntaxError", error.lineno, "Pythonの書き方に誤りがあります。", "かっこ、引用符、コロン、字下げを確認します。"))


def _preview(sources: tuple[tuple[int, bytes, int], ...]) -> Report:
    evaluators = {}
    for index, source, level in sorted(sources):
        damage = evaluators[COMBAT_INDEX].invoke if index == SPELL_DAMAGE_INDEX else None
        evaluators[index] = ProjectEvaluator(ast.parse(source.decode("utf-8")), MISSIONS[index], level, damage=damage)
    (title, damage, outcome, experience, item_count, heal, level_for,
     make_enemy, make_player, make_item, make_spell, make_npc, make_quest,
     spell_damage, pack_save, encode_save, load_saved, next_position, next_scene, restoration_message
     ) = (evaluators[index].invoke for index in range(len(MISSIONS)))
    try:
        if (next_position(3, 2, 1, 0) != {"x": 3, "y": 2}
                or next_scene(next_scene("title", "enter"), "talk") != "talk"):
            return Report("王都の画面を確認してください。", error=Diagnostic(
                "統合テスト不合格", None, "壁か画面の切り替えが想定どおりに動きません。", "座標と画面名を確認しましょう。"))
        hero_name, hero, attack = make_player(HERO_NAME, HERO_HP, HERO_ATTACK)
        maximum_hp = hero
        enemy_name, enemy = make_enemy(ENEMY_NAME, ENEMY_HP)
        herb_name, amount = make_item(HERB_NAME, HERB_HEALING)
        herbs = item_count("herb")
        initial_enemy = enemy
        quest = make_quest(*FOREST_QUEST)
        lines = [title(), *quest_intro(make_npc(*GUIDE), quest), f"{herb_name} {herbs}個", f"{hero_name} HP {hero} ／ {enemy_name} HP {enemy}"]
        hero, enemy, state = advance(hero, enemy, True, damage, outcome, attack=attack)
        lines.append(f"防御  自分 {hero} ／ {enemy_name} {enemy}")
        recovery = use_herb(hero, herbs, heal, amount=amount, maximum_hp=maximum_hp)
        lines.append(f"{herb_name}  HP {hero} → {recovery[0]} ／ 残り {recovery[1]}個")
        valid = (hero, enemy, state) == (18, 12, "ongoing") and recovery == (20, 1)
        spell = make_spell(*FIRE_SPELL)
        cast_result = cast_spell(recovery[0], enemy, HERO_MP, spell, damage, outcome, spell_damage=spell_damage)
        if valid and cast_result == (16, 4, "ongoing", 2):
            hero, enemy, _, mp = cast_result
            lines.append(f"{spell[0]}  {enemy_name} HP {enemy} ／ 残りMP {mp}")
            snapshot = (hero, enemy, recovery[1], mp, 0)
            restored = decode_save(encode_save(pack_save(*snapshot)), maximum_hp, initial_enemy, herbs, decode=load_saved)
            if restored != snapshot:
                return Report("セーブデータの統合テストに不合格でした。", error=Diagnostic(
                    "統合テスト不合格", None, "保存前と読み込み後の値が違います。", "辞書を文字にする処理と、読み戻す処理を確認しましょう。"))
            lines.append(f"セーブ・ロード  HP {restored[0]} ／ MP {restored[3]}")
            hero, enemy, state = advance(hero, enemy, False, damage, outcome, attack=attack)
            lines.append(f"攻撃  自分 {hero} ／ {enemy_name} {enemy}")
            if (hero, enemy, state) == (16, 0, "victory"):
                lines.extend((*victory_lines(experience, level_for, enemy_name, quest), restoration_message()))
                return Report("タイトルから勝利までの動作を確認しました。", "\n".join(lines))
    except (Rejected, ValueError):
        pass
    printed = "".join(evaluator.output for evaluator in evaluators.values())[:OUTPUT_LIMIT]
    return Report("戦闘の統合テストに不合格でした。", printed, Diagnostic(
        "統合テスト不合格", None, "防御、薬草、魔法と攻撃で勝利する流れを確認できません。", "ダメージ計算、勝敗判定、薬草の回復を確認しましょう。"))


def _worker(sources: tuple[tuple[int, bytes, int], ...], preview: bool, outbound: Connection) -> None:
    with outbound:
        apply_memory_limit()
        reports = tuple(_verify(*row) for row in sources)
        if preview and len(sources) == len(MISSIONS) and all(report.passed for report in reports):
            reports = (*reports, _preview(sources))
        outbound.send_bytes(json.dumps({"reports": [asdict(report) for report in reports]}).encode("ascii"))


def verify(sources: tuple[tuple[int, str], ...], *, preview: bool = False,
           level: int = 0, draft_index: int | None = None) -> tuple[Report, ...]:
    try:
        # 保存済みの合格コードは、別の旅でレッスンの進み具合が戻っても動かせる。
        rows = tuple((index, read_source(source), level if draft_index in (None, index) else len(LEARNING_STEPS))
                     for index, source in sources)
        data = bounded_request(_worker, (rows, preview), reply_limit=BUILDER_REPLY_LIMIT)
    except Rejected as error:
        return (Report("コードを確認してください。", error=error.diagnostic),)
    except TimeoutError:
        return (Report("テストは時間の上限に達しました。", error=Diagnostic(
            "実行制限", None, "制作コードの計算に時間がかかりました。", "式や文を短くして、もう一度テストしてください。")),)
    except (OSError, EOFError, ValueError):
        return (Report("評価ワーカーの結果を取得できませんでした。", error=Diagnostic(
            "実行環境エラー", None, "制作コードのテストを終了しました。", "もう一度テストを押してください。")),)
    return tuple(Report(row["summary"], row["output"], Diagnostic(**row["error"]) if row["error"] else None)
                 for row in data["reports"])
