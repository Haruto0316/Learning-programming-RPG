"""戦闘と練習用の許可リスト式 AST 評価器。"""

import ast
import json
import math
import operator
import time
from collections.abc import Iterable
from dataclasses import dataclass
from typing import Literal, NoReturn

from interpreter.game_api import VirtualRecord, boost, double
from magic.spells import ELEMENTS, FIRE_NAME, Spell, element_unlock_hint, elemental_spell

SOURCE_LIMIT = 8192
OUTPUT_LIMIT = 512
VALUE_LIMIT = 1_000_000_000
TEXT_LIMIT = 256
NODE_LIMIT = 512
DEPTH_LIMIT = 32
STEP_LIMIT = 1000
TIME_LIMIT = 0.1
LOOP_LIMIT = 64
CAST_LIMIT = 3
APIS = {"print", "cast", "int", "float", "str"}
LESSON_TITLES = ("はじめての火花", "威力を変える", "相手に合わせて選ぶ", "繰り返す魔法", "魔法の管理", "魔法の創造",
                 "生命の創造", "魔法の統合", "魔法を組み合わせる", "手順をつなぐ", "ひとつの仕組みにまとめる")
COLLECTION_LIMIT = 16
LESSON_MODULES = {
    "spell_math": {"boost": (2, boost), "double": (1, double)},
    "math": {"isqrt": (1, math.isqrt)},
}
RECORD_MODULES = {"json": {"dumps", "loads"}, "record": {"write", "read"}}
MODULE_MEMBERS = LESSON_MODULES | RECORD_MODULES
CALL_DEPTH_LIMIT = 8
BINARY_OPS = {
    ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
    ast.Div: operator.truediv, ast.FloorDiv: operator.floordiv, ast.Mod: operator.mod,
}
COMPARISONS = {ast.Eq: operator.eq, ast.NotEq: operator.ne, ast.Lt: operator.lt,
               ast.LtE: operator.le, ast.Gt: operator.gt, ast.GtE: operator.ge}
type Scalar = int | float | str | bool | None
type Value = Scalar | list[Scalar] | tuple[Scalar, ...] | set[Scalar] | dict[Scalar, Scalar] | Instance


@dataclass(frozen=True)
class Diagnostic:
    kind: str
    line: int | None
    message: str
    hint: str


@dataclass(frozen=True)
class Outcome:
    output: str = ""
    spells: tuple[Spell, ...] = ()
    error: Diagnostic | None = None
    spell_level: int = 0
    variable_power: bool = False
    features: tuple[str, ...] = ()
    analyzes_enemy: bool = False
    function_count: int = 0
    repeated_calculation_line: int | None = None

    @property
    def efficient_cast(self) -> bool:
        return bool(self.spells) and self.repeated_calculation_line is None

    @property
    def analysis_cost(self) -> int:
        calls = APIS | {"function", "method", "instance", "range", "append", "module_call"}
        return 2 if self.analyzes_enemy and calls.intersection(self.features) else 0

    @property
    def spell(self) -> Spell | None:
        return self.spells[0] if self.spells else None


class BreakLoop(Exception):
    pass


class ContinueLoop(Exception):
    pass


class Rejected(Exception):
    def __init__(self, diagnostic: Diagnostic) -> None:
        self.diagnostic = diagnostic


class FunctionReturn(Exception):
    def __init__(self, value: Value) -> None:
        self.value = value


@dataclass
class Function:
    parameters: tuple[str, ...]
    defaults: tuple[Scalar, ...]
    local_names: frozenset[str]
    body: list[ast.stmt]
    calls: int = 0


@dataclass(frozen=True)
class ClassSpec:
    name: str
    methods: dict[str, Function]
    inherited: bool


@dataclass(eq=False, repr=False)
class Instance:
    specification: ClassSpec
    fields: dict[str, Scalar]

    def __repr__(self) -> str:
        return f"<{self.specification.name} の実体>"


def fail(kind: str, node: ast.AST, message: str, hint: str) -> NoReturn:
    raise Rejected(Diagnostic(kind, getattr(node, "lineno", None), message, hint))


def read_source(source: str) -> bytes:
    too_long = Diagnostic("実行制限", None, "コードが長すぎます。", "8 KiB以内に短くしてください。")
    if len(source) > SOURCE_LIMIT:
        raise Rejected(too_long)
    try:
        raw = source.encode("utf-8")
    except UnicodeError as error:
        raise Rejected(Diagnostic("入力エラー", None, "入力に使えない文字があります。", "文字を入力し直してください。")) from error
    if len(raw) > SOURCE_LIMIT:
        raise Rejected(too_long)
    return raw


class Evaluator:
    def __init__(self, level: int = 2, enemy_element: str = FIRE_NAME, elements: tuple[str, ...] | None = None,
                 enemy_analyzed: bool | None = None) -> None:
        self.values: dict[str, Value] = {}
        self.global_values = self.values
        self.functions: dict[str, Function] = {}
        self.classes: dict[str, ClassSpec] = {}
        self.modules: dict[str, str] = {}
        self.imported_functions: dict[str, tuple[str, str]] = {}
        self.instances_created = 0
        self.local_names: frozenset[str] = frozenset()
        self.call_depth = 0
        self.enclosing_loop = False
        self.output = ""
        self.spells: list[Spell] = []
        self.level = level
        self.enemy_element = enemy_element
        # None はチュートリアルなど、練習用の属性を使う評価。
        self.enemy_analyzed = enemy_analyzed
        self.analyzes_enemy = False
        self.elements = elements if elements is not None else ELEMENTS if level >= 3 else (FIRE_NAME,)
        self.used_branch = False
        self.loop_depth = 0
        self.iterations = 0
        self.variable_reads = 0
        self.variable_power = False
        self.features: set[str] = set()
        self.called_functions: set[tuple[str, str | int]] = set()
        self.record = VirtualRecord()
        self.calculations: set[tuple[str, tuple[str, ...]]] = set()
        self.repeated_calculation_line: int | None = None
        self.steps = 0
        self.deadline = time.monotonic() + TIME_LIMIT

    def limit(self, node: ast.AST) -> None:
        if time.monotonic() >= self.deadline:
            fail("実行制限", node, "実行時間の上限を超えました。", "式や文を短くしてください。")

    def validate_tree(self, root: ast.AST) -> None:
        stack = [(root, 0)]
        count = 0
        while stack:
            node, depth = stack.pop()
            self.limit(node)
            count += 1
            if count > NODE_LIMIT or depth > DEPTH_LIMIT:
                fail("実行制限", node, "コードの構造が複雑すぎます。", "式を小さな代入に分けてください。")
            stack.extend((child, depth + 1) for child in ast.iter_child_nodes(node))

    def tick(self, node: ast.AST) -> None:
        self.steps += 1
        self.limit(node)
        if self.steps > STEP_LIMIT:
            fail("実行制限", node, "命令数の上限に達しました。", "文や式を減らしてください。")

    def run(self, source: str) -> Outcome:
        tree = ast.parse(source, mode="exec")
        self.validate_tree(tree)
        self.statements(tree.body)
        if self.spells and any(feature.startswith(("json.", "record.")) for feature in self.features):
            level = 9
        elif self.spells and self.features.intersection(("module_call", "assert")):
            level = 8
        elif self.spells and "method" in self.features:
            level = 7
        elif self.spells and "function" in self.features:
            level = 6
        elif self.spells and self.features.intersection(("list", "tuple", "dict", "set", "index", "append", "in")):
            level = 5
        elif self.spells and self.iterations:
            level = 4
        elif self.spells and self.level >= 3 and (self.used_branch or self.spells[0].element != FIRE_NAME):
            level = 3
        else:
            level = min(2, self.level) if self.spells else 0
        return Outcome(self.output, tuple(self.spells), spell_level=level, variable_power=self.variable_power,
                       features=tuple(sorted(self.features)), analyzes_enemy=self.analyzes_enemy,
                       function_count=len(self.called_functions), repeated_calculation_line=self.repeated_calculation_line)

    def record_calculation(self, node: ast.AST, operation: str, *arguments: Scalar) -> None:
        if self.enemy_analyzed is None or self.repeated_calculation_line is not None:
            return
        key = (operation, tuple(repr(argument) for argument in arguments))
        if key in self.calculations:
            self.repeated_calculation_line = node.lineno
        else:
            self.calculations.add(key)

    def statements(self, statements: list[ast.stmt]) -> None:
        for statement in statements:
            self.tick(statement)
            match statement:
                case ast.Assign(targets=[ast.Name(id=name)], value=expression):
                    self.require(2, statement)
                    self.check_variable(name, statement)
                    self.values[name] = self.value(expression)
                case ast.Expr(value=expression):
                    self.value(expression)
                case ast.Return(value=expression):
                    self.require(6, statement)
                    if not self.call_depth:
                        fail("SyntaxError", statement, "return は関数の中に書きます。", "def の下で字下げしましょう。")
                    self.features.add("return")
                    raise FunctionReturn(self.value(expression) if expression is not None else None)
                case ast.FunctionDef():
                    self.define_function(statement)
                case ast.ClassDef():
                    self.define_class(statement)
                case ast.Import() | ast.ImportFrom():
                    self.import_module(statement)
                case ast.Try():
                    self.try_statement(statement)
                case ast.Assert(test=test, msg=None):
                    self.require(8, statement)
                    if not self.value(test):
                        fail("AssertionError", statement, "テストに失敗しました。assert の後ろの条件が成り立っていません。",
                             "print() で実際の値を表示し、予想した値と見比べましょう。")
                    self.features.add("assert")
                case ast.Assign(targets=[ast.Attribute(value=receiver, attr=name)], value=expression):
                    instance = self.instance(receiver, name, statement)
                    if name in instance.specification.methods:
                        fail("使用できない名前", statement, "メソッドと同じ名前です。", "値とメソッドには別の名前を使いましょう。")
                    if name not in instance.fields:
                        self.check_collection_size(len(instance.fields) + 1, statement)
                    instance.fields[name] = self.scalar(expression)
                    self.features.add("field")
                case ast.If():
                    self.require(3, statement)
                    self.used_branch = True
                    self.branch(statement)
                case ast.For(target=ast.Name(id=name), orelse=[]):
                    self.require(4, statement)
                    self.check_variable(name, statement)
                    for value in self.for_values(statement):
                        self.values[name] = value
                        if not self.loop_body(statement):
                            break
                case ast.While(test=test, orelse=[]):
                    self.require(4, statement)
                    self.features.add("while")
                    while self.value(test):
                        if not self.loop_body(statement):
                            break
                case ast.Break() | ast.Continue():
                    self.require(4, statement)
                    if not self.loop_depth:
                        fail("SyntaxError", statement, "break と continue は繰り返しの中で使います。", "for や while の下で字下げして書きましょう。")
                    if isinstance(statement, ast.Break):
                        self.features.add("break")
                        raise BreakLoop
                    self.features.add("continue")
                    raise ContinueLoop
                case ast.Pass() if self.loop_depth:
                    continue
                case _:
                    self.unsupported(statement)

    def try_statement(self, node: ast.Try) -> None:
        self.require(8, node)
        if len(node.handlers) != 1 or node.orelse or node.finalbody:
            fail("使用不可", node, "このゲームでは try と except を1つずつ書きます。", "例は except ValueError: です。")
        handler = node.handlers[0]
        if (handler.name is not None or not isinstance(handler.type, ast.Name)
                or handler.type.id not in ("ValueError", "ZeroDivisionError", "FileNotFoundError")):
            fail("使用不可", handler, "except の後ろに、この章までに学んだエラー名を書きます。", "数への変換なら ValueError、0で割ったときは ZeroDivisionError です。")
        kind = handler.type.id
        if kind == "FileNotFoundError":
            self.require(9, handler)
        self.features.add("try")
        try:
            self.statements(node.body)
        except Rejected as error:
            if error.diagnostic.kind != kind:
                raise
            self.features.add(f"except.{kind}")
            self.statements(handler.body)

    def import_module(self, node: ast.Import | ast.ImportFrom) -> None:
        if self.call_depth or self.loop_depth:
            self.unsupported(node)
        if isinstance(node, ast.ImportFrom):
            if node.level or node.module not in MODULE_MEMBERS:
                self.unsupported(node)
            if any(alias.name not in MODULE_MEMBERS[node.module] for alias in node.names):
                fail("ImportError", node, "指定した関数はこのモジュールにありません。", "コード図鑑にある名前を確認しましょう。")
            self.require(9 if node.module in RECORD_MODULES else 8, node)
            for alias in node.names:
                name = alias.asname or alias.name
                self.bind_import(name, node)
                self.imported_functions[name] = (node.module, alias.name)
            self.features.add("from_import")
        else:
            if any(alias.name not in MODULE_MEMBERS for alias in node.names):
                self.unsupported(node)
            self.require(9 if any(alias.name in RECORD_MODULES for alias in node.names) else 8, node)
            for alias in node.names:
                name = alias.asname or alias.name
                self.bind_import(name, node)
                self.modules[name] = alias.name
        self.features.add("import")
        if any(alias.asname for alias in node.names):
            self.features.add("import_alias")

    def bind_import(self, name: str, node: ast.AST) -> None:
        self.check_variable(name, node)
        self.global_values.pop(name, None)
        self.functions.pop(name, None)
        self.classes.pop(name, None)
        self.modules.pop(name, None)
        self.imported_functions.pop(name, None)

    def visible_import(self, name: str) -> bool:
        return name not in self.local_names and name not in self.values and name not in self.global_values

    def call_module(self, module: str, name: str, args: list[ast.expr], node: ast.AST) -> Value:
        if name not in MODULE_MEMBERS[module]:
            fail("AttributeError", node, "指定した関数はこのモジュールにありません。", "コード図鑑にある名前を使いましょう。")
        if module in RECORD_MODULES:
            return self.call_record_module(module, name, args, node)
        arity, calculate = LESSON_MODULES[module][name]
        values = [self.value(arg) for arg in args]
        if len(values) != arity or any(type(value) is not int for value in values):
            fail("TypeError", node, "関数に渡す整数の個数を確認しましょう。", f"{name}() には整数を{arity}個渡します。")
        try:
            result = calculate(*values)
        except ValueError:
            fail("ValueError", node, "この関数には0以上の整数を渡します。", "例は math.isqrt(81) です。")
        self.called_functions.add((module, name))
        self.features.update(("module_call", f"{module}.{name}"))
        self.record_calculation(node, f"{module}.{name}", *values)
        return self.checked(result, node)

    def call_record_module(self, module: str, name: str, args: list[ast.expr], node: ast.AST) -> Value:
        count = 0 if (module, name) == ("record", "read") else 1
        if len(args) != count:
            fail("TypeError", node, f"{module}.{name}() に渡す値は{count}個です。", "かっこの中に書く値の数を確認しましょう。")
        value = self.value(args[0]) if args else None
        self.called_functions.add((module, name))
        self.features.update(("module_call", f"{module}.{name}"))
        if module == "record":
            if name == "read":
                try:
                    return self.record.read()
                except FileNotFoundError as error:
                    fail("FileNotFoundError", node, str(error), "先に record.write() で記録するか、except FileNotFoundError を使います。")
            if not isinstance(value, str):
                fail("TypeError", node, "record.write() には文字列を渡します。", "辞書を保存するときは json.dumps() で文字列に変えましょう。")
            self.record.write(value)
            return None
        if name == "loads":
            if not isinstance(value, str):
                fail("TypeError", node, "json.loads() にはJSONの文字列を渡します。", "記録の文字列を読み込んでから変換しましょう。")
            try:
                value = json.loads(value)
            except ValueError:
                fail("ValueError", node, "JSONの形が壊れていて読めません。", "引用符やかっこを確認するか、except ValueError で読み込めないときの処理を書きましょう。")
        if not isinstance(value, dict) or any(type(key) is not str or type(item) not in (int, float, str, bool, type(None))
                                              for key, item in value.items()):
            fail("ValueError", node, "この章では、文字列の鍵と文字や数などを持つ辞書を扱います。", '例は {"hp": 20} です。')
        self.check_collection_size(len(value), node)
        for key, item in value.items():
            self.checked(key, node)
            self.checked(item, node)
        return self.checked(json.dumps(value, ensure_ascii=False), node) if name == "dumps" else value

    def define_function(self, node: ast.FunctionDef) -> None:
        self.require(6, node)
        if self.call_depth or self.loop_depth:
            self.unsupported(node)
        function = self.parse_function(node)
        self.values.pop(node.name, None)
        self.classes.pop(node.name, None)
        self.modules.pop(node.name, None)
        self.imported_functions.pop(node.name, None)
        self.functions[node.name] = function

    def parse_function(self, node: ast.FunctionDef, *, method: bool = False) -> Function:
        args = node.args
        if (node.decorator_list or node.returns or node.type_params
                or args.posonlyargs or args.vararg or args.kwonlyargs or args.kwarg
                or any(arg.annotation is not None for arg in args.args)):
            fail("使用不可", node, "関数は外側に置き、名前と通常の引数を書きます。", "例は def power(base, bonus=3): です。")
        if not (method and node.name == "__init__"):
            self.check_variable(node.name, node)
        names = tuple(arg.arg for arg in args.args)
        if method and len(args.defaults) >= len(names):
            fail("TypeError", node, "メソッドの最初に、呼び出した実体を受け取る引数を書きます。", "通常は def power(self): と書きます。")
        if len(names) != len(set(names)):
            fail("SyntaxError", node, "同じ引数の名前が重複しています。", "引数には別々の名前を付けます。")
        for name in names:
            self.check_variable(name, node)
        assigned = {item.id for item in ast.walk(node) if isinstance(item, ast.Name) and isinstance(item.ctx, ast.Store)}
        defaults = tuple(self.scalar(item) for item in args.defaults)
        return Function(names, defaults, frozenset((*names, *assigned)), node.body)

    def define_class(self, node: ast.ClassDef) -> None:
        self.require(7, node)
        self.check_variable(node.name, node)
        if self.call_depth or self.loop_depth or node.keywords or node.decorator_list or node.type_params or len(node.bases) > 1:
            self.unsupported(node)
        methods = {}
        if node.bases:
            base = node.bases[0]
            if not isinstance(base, ast.Name) or base.id not in self.classes or base.id in self.values:
                fail("NameError", base, "元のクラスが見つかりません。", "先に元のクラスを書き、かっこにその名前を入れます。")
            methods.update(self.classes[base.id].methods)
        for statement in node.body:
            self.tick(statement)
            if isinstance(statement, ast.Pass):
                continue
            if not isinstance(statement, ast.FunctionDef) or statement.name == "append":
                self.unsupported(statement)
            methods[statement.name] = self.parse_function(statement, method=True)
        self.functions.pop(node.name, None)
        self.modules.pop(node.name, None)
        self.imported_functions.pop(node.name, None)
        self.values.pop(node.name, None)
        self.classes[node.name] = ClassSpec(node.name, methods, bool(node.bases))
        self.features.add("class")

    def instance(self, receiver: ast.expr, name: str, node: ast.AST) -> Instance:
        if self.level < 7 or name.startswith("_") or isinstance(receiver, ast.Name) and receiver.id == "enemy":
            self.unsupported(node)
        value = self.value(receiver)
        if not isinstance(value, Instance):
            fail("TypeError", node, "ここではクラスから作った実体の値やメソッドを使います。", "例は fox.power または fox.attack() です。")
        return value

    def construct(self, specification: ClassSpec, arguments: list[Value], node: ast.AST) -> Instance:
        self.called_functions.add(("class", specification.name))
        instance = Instance(specification, {})
        constructor = specification.methods.get("__init__")
        if constructor is not None:
            if self.invoke_function(constructor, [instance, *arguments], node, count_callable=False) is not None:
                fail("TypeError", node, "__init__ は初期の値を入れる処理です。", "__init__ の中の return の後ろに値を書かないようにします。")
            self.features.add("constructor")
        elif arguments:
            fail("TypeError", node, "このクラスのかっこに値は入りません。", "値を渡すには __init__ を書きましょう。")
        self.features.add("instance")
        self.instances_created += 1
        if self.instances_created >= 2:
            self.features.add("instances")
        if specification.inherited:
            self.features.add("inheritance")
        return instance

    def invoke_function(self, function: Function, arguments: list[Value], node: ast.AST,
                        *, count_callable: bool = True) -> Value:
        if self.call_depth >= CALL_DEPTH_LIMIT:
            fail("実行制限", node, "関数を呼び出せる深さは8回までです。", "関数の中で同じ関数を繰り返し呼ぶ部分を見直します。")
        missing = len(function.parameters) - len(arguments)
        if not 0 <= missing <= len(function.defaults):
            fail("TypeError", node, "関数に渡す値の数が合いません。", "def の行にある引数と呼び出す側のかっこを見比べます。")
        if count_callable:
            self.called_functions.add(("defined", function.body[0].lineno))
        self.features.add("function")
        if arguments:
            self.features.add("argument")
        if missing:
            self.features.add("default")
            arguments.extend(function.defaults[-missing:])
        if function.local_names.intersection(self.global_values):
            self.features.add("scope")
        function.calls += 1
        if function.calls > 1:
            self.features.add("reuse")

        previous = self.values, self.local_names, self.loop_depth, self.enclosing_loop
        self.values = dict(zip(function.parameters, arguments))
        self.local_names = function.local_names
        self.enclosing_loop = self.enclosing_loop or bool(self.loop_depth)
        self.loop_depth = 0
        self.call_depth += 1
        try:
            self.statements(function.body)
        except FunctionReturn as result:
            return result.value
        finally:
            self.call_depth -= 1
            self.values, self.local_names, self.loop_depth, self.enclosing_loop = previous
        return None

    @staticmethod
    def check_variable(name: str, node: ast.AST) -> None:
        if name in APIS or name in ("enemy", "range") or name.startswith("_"):
            fail("使用できない名前", node, "その名前は変数に使用できません。", "power などの名前を使ってください。")

    def numbers(self, args: list[ast.expr], node: ast.AST) -> range:
        values = [self.value(arg) for arg in args]
        if not 1 <= len(values) <= 3 or any(type(value) is not int for value in values):
            fail("TypeError", node, "range() には整数を1〜3個書きます。", "range(3) は 0、1、2 の順に使います。")
        if len(values) == 3 and values[2] == 0:
            fail("ValueError", node, "range() の3つ目は0にできません。", "1なら1ずつ増え、-1なら1ずつ減ります。")
        self.called_functions.add(("builtin", "range"))
        return range(*values)

    def for_values(self, node: ast.For) -> Iterable[Scalar]:
        if isinstance(node.iter, ast.Call) and isinstance(node.iter.func, ast.Name) and node.iter.func.id == "range":
            if node.iter.keywords:
                self.unsupported(node.iter)
            self.features.update(("for", "range"))
            return self.numbers(node.iter.args, node)
        values = self.value(node.iter)
        if not isinstance(values, (str, list, tuple, dict)):
            fail("TypeError", node, "for の in の後ろには、文字列や一覧などを書きます。",
                 '例は for 文字 in "火水風": です。回数を決めるなら range() を使えます。')
        self.features.update(("for", "direct_for"))
        return values

    def loop_body(self, node: ast.For | ast.While) -> bool:
        self.iterations += 1
        if self.iterations > LOOP_LIMIT:
            fail("実行制限", node, "繰り返しは1回の実行で合計64回までです。", "回数を減らすか、while が終わる条件を確認しましょう。")
        self.tick(node)
        self.loop_depth += 1
        try:
            self.statements(node.body)
        except BreakLoop:
            return False
        except ContinueLoop:
            pass
        finally:
            self.loop_depth -= 1
        return True

    def branch(self, statement: ast.If, kind: str = "if") -> None:
        self.features.add(kind)
        if self.value(statement.test):
            self.statements(statement.body)
        elif statement.orelse:
            alternative = statement.orelse[0]
            if isinstance(alternative, ast.If) and alternative.col_offset == statement.col_offset:
                self.tick(alternative)
                self.branch(alternative, "elif")
            else:
                self.features.add("else")
                self.statements(statement.orelse)

    def require(self, level: int, node: ast.AST) -> None:
        if self.level < level:
            lesson = LESSON_TITLES[level - 1]
            fail("未習得", node, f"この機能は「{lesson}」の合格後に使えます。", "マップで「練習」と書かれた場所に行くと試せます。")

    def analyze_enemy(self, node: ast.AST) -> None:
        if self.enemy_analyzed is None:
            fail("戦闘専用", node, "print(enemy) は戦闘中に使います。", "文字を表示するには print() のかっこに文字を書きましょう。")
        self.called_functions.add(("builtin", "print"))
        self.analyzes_enemy = True

    def read_enemy_element(self, node: ast.AST) -> str:
        self.require(3, node)
        if self.enemy_analyzed is False and not self.analyzes_enemy:
            fail("未分析", node, "敵の属性はまだ分かりません。", "先に print(enemy) を実行して、敵を調べましょう。")
        self.features.add("enemy.element")
        return self.enemy_element

    def value(self, node: ast.expr) -> Value:
        self.tick(node)
        match node:
            case ast.Constant(value=value) if type(value) in (int, float, str):
                return self.checked(value, node)
            case ast.Constant(value=value) if type(value) is bool:
                self.require(3, node)
                return value
            case ast.Attribute(value=ast.Name(id="enemy"), attr="element"):
                return self.read_enemy_element(node)
            case ast.Attribute(value=receiver, attr=name):
                instance = self.instance(receiver, name, node)
                if name not in instance.fields:
                    fail("AttributeError", node, "その名前の値が実体に入っていません。", "__init__ の self. の後ろに書いた名前を確認しましょう。")
                self.features.add("field_read")
                return instance.fields[name]
            case ast.List(elts=items) | ast.Tuple(elts=items) | ast.Set(elts=items):
                self.require(5, node)
                values = [self.scalar(item) for item in items]
                self.check_collection_size(len(values), node)
                if isinstance(node, ast.List):
                    self.features.add("list")
                    return values
                if isinstance(node, ast.Tuple):
                    self.features.add("tuple")
                    return tuple(values)
                self.features.add("set")
                return set(values)
            case ast.Dict(keys=keys, values=items) if all(key is not None for key in keys):
                self.require(5, node)
                self.check_collection_size(len(items), node)
                self.features.add("dict")
                return {self.scalar(key): self.scalar(item) for key, item in zip(keys, items)}
            case ast.Subscript(value=collection, slice=index):
                self.require(5, node)
                values = self.value(collection)
                key = self.scalar(index)
                self.features.add("index")
                try:
                    if isinstance(values, dict):
                        return values[key]
                    if isinstance(values, (list, tuple)) and type(key) is int:
                        return values[key]
                except (IndexError, KeyError):
                    fail("取り出せない値", node, "指定した位置や名前がありません。", "位置は0から数え、辞書の鍵は登録済みの名前を指定します。")
                fail("TypeError", node, "この書き方では値を取り出せません。", "リストには整数の位置、辞書には鍵を指定します。")
            case ast.Compare(left=left, ops=ops, comparators=right):
                self.require(3, node)
                first = self.value(left)
                for op, expression in zip(ops, right):
                    if isinstance(op, (ast.In, ast.NotIn)):
                        self.require(5, node)
                        second = self.value(expression)
                        if isinstance(first, (list, tuple, dict, set, Instance)) or not isinstance(second, (list, tuple, dict, set)):
                            fail("TypeError", node, "in で探す値と、探す先を確認しましょう。", "例は 2 in [1, 2] です。")
                        self.features.add("in")
                        if (first in second) == isinstance(op, ast.NotIn):
                            return False
                        first = second
                        continue
                    compare = COMPARISONS.get(type(op))
                    if compare is None:
                        self.unsupported(node)
                    second = self.value(expression)
                    if isinstance(op, ast.Eq):
                        self.features.add("equal")
                    try:
                        if not compare(first, second):
                            return False
                    except TypeError:
                        fail("TypeError", node, "この値の組み合わせは大小を比べられません。", "数値どうし、文字列どうしを比べましょう。")
                    first = second
                return True
            case ast.BoolOp(op=op, values=expressions):
                self.require(3, node)
                self.features.add("and" if isinstance(op, ast.And) else "or")
                for expression in expressions[:-1]:
                    value = self.value(expression)
                    if bool(value) == isinstance(op, ast.Or):
                        return value
                return self.value(expressions[-1])
            case ast.UnaryOp(op=ast.Not(), operand=operand):
                self.require(3, node)
                return not self.value(operand)
            case ast.Name(id=name):
                values = self.values
                if self.call_depth and name not in self.local_names and name not in values:
                    values = self.global_values
                if name not in values:
                    hint = ("変数は値を代入してから使い、文字列は引用符で囲みましょう。" if self.level >= 2
                            else "文字をそのまま表示するときは、半角の引用符で囲みましょう。")
                    fail("NameError", node, "定義されていない名前です。", hint)
                self.variable_reads += 1
                self.features.add("variable")
                return values[name]
            case ast.UnaryOp(op=(ast.UAdd() | ast.USub()) as op, operand=operand):
                value = self.value(operand)
                if type(value) not in (int, float):
                    fail("TypeError", node, "符号は数値に付けてください。", "数値または数値を入れた変数を使用します。")
                return self.checked(-value if isinstance(op, ast.USub) else value, node)
            case ast.BinOp(left=lhs, op=op, right=rhs) if type(op) in BINARY_OPS:
                self.require(2, node)
                if isinstance(op, ast.Mult):
                    self.features.add("multiply")
                return self.binary(node, op, self.value(lhs), self.value(rhs))
            case ast.Call(func=ast.Name(id="print"), args=[ast.Name(id="enemy")], keywords=[]):
                self.analyze_enemy(node)
                return None
            case ast.Call(func=ast.Attribute(value=ast.Name(id=name), attr="append"), args=[item], keywords=[]):
                self.require(5, node)
                values = self.values.get(name)
                if not isinstance(values, list):
                    fail("TypeError", node, "append() はリストに値を足します。", "先に items = [] のようにリストを作ります。")
                self.check_collection_size(len(values) + 1, node)
                values.append(self.scalar(item))
                self.called_functions.add(("list", "append"))
                self.features.add("append")
                return None
            case ast.Call(func=ast.Attribute(value=ast.Name(id=module), attr=name), args=args, keywords=[]) if (
                module in self.modules and self.visible_import(module)
            ):
                return self.call_module(self.modules[module], name, args, node)
            case ast.Call(func=ast.Attribute(value=receiver, attr=name), args=args, keywords=[]):
                instance = self.instance(receiver, name, node)
                method = instance.specification.methods.get(name)
                if method is None:
                    fail("AttributeError", node, "その名前のメソッドがありません。", "クラスの中で def の後ろに付けた名前を確認しましょう。")
                self.features.add("method")
                return self.invoke_function(method, [instance, *(self.value(arg) for arg in args)], node)
            case ast.Call(func=ast.Name(id=name), args=args, keywords=[]):
                if name not in APIS:
                    if name in self.imported_functions and self.visible_import(name):
                        module, member = self.imported_functions[name]
                        return self.call_module(module, member, args, node)
                    if name in self.functions or name in self.classes:
                        if name in self.values or name in self.local_names or name in self.global_values:
                            fail("TypeError", node, "この名前は変数に使われています。", "関数と変数には違う名前を付けましょう。")
                        arguments = [self.value(arg) for arg in args]
                        if name in self.classes:
                            return self.construct(self.classes[name], arguments, node)
                        return self.invoke_function(self.functions[name], arguments, node)
                    self.unsupported(node)
                self.require(1 if name in ("print", "cast") else 2, node)
                if name == "cast" and len(args) in (2, 3):
                    element = self.value(args[0])
                    reads = self.variable_reads
                    power = self.value(args[1])
                    used_variable = self.variable_reads > reads
                    self.call(node, name, [element, power, *(self.value(arg) for arg in args[2:])])
                    self.variable_power = used_variable
                    return None
                return self.call(node, name, [self.value(arg) for arg in args])
            case _:
                self.unsupported(node)

    def scalar(self, node: ast.expr) -> Scalar:
        value = self.value(node)
        if isinstance(value, (list, tuple, dict, set, Instance)):
            fail("TypeError", node, "入れ物の中には文字や数などを入れます。", "この章では、入れ物の中に別の入れ物は作れません。")
        return value

    @staticmethod
    def check_collection_size(size: int, node: ast.AST) -> None:
        if size > COLLECTION_LIMIT:
            fail("実行制限", node, "入れ物に入れられる値は16個までです。", "使う値を減らして実行しましょう。")

    def binary(self, node: ast.AST, op: ast.operator, left: Value, right: Value) -> Value:
        both_numbers = type(left) in (int, float) and type(right) in (int, float)
        join_text = isinstance(op, ast.Add) and type(left) is str and type(right) is str
        if not both_numbers and not join_text:
            fail("TypeError", node, "この演算に使えない値の組み合わせです。", "数値どうしを計算し、文字列どうしは + でつなぎます。")
        try:
            result = self.checked(BINARY_OPS[type(op)](left, right), node)
        except ZeroDivisionError:
            fail("ZeroDivisionError", node, "0で割ることはできません。", "割る数を0以外にしてください。")
        if both_numbers:
            self.record_calculation(node, type(op).__name__, left, right)
        return result

    def call(self, node: ast.AST, name: str, args: list[Value]) -> Value:
        self.called_functions.add(("builtin", name))
        self.features.add(name)
        if name == "print":
            line = " ".join(str(value) for value in args) + "\n"
            if len(self.output) + len(line) > OUTPUT_LIMIT:
                fail("実行制限", node, "出力が長すぎます。", "print() の回数や出力する文字を減らしてください。")
            self.output += line
            return None
        if name == "cast":
            if len(args) not in (2, 3) or not isinstance(args[0], str) or args[0].casefold() not in ELEMENTS:
                fail("ValueError", node, "魔法の属性は火（fire）、水（water）、風（wind）です。", 'cast("fire", power) の形で書きます。')
            element = args[0].casefold()
            target = None
            if len(args) == 3:
                self.require(5, node)
                if type(args[2]) is not int or args[2] not in (1, 2):
                    fail("ValueError", node, "攻撃先は1か2の整数で指定します。", '例は cast("fire", 10, 2) です。')
                target = args[2]
            if element not in self.elements:
                fail("未解放の属性", node, element_unlock_hint(element), "クエストの画面で章の目的を確認できます。")
            looping = self.loop_depth or self.enclosing_loop
            if len(self.spells) >= CAST_LIMIT or (self.spells and not looping):
                fail("発動回数の上限", node, "繰り返しで発動できる魔法は3回までです。" if self.loop_depth else
                     "繰り返しの外では発動できる魔法は1回です。", "cast() の回数を減らしてください。")
            try:
                self.spells.append(elemental_spell(element, args[1], target))
            except ValueError as error:
                fail("ValueError", node, str(error), "威力を入れた変数、または 1〜30 の整数を使えます。")
            return None
        if len(args) != 1:
            fail("TypeError", node, "型変換には値を1つ指定してください。", '例は int("10") です。')
        try:
            convert = {"int": int, "float": float, "str": str}[name]
            result = self.checked(convert(args[0]), node)
        except (ValueError, TypeError, OverflowError):
            fail("ValueError", node, "その値は指定された型に変換できません。", "数値に変換する文字列には数字を書いてください。")
        if name in ("int", "float"):
            self.record_calculation(node, name, args[0])
        return result

    @staticmethod
    def checked(value: Value, node: ast.AST) -> Value:
        if (type(value) in (int, float) and (abs(value) > VALUE_LIMIT or (type(value) is float and not math.isfinite(value)))) or (
            type(value) is str and len(value) > TEXT_LIMIT
        ):
            fail("実行制限", node, "数値または文字列が上限を超えました。", "数値の絶対値は10億以下、文字列は256文字以下にしてください。")
        return value

    @staticmethod
    def unsupported(node: ast.AST) -> NoReturn:
        kind: Literal["未解放", "使用不可"] = "未解放"
        if isinstance(node, (ast.Import, ast.ImportFrom, ast.Attribute)):
            kind = "使用不可"
        fail(kind, node, "この構文・関数は現在の戦闘では使えません。", "変数、数値の計算、print()、cast() を使ってください。")


def evaluate(source: str, level: int = 2, enemy_element: str = FIRE_NAME,
             elements: tuple[str, ...] | None = None, enemy_analyzed: bool | None = None) -> Outcome:
    evaluator = Evaluator(level, enemy_element, elements, enemy_analyzed)
    try:
        read_source(source)
        return evaluator.run(source)
    except Rejected as error:
        # エラーまでに表示した文字は返す。途中で組み立てた魔法は適用しない。
        return Outcome(output=evaluator.output, error=error.diagnostic)
    except SyntaxError as error:
        return Outcome(error=syntax_diagnostic(error))
    except (MemoryError, RecursionError):
        return Outcome(output=evaluator.output, error=Diagnostic("実行制限", None, "コードの処理が上限を超えました。", "式や文を短くしてください。"))


def syntax_diagnostic(error: SyntaxError) -> Diagnostic:
    if isinstance(error, IndentationError):
        return Diagnostic("IndentationError", error.lineno, "行頭の字下げの位置が正しくありません。", "まず行の先頭に余分な空白やタブがないか確認しましょう。")
    if "was never closed" in error.msg or "unmatched" in error.msg:
        message = "開く括弧と閉じる括弧の組み合わせが合っていません。"
        hint = "print() のように、開いた括弧に対応する閉じ括弧を置きましょう。"
    elif "unterminated string literal" in error.msg:
        message = "文字列を閉じる引用符がありません。"
        hint = "文字列の前後を、同じ種類の半角の引用符で囲みましょう。"
    elif "expected ':'" in error.msg:
        message = "条件や定義の行の最後に、半角のコロン : が必要です。"
        hint = "if 条件: のように書き、次の行を空白4つぶん右へずらします。"
    elif "invalid character" in error.msg:
        message = "Pythonの書き方に使えない文字が含まれています。"
        hint = "括弧、記号、引用符は半角で入力しましょう。"
    else:
        message = "Pythonがこの行の書き方を読み取れません。"
        hint = "括弧、引用符、値を区切るカンマを確認しましょう。"
    return Diagnostic("SyntaxError", error.lineno, message, hint)
