"""短い関数の説明と、街の依頼の前に解く練習問題。"""

import re
from dataclasses import dataclass
from functools import lru_cache


FUNCTION_NOTES = {
    "print()": "値を画面に表示します。",
    "cast()": "属性名と威力を渡すと魔法を使います。",
    "int()": "文字や小数を整数に変えます。",
    "float()": "文字や数を小数に変えます。",
    "str()": "値を文字に変えます。",
    "range()": "開始から終了の手前までの数を作ります。",
    "len()": "文字や一覧の中身を数えます。",
    "sum()": "一覧にある数を全部足します。",
    "get()": "辞書で名前を探し、なければ別の値を返します。",
    "append()": "一覧の最後に1つ足します。",
    "sorted()": "並べ替えた別の一覧を返します。",
    "copy()": "同じ中身の別の一覧を作ります。",
    "strip()": "文字列の前後の空白を取ります。",
    "split()": "空白で区切って一覧にします。",
    "min()": "渡した数のうち小さい方を返します。",
    "max()": "渡した数のうち大きい方を返します。",
    "damage()": "HPとダメージから、残るHPを返します。",
    "__init__()": "クラスから1つ作るときに動きます。",
    "isqrt()": "整数の平方根を求め、端数は切り捨てます。",
    "double()": "渡した数を2倍します。",
    "boost()": "渡した2つの数を足します。",
    "json.loads()": "JSONの文字を辞書などに戻します。",
    "json.dumps()": "辞書などをJSONの文字に変えます。",
    "record.read()": "ゲーム内で記録した文字を返します。",
    "record.write()": "渡した文字をゲーム内に記録します。",
    "print(enemy)": "敵の名前、HP、属性を調べます。",
    "enemy.element": "分析した敵の属性名を使えます。",
    "def / return": "関数を作り、答えを返します。",
    "for / in": "一覧から1つずつ取り出して繰り返します。",
    "while": "条件が合う間だけ繰り返します。",
    "break": "繰り返しをそこで終えます。",
    "continue": "残りを飛ばして次の回に進みます。",
    "if / else": "条件に合うかどうかで処理を分けます。",
    "try / except": "失敗したときに代わりの処理をします。",
    "assert": "条件が正しいか確かめます。",
    "class / self": "型を作り、1体ごとに値を持たせます。",
    "import": "別の場所にある関数などを読み込みます。",
    "fee()": "この課題で作る、配達料を返す関数です。",
    "Crate()": "この課題のクラスから荷箱を1つ作ります。",
    "Bird()": "書いたクラスから鳥を1体作ります。",
    "StarBird()": "Bird を受け継ぐ星の鳥を作ります。",
    "StormBird()": "Bird を受け継ぐ嵐の鳥を作ります。",
    "Fox()": "書いたクラスからキツネを1体作ります。",
    "Crystal()": "書いたクラスから水晶を1つ作ります。",
    "call()": "鳥の鳴き声を返すように作る命令です。",
    "strike()": "魔法の威力を返すように作る命令です。",
    "power()": "魔法の威力を計算するように作る関数です。",
    "add()": "数を足して返すように作る関数です。",
    "bell()": "合図を表示するように作る関数です。",
    "show()": "値を表示するように作る関数です。",
    "voice()": "声を返すように作る関数です。",
}


@lru_cache(maxsize=256)
def problem_notes(source: str) -> tuple[tuple[str, str], ...]:
    """見本で使う関数や書き方を選ぶ。空欄が残った見本にも使える。"""
    source = re.sub(r"""#[^\n]*|"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'""", "", source)
    found = []
    for key, description in FUNCTION_NOTES.items():
        if key.endswith("()"):
            pattern = rf"(?<!\w){re.escape(key[:-2])}\s*\("
            present = re.search(pattern, source)
        elif key == "print(enemy)":
            present = re.search(r"\bprint\s*\(\s*enemy\s*\)", source)
        elif key == "enemy.element":
            present = re.search(r"\benemy\.element\b", source)
        else:
            present = re.search(rf"\b{key.split()[0]}\b", source)
        if present:
            found.append((key, description))
    return tuple(found)


@dataclass(frozen=True)
class Practice:
    sample: tuple[str, ...]
    options: tuple[str, str, str]
    answer: int
    explanation: str = ""


PRACTICES = {
    "len()": Practice(('print(len("ねこ"))',), ("1", "2", "ねこ"), 1),
    "sum()": Practice(("print(sum([2, 5, 1]))",), ("3", "7", "8"), 2),
    "get()": Practice(('stock = {"薬草": 4}', 'print(stock.get("薬草", 0))', 'print(stock.get("布", 0))'),
                      ("4 → 0 の順に表示", "0 → 4 の順に表示", "どちらも 4"), 0,
                      "stock.get(探す名前, 見つからないときの値) と書きます。名前が見つかったら、在庫表に入っている数を返します。"),
    "sorted()": Practice(("weights = [8, 3]", "print(sorted(weights))"), ("[8, 3]", "[3, 8]", "11"), 1),
    "copy()": Practice(("original = [4]", "other = original.copy()", "other.append(9)", "print(original)"),
                       ("[4, 9]", "[9]", "[4]"), 2),
    "split()": Practice(('print("紙  布".split())',), ("紙布", "['紙', '布']", "['紙  布']"), 1),
    "strip()": Practice(('print("  紙  ".strip())',), ("紙", "  紙  のまま", "出力なし"), 0),
    "for / in": Practice(('for name in ["宿", "店"]:', "    print(name)"),
                         ("店、宿の順", "一覧を1行で表示", "宿、店の順に1行ずつ"), 2),
}
