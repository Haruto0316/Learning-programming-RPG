"""コード依頼を別プロセスで実行し、複数の入力で判定する。"""

import ast
import json
from copy import deepcopy
from dataclasses import asdict, dataclass
from multiprocessing.connection import Connection

from interpreter.evaluator import Diagnostic, Evaluator, Rejected, Value, fail, read_source, syntax_diagnostic
from interpreter.limits import apply_memory_limit
from interpreter.worker import bounded_request
from learning.side_quests import CodeQuest
from magic.spells import FIRE_NAME

BUILTINS = {"len", "sum", "sorted"}
METHODS = {"strip", "split", "copy", "get"}


class QuestEvaluator(Evaluator):
    def __init__(self, level: int, inputs: dict[str, Value]) -> None:
        super().__init__(level, FIRE_NAME, (), None)
        self.values.update(deepcopy(inputs))

    def require(self, level: int, node: ast.AST) -> None:
        # The town supplies named values, and learners can give intermediate results names.
        if level == 2 and isinstance(node, ast.Assign):
            return
        # The examples for len(), sum(), and get() use small list and dict literals.
        if level != 5 or not isinstance(node, (ast.List, ast.Dict)):
            super().require(level, node)

    def call(self, node: ast.AST, name: str, args: list[Value]) -> Value:
        if name == "cast":
            fail("戦闘専用", node, "cast() は戦闘で魔法を使う命令です。", "街の依頼では print() で答えを表示しましょう。")
        return super().call(node, name, args)

    def statements(self, statements: list[ast.stmt]) -> None:
        for node in statements:
            if (isinstance(node, ast.For) and isinstance(node.target, ast.Name) and not node.orelse
                    and not (isinstance(node.iter, ast.Call) and isinstance(node.iter.func, ast.Name)
                             and node.iter.func.id == "range")):
                self.require(4, node)
                self.tick(node)
                self.check_variable(node.target.id, node)
                items = self.value(node.iter)
                if not isinstance(items, (list, tuple, dict, str)):
                    fail("TypeError", node, "for の in の後ろに一覧を書きます。", "例は for item in items: です。")
                self.features.update(("for", "direct_for"))
                for item in items:
                    self.values[node.target.id] = item
                    if not self.loop_body(node):
                        break
            else:
                super().statements([node])

    def value(self, node: ast.expr) -> Value:
        match node:
            case ast.Call(func=ast.Name(id=name), args=args, keywords=[]) if name in BUILTINS:
                self.tick(node)
                if len(args) != 1:
                    fail("TypeError", node, f"{name}() に値を1つ渡します。", f"例は {name}(items) です。")
                result = self.collection_call(name, self.value(args[0]), node)
                self.features.add(name)
                return self.checked(result, node)
            case ast.Call(func=ast.Attribute(value=receiver, attr=name), args=args, keywords=[]) if name in METHODS:
                self.tick(node)
                result = self.collection_method(name, self.value(receiver), args, node)
                self.features.add("dict.get" if name == "get" else name)
                return result
            case _:
                return super().value(node)

    @staticmethod
    def collection_call(name: str, value: Value, node: ast.AST) -> Value:
        if name == "len" and isinstance(value, (str, list, tuple, dict, set)):
            return len(value)
        if name == "sum" and isinstance(value, (list, tuple)) and all(type(item) in (int, float) for item in value):
            return sum(value)
        if name == "sorted" and isinstance(value, (list, tuple)):
            try:
                return sorted(value)
            except TypeError:
                pass
        fail("TypeError", node, f"{name}() で使える値か確認しましょう。", "個数なら一覧や文字、合計なら数の一覧を使います。")

    def collection_method(self, name: str, receiver: Value, args: list[ast.expr], node: ast.AST) -> Value:
        if name == "get" and isinstance(receiver, dict) and 1 <= len(args) <= 2:
            key = self.scalar(args[0])
            default = self.scalar(args[1]) if len(args) == 2 else None
            return receiver.get(key, default)
        if not args:
            if name == "copy" and isinstance(receiver, (list, dict)):
                return receiver.copy()
            if isinstance(receiver, str):
                if name == "strip":
                    return receiver.strip()
                if name == "split":
                    parts = receiver.split()
                    self.check_collection_size(len(parts), node)
                    return parts
        fail("TypeError", node, f"{name}() の前に置く値や、かっこの中身を確認しましょう。", "F1 のヒントで書き方を確認できます。")


@dataclass(frozen=True)
class QuestReport:
    message: str
    output: str = ""
    error: Diagnostic | None = None
    passed: bool = False


def judge_quest(source: str, task: CodeQuest, level: int) -> QuestReport:
    features = set()
    first_output = ""
    for index, (inputs, expected) in enumerate(task.cases, 1):
        evaluator = QuestEvaluator(level, inputs)
        try:
            result = evaluator.run(source)
        except Rejected as error:
            return QuestReport("コードを確認しましょう。", evaluator.output, error.diagnostic)
        except SyntaxError as error:
            return QuestReport("コードを確認しましょう。", error=syntax_diagnostic(error))
        if result.output != (expected + "\n" if expected else ""):
            example = "、".join(f"{name}={value!r}" for name, value in inputs.items())
            wanted = expected.replace("\n", " ／ ") or "出力なし"
            return QuestReport(f"テスト{index}で結果が違います。\n入力 {example}\n期待する表示 {wanted}", result.output)
        if index == 1:
            first_output = result.output
        features.update(result.features)
    if not set(task.required).issubset(features):
        return QuestReport("表示は合っています。今回練習する書き方を使いましょう。F1でヒントが見られます。", first_output)
    return QuestReport(f"全{len(task.cases)}件に合格しました。", first_output, passed=True)


def _worker(source: bytes, task: CodeQuest, level: int, outbound: Connection) -> None:
    with outbound:
        apply_memory_limit()
        report = judge_quest(source.decode("utf-8"), task, level)
        outbound.send_bytes(json.dumps(asdict(report)).encode("ascii"))


def execute_quest(source: str, task: CodeQuest, level: int) -> QuestReport:
    try:
        data = bounded_request(_worker, (read_source(source), task, level))
    except Rejected as error:
        return QuestReport("コードを確認しましょう。", error=error.diagnostic)
    except TimeoutError:
        return QuestReport("実行時間の上限を超えました。式や繰り返しを確認しましょう。")
    except (OSError, EOFError, ValueError):
        return QuestReport("実行結果を受け取れませんでした。もう一度テストしてください。")
    if data["error"]:
        data["error"] = Diagnostic(**data["error"])
    return QuestReport(**data)
