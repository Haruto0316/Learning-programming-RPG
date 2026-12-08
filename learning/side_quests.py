"""各章の街にある、順番に挑戦する3件のコード依頼。"""

from dataclasses import dataclass

from interpreter.evaluator import Value
from learning.problem_references import problem_notes

# 街、入口の章、必要な学習レベル。序章のクリアIDは従来の出口と共通。
QUEST_TOWNS = {
    "dawn-town": ("prologue", 1),
    "paper-town": ("archive", 2),
    "canal-town": ("frost", 3),
    "grove-town": ("loop-grove", 4),
    "forge-town": ("spell-vault", 5),
    "wind-town": ("wind-tower", 6),
    "star-town": ("familiar-garden", 7),
    "crystal-town": ("echo-library", 8),
    "harbor-town": ("memory-vault", 9),
}
QUEST_STAGES = ("応用", "新しい書き方", "組み合わせ")


@dataclass(frozen=True)
class CodeQuest:
    title: str
    prompt: str
    hint: str
    cases: tuple[tuple[dict[str, Value], str], ...]
    answer: str
    required: tuple[str, ...] = ()
    example: tuple[str, ...] = ()

    @property
    def references(self) -> tuple[tuple[str, str], ...]:
        return problem_notes(self.answer)


QUESTS = {
    "dawn-town": (
        CodeQuest("朝の配達札", "print() で届け先の name を1行目、荷物の item を2行目に表示しよう。",
                  "1行目の print() に name を、2行目の print() に item を渡します。",
                  (({"name": "ミラ", "item": "手紙"}, "ミラ\n手紙"), ({"name": "ユイ", "item": "薬草"}, "ユイ\n薬草")),
                  "print(name)\nprint(item)"),
        CodeQuest("看板の文字数", "看板に書く text が何文字か、len() で数えて表示しよう。",
                  "len() は、文字や一覧の中身がいくつあるかを返します。",
                  (({"text": "薬草店"}, "3"), ({"text": "水"}, "1"), ({"text": ""}, "0")),
                  "print(len(text))", ("len",), ('print(len("風の村"))', "# 3 と出る")),
        CodeQuest("文字数付きの札", "看板の text を1行目に、その文字数を2行目に表示しよう。",
                  "先に文字を表示し、次に len() の答えを表示します。",
                  (({"text": "小さな宿"}, "小さな宿\n4"), ({"text": "店"}, "店\n1")),
                  "print(text)\nprint(len(text))", ("len",)),
    ),
    "paper-town": (
        CodeQuest("紙代のお会計", "紙の枚数 count と1枚の値段 price を掛けて、代金を表示しよう。",
                  "掛け算には * を使います。",
                  (({"count": 3, "price": 4}, "12"), ({"count": 0, "price": 8}, "0"), ({"count": 5, "price": 2}, "10")),
                  "print(count * price)"),
        CodeQuest("ばらばらの売上", "日ごとの売上 amounts の合計を、sum() で表示しよう。",
                  "sum() のかっこに数の一覧を渡すと、全部を足した数が返ります。",
                  (({"amounts": [2, 7, 1]}, "10"), ({"amounts": []}, "0"), ({"amounts": [8]}, "8")),
                  "print(sum(amounts))", ("sum",), ("print(sum([4, 2]))", "# 6 と出る")),
        CodeQuest("紙束をまとめて注文", "紙束ごとの枚数 counts を合計し、1枚の値段 price を掛けて表示しよう。",
                  "枚数の合計を変数に入れてから、代金を計算できます。",
                  (({"counts": [2, 5], "price": 3}, "21"), ({"counts": [], "price": 4}, "0"), ({"counts": [1, 3], "price": 5}, "20")),
                  "total = sum(counts)\nprint(total * price)", ("sum", "multiply")),
    ),
    "canal-town": (
        CodeQuest("薬草屋の補充目安", "残り stock が3個未満なら「補充」、それ以外なら「足りる」と表示しよう。",
                  "3未満は stock < 3 です。ちょうど3なら「足りる」です。",
                  (({"stock": 2}, "補充"), ({"stock": 3}, "足りる"), ({"stock": 4}, "足りる")),
                  'if stock < 3:\n    print("補充")\nelse:\n    print("足りる")'),
        CodeQuest("帳簿にない商品", "商品 item の個数を、在庫表 stock から取り出そう。載っていなければ0を表示しよう。",
                  "在庫表は名前と個数の組です。get() の2つ目に、載っていない場合の値を書けます。",
                  (({"stock": {"薬草": 4}, "item": "薬草"}, "4"), ({"stock": {"薬草": 1}, "item": "塩"}, "0")),
                  "print(stock.get(item, 0))", ("dict.get",), ('print({"塩": 2}.get("布", 0))', "# 布がないので 0")),
        CodeQuest("商品ごとの補充札", "在庫表 stock から item の個数を調べ、3個未満なら「補充」、それ以外なら「足りる」と表示しよう。載っていなければ0個だよ。",
                  "get() で取った数を if で調べます。",
                  (({"stock": {"塩": 2}, "item": "塩"}, "補充"), ({"stock": {"塩": 3}, "item": "塩"}, "足りる"),
                   ({"stock": {"塩": 8}, "item": "薬草"}, "補充")),
                  'if stock.get(item, 0) < 3:\n    print("補充")\nelse:\n    print("足りる")', ("dict.get", "if")),
    ),
    "grove-town": (
        CodeQuest("井戸の水くみ", "waterがtarget未満の間、一回につき２ずつwaterに足し、必要だった回数を表示しよう。",
                  "while の中で水の量と回数を増やします。初めから足りていれば0回です。",
                  (({"water": 0, "target": 5}, "3"), ({"water": 5, "target": 5}, "0"), ({"water": 3, "target": 4}, "1")),
                  "trips = 0\nwhile water < target:\n    water = water + 2\n    trips = trips + 1\nprint(trips)"),
        CodeQuest("配達を順に呼ぶ", "orders に入っている配達先を、上から1行ずつ表示しよう。",
                  "for の in の後ろに一覧を書くと、一覧の中身を1つずつ取り出せます。",
                  (({"orders": ["広場", "井戸"]}, "広場\n井戸"), ({"orders": ["門"]}, "門"), ({"orders": []}, "")),
                  "for place in orders:\n    print(place)", ("direct_for",), ('for name in ["宿", "店"]:', "    print(name)")),
        CodeQuest("荷物を箱に詰める", "orders は注文ごとの荷物の数です。\n注文ごとに4個ずつ詰め、満杯になった箱の合計を表示しよう。\n余りは次の注文に回しません。[9, 3, 4] なら 2 + 0 + 1 で3箱です。",
                  "for で注文を取り出し、while で4個以上残っている間、箱を増やします。",
                  (({"orders": [9, 3, 4]}, "3"), ({"orders": []}, "0"), ({"orders": [2, 2]}, "0")),
                  "boxes = 0\nfor count in orders:\n    while count >= 4:\n        count = count - 4\n        boxes = boxes + 1\nprint(boxes)",
                  ("direct_for", "while")),
    ),
    "forge-town": (
        CodeQuest("入荷を書き足す", "荷物一覧 items の末尾に、新しい荷物 delivery を追加して一覧を表示しよう。",
                  "リストに1つ足すときは append() を使えます。",
                  (({"items": [4, 2], "delivery": 3}, "[4, 2, 3]"), ({"items": [], "delivery": 8}, "[8]")),
                  "items.append(delivery)\nprint(items)"),
        CodeQuest("帳簿を残して並べ替え", "重さの一覧 weights を軽い順に表示し、その次の行に元の順番を表示しよう。",
                  "sorted() は並べ替えた新しい一覧を返します。元の weights も残ります。",
                  (({"weights": [4, 2, 3]}, "[2, 3, 4]\n[4, 2, 3]"), ({"weights": [7, 1]}, "[1, 7]\n[7, 1]")),
                  "print(sorted(weights))\nprint(weights)", ("sorted",), ("print(sorted([8, 3]))", "# [3, 8] と出る")),
        CodeQuest("入荷後の新旧リスト", "items に delivery を足した新版を軽い順に表示し、次の行に入荷前の一覧を元の順で表示しよう。",
                  "items.copy() で別の一覧を作ると、元の一覧を残したまま追加できます。",
                  (({"items": [9, 2], "delivery": 4}, "[2, 4, 9]\n[9, 2]"), ({"items": [7, 3], "delivery": 1}, "[1, 3, 7]\n[7, 3]")),
                  "updated = items.copy()\nupdated.append(delivery)\nprint(sorted(updated))\nprint(items)", ("copy", "append", "sorted")),
    ),
    "wind-town": (
        CodeQuest("配達料を返す関数", "箱の数 n の3倍に基本料金5を足して返す fee() を作り、boxes の料金を表示しよう。",
                  "def fee(n): の下で return を使って答えを返します。",
                  (({"boxes": 2}, "11"), ({"boxes": 0}, "5"), ({"boxes": 4}, "17")),
                  "def fee(n):\n    return n * 3 + 5\nprint(fee(boxes))"),
        CodeQuest("空白だらけの伝票", "text を空白で区切り、品名を1行ずつ表示しよう。",
                  "text.split() は空白で区切って、品名の一覧を作ります。",
                  (({"text": "  薬草  布  "}, "薬草\n布"), ({"text": "石"}, "石"), ({"text": "  "}, "")),
                  "names = text.split()\nfor name in names:\n    print(name)", ("split",),
                  ('parts = " 紙  布 ".split()', "print(parts)", "# ['紙', '布'] と出る")),
        CodeQuest("伝票から配達料を計算", "text の品名を空白で分け、品数を受け取って料金を返す fee() に渡そう。料金は1品3Gと基本料金5Gです。",
                  "split() で作った一覧の個数を len() で調べて fee() に渡します。",
                  (({"text": " 薬草  水 "}, "11"), ({"text": ""}, "5"), ({"text": "紙 布 石"}, "14")),
                  "def fee(n):\n    return n * 3 + 5\nprint(fee(len(text.split())))", ("split", "function", "return")),
    ),
    "star-town": (
        CodeQuest("荷箱に名札を付ける", "Crate クラスを作り、name を受け取って self.name に入れよう。label の箱を作り、名前を表示しよう。",
                  "__init__ の中で self.name = name と書きます。",
                  (({"label": "薬草"}, "薬草"), ({"label": "星の石"}, "星の石")),
                  "class Crate:\n    def __init__(self, name):\n        self.name = name\nbox = Crate(label)\nprint(box.name)"),
        CodeQuest("原本を残して追記", "荷物一覧 items をコピーして extra を足そう。元の一覧と、追加した一覧の個数を順に表示しよう。",
                  "別の変数にそのまま代入すると、同じ一覧を指します。items.copy() で別の一覧を作ります。",
                  (({"items": ["布", "薬草"], "extra": "石"}, "2\n3"), ({"items": [], "extra": "水"}, "0\n1")),
                  "updated = items.copy()\nupdated.append(extra)\nprint(len(items))\nprint(len(updated))", ("copy",),
                  ("original = [4]", "new = original.copy()", "new.append(9)", "print(original)", "# [4] のまま")),
        CodeQuest("新しい箱に荷物数を記録", "items は原本のまま残し、コピーに extra を足そう。Crate クラスに新版の個数を self.count で覚えさせ、箱の個数と原本の個数を順に表示しよう。",
                  "len() で新版の個数を数えて Crate() に渡します。",
                  (({"items": ["布", "石"], "extra": "種"}, "3\n2"), ({"items": [], "extra": "紙"}, "1\n0")),
                  "class Crate:\n    def __init__(self, count):\n        self.count = count\nnew = items.copy()\nnew.append(extra)\nbox = Crate(len(new))\nprint(box.count)\nprint(len(items))",
                  ("copy", "class", "field_read")),
    ),
    "crystal-town": (
        CodeQuest("読めない数字の修正", "文字で届いた amount を整数にして表示しよう。数に変えられなければ0を表示しよう。",
                  "int() が文字を数にできない場合は ValueError です。",
                  (({"amount": "8"}, "8"), ({"amount": "不明"}, "0"), ({"amount": "0"}, "0")),
                  "try:\n    value = int(amount)\nexcept ValueError:\n    value = 0\nprint(value)"),
        CodeQuest("名前の空白を整える", "前後に空白があるかもしれない item を整え、在庫表 stock を調べよう。なければ0個と表示しよう。",
                  "strip() で名前をそろえてから get() に渡します。",
                  (({"item": "  紙 ", "stock": {"紙": 5}}, "5"), ({"item": " 水 ", "stock": {"紙": 8}}, "0")),
                  "print(stock.get(item.strip(), 0))", ("strip", "dict.get"), ('print("  紙  ".strip())', "# 紙 と出る")),
        CodeQuest("汚れた在庫帳の読み取り", "item の前後の空白を除き、帳簿 stock にある個数の文字を数にして表示しよう。名前がない場合や数字で読めない場合は0を出そう。",
                  "まず get() で値を取ってから、try の中で int() を使います。",
                  (({"item": " 紙 ", "stock": {"紙": "8"}}, "8"), ({"item": "石", "stock": {"石": "不明"}}, "0"),
                   ({"item": " 布 ", "stock": {}}, "0")),
                  'text = stock.get(item.strip(), "0")\ntry:\n    count = int(text)\nexcept ValueError:\n    count = 0\nprint(count)',
                  ("strip", "dict.get", "try")),
    ),
    "harbor-town": (
        CodeQuest("昨日の入荷を読む", "JSONの文字 saved を辞書に戻し、薬草の鍵 herb に入っている数を表示しよう。",
                  "import json のあとに json.loads(saved) で辞書に戻せます。",
                  (({"saved": '{"herb": 6}'}, "6"), ({"saved": '{"herb": 0}'}, "0")),
                  'import json\ndata = json.loads(saved)\nprint(data["herb"])'),
        CodeQuest("全部で何個届いた？", "薬草の届いた数 counts の件数と、全部で何個だったかを順に表示しよう。",
                  "len() は一覧の件数、sum() は一覧にある数の合計を返します。",
                  (({"counts": [2, 4, 3]}, "3\n9"), ({"counts": []}, "0\n0")),
                  "print(len(counts))\nprint(sum(counts))", ("len", "sum"), ("print(len([5, 7]))", "print(sum([5, 7]))", "# 2、12 と出る")),
        CodeQuest("港の月報を記録", "saved は薬草 herb の個数を入れたJSON。壊れていたら0個から。\n今月の counts の合計を足し、新しい数を herb に入れて記録しよう。\n記録から読み戻した合計を表示しよう。",
                  "try で読み込み、足す数を sum() で計算します。結果を json.dumps() で文字にして record.write() に渡します。",
                  (({"saved": '{"herb": 6}', "counts": [2, 4]}, "12"), ({"saved": "破損", "counts": [2]}, "2"),
                   ({"saved": "{}", "counts": []}, "0")),
                  'import json\nimport record\ntry:\n    old = json.loads(saved)\nexcept ValueError:\n    old = {}\ntotal = old.get("herb", 0) + sum(counts)\nrecord.write(json.dumps({"herb": total}))\nprint(json.loads(record.read())["herb"])',
                  ("try", "sum", "record.write", "record.read", "json.dumps", "json.loads")),
    ),
}
