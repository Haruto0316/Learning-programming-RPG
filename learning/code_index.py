"""コード図鑑の説明。記号は始めから、関数はレッスンに合わせて公開する。"""

from dataclasses import dataclass

from interpreter.evaluator import LESSON_TITLES
from magic.spells import ADVANTAGE, ELEMENT_NAMES, element_unlock_hint

SECTIONS = ("関数・書き方", "魔法", "記号", "コードの考え方")
PAGE_SIZE = 8


@dataclass(frozen=True)
class Entry:
    name: str
    kind: str
    description: str
    example: str
    result: str
    level: int = 0
    element: str | None = None
    game_example: str | None = None

    def requirement(self, level: int, elements: tuple[str, ...]) -> str:
        if self.element is not None and (level < self.level or self.element not in elements):
            return element_unlock_hint(self.element)
        if level < self.level:
            return f"マップの「練習」で「{LESSON_TITLES[self.level - 1]}」に合格すると使えます。"
        return ""


FUNCTIONS = (
    Entry("print()", "Pythonの関数", "文字や数を画面に出します。かっこの中に出したいものを書きます。",
          'print("こんにちは")', "画面に「こんにちは」と出ます。", 1),
    Entry("print(enemy)", "ゲーム専用の書き方・戦闘", "戦闘中にこのコードを書いて F5 を押すと、今の敵を調べられます。",
          "print(enemy)", "単独ならMP0。他の関数も使うと追加でMP2を消費し、敵も同じターンに行動します。"),
    Entry("cast()", "ゲーム専用の関数・戦闘", "威力を決めて魔法を使います。かっこの左に魔法名、右に1〜30の数を書きます。",
          'cast("fire", 10)', "威力10の火の魔法を使います。", 1),
    Entry("int()", "Pythonの関数", "小数点のない数に変えます。かっこの中には数や、数字が書かれた文字を入れます。",
          'print(int("12") + 3)', "画面に15と出ます。", 2),
    Entry("float()", "Pythonの関数", "小数を使える形に変えます。かっこの中には数や、数字が書かれた文字を入れます。",
          'print(float("1.5") + 2)', "画面に3.5と出ます。", 2),
    Entry("str()", "Pythonの関数", "数などを文字に変えます。かっこの中に、文字にしたいものを書きます。",
          'print("HP " + str(12))', "画面に「HP 12」と出ます。", 2),
    Entry("変数", "値につける名前", "計算の答えなどを名前で覚えておけます。あとからその名前で値を使えます。",
          "power = 7 * 2\nprint(power)", "power が覚えた14が画面に出ます。", 2),
    Entry("if / elif / else", "Pythonの書き方", "if が当てはまらないときだけ elif で次の条件を調べます。どれにも当てはまらなければ else が動きます。",
          'if 8 < 5:\n    print("少ない")\nelif 8 < 10: print("ちょうどよい")\nelse: print("多い")', "最初の条件が合わず、elif の条件が合うので「ちょうどよい」と出ます。", 3),
    Entry("and / or / not", "Pythonの書き方", "and は両方、or はどちらか一方でも、not は反対です。",
          "print(3 > 1 and 5 > 2)", "両方とも当てはまるので True と出ます。", 3),
    Entry("True / False", "Pythonの値", "True は当てはまる、False は当てはまらないという意味です。",
          "print(4 == 5)", "4と5は違うので False と出ます。", 3),
    Entry("enemy.element", "ゲーム専用の情報・戦闘", "print(enemy) で敵を調べたあと、その相手の属性をコードで使えます。",
          'print(enemy.element == "water")', "相手が水なら True、ほかの属性なら False と出ます。", 3),
    Entry("for / range()", "Pythonの繰り返し", "for の直後には、自分で決めた変数名を書きます。そこへ range() の数が1つずつ入ります。読み取るときも同じ名前を使います。",
          "for 回数 in range(3):\n    print(回数)", "回数 に0、1、2が順に入り、1行ずつ表示します。", 4),
    Entry("while", "Pythonの繰り返し", "条件に合う間だけ繰り返します。中で数を変え、止まるようにします。",
          "n = 1\nwhile n < 3:\n    print(n)\n    n = n + 1", "1と2を1行ずつ表示します。", 4),
    Entry("break", "Pythonの書き方", "繰り返しの途中で、そこで終わりたいときに使います。",
          "for i in range(3):\n    if i == 1:\n        break\n    print(i)", "1の前で終わるので、0だけ表示します。", 4),
    Entry("continue", "Pythonの書き方", "今の回の残りを飛ばし、次の回へ進みます。",
          "for i in range(3):\n    if i == 1:\n        continue\n    print(i)", "1だけ飛ばし、0と2を表示します。", 4),
    Entry("リスト [ ]", "Pythonの入れ物", "値を順番に並べます。後ろの [ ] に位置を書いて取り出せます。",
          'spells = ["fire", "water"]\nprint(spells[0])', "最初の値 fire が出ます。", 5),
    Entry("辞書 {鍵: 値}", "Pythonの入れ物", "名前と値を組にして覚えます。名前は「鍵」と呼びます。",
          'power = {"wind": 12}\nprint(power["wind"])', "wind の威力12が出ます。", 5),
    Entry("タプル ( )", "Pythonの入れ物", "値を順に並べます。作ったあとで値を足したり置き換えたりできません。",
          "values = (3, 6)\nprint(values[1])", "2番目の値6が出ます。", 5),
    Entry("集合 {値, 値} / in", "Pythonの入れ物と書き方", "集合は同じ値を一つにまとめます。in は値が含まれるか調べます。",
          "print(3 in {3, 6})", "3があるので True が出ます。", 5),
    Entry("append()", "Pythonのリスト操作", "リストの最後に値を一つ足します。",
          'spells = ["fire"]\nspells.append("water")\nprint(spells[1])', "足した water が出ます。", 5),
    Entry("型変換で攻撃する", "攻撃例・ゲーム専用の cast()", "int() で文字の数字を数に変え、その答えを魔法の威力に使います。",
          'power = int("7") * 2\ncast("fire", power)', "威力14の火の魔法が発動します。", 2),
    Entry("自作関数で攻撃する", "攻撃例・ゲーム専用の cast()", "自分で作った関数が返した数を、cast() の威力に渡せます。",
          'def power(base):\n    return base + 4\ncast("fire", power(10))', "威力14の火の魔法が発動します。", 6),
    Entry("自作関数 def / return", "Pythonの書き方", "def で名前を付けた命令を作り、return で答えを返します。呼ぶときの数を引数と呼びます。",
          "def power(base):\n    return base * 2\nprint(power(8))", "8の2倍の16が出ます。", 6),
    Entry("引数の初期値", "Pythonの書き方", "def の引数に = を付けると、その値を渡さなかったときに使う数を決められます。",
          "def boost(n, bonus=3):\n    return n + bonus\nprint(boost(7))", "bonus は省略したので10が出ます。", 6),
    Entry("関数の中の変数", "Pythonの書き方", "関数の中で名前に値を入れると、その関数の中だけで使えます。",
          "n = 9\ndef show():\n    n = 4\n    print(n)\nshow()\nprint(n)", "中の4、外の9が順に出ます。", 6),
    Entry("class / self / __init__", "Pythonの書き方", "class で設計図を作ります。__init__ は作った直後に動き、self は今作っているその1体です。",
          "class Fox:\n    def __init__(self, power):\n        self.power = power\nfox = Fox(6)\nprint(fox.power)", "その1体が覚えた6が出ます。", 7),
    Entry("メソッド", "Pythonの書き方", "クラスの中の関数です。最初の引数には、呼び出した実体が入ります。ふつうは self と書き、別の名前を付けたら中でも同じ名前を使います。",
          'class Bird:\n    def call(self):\n        return "羽音"\nprint(Bird().call())', "画面に「羽音」と出ます。", 7),
    Entry("継承", "Pythonの書き方", "class 新しい名前(元の名前): と書くと、元のメソッドを新しいクラスでも使えます。",
          'class Bird:\n    def call(self):\n        return "星"\nclass StarBird(Bird): pass\nprint(StarBird().call())', "StarBird でも「星」が出ます。", 7),
    Entry("import / as", "Pythonのモジュール", "import で関数などをまとめて読み込みます。as を付けると、短い名前で呼べます。",
          "import spell_math as sm\nprint(sm.double(6))", "6の2倍の12が出ます。", 8, game_example="spell_math"),
    Entry("from ... import", "Pythonのモジュール", "モジュールから指定した関数だけを読み込みます。その関数は名前だけで呼べます。",
          "from spell_math import boost\nprint(boost(4, 7))", "2つの整数を足した11が出ます。", 8, game_example="spell_math"),
    Entry("math.isqrt()", "Python標準ライブラリ", "0以上の整数の平方根を、整数に切り下げて返します。math のうち、この章では isqrt() を使えます。",
          "import math\nprint(math.isqrt(81))", "9を2回掛けると81になるので、9が出ます。", 8),
    Entry("try / except", "Pythonの書き方", "try: の下で処理を試します。失敗したときは、エラーの名前が合う except の下に移ります。",
          'try:\n    power = int("火")\nexcept ValueError:\n    power = 12\nprint(power)',
          "数に変えられないので12が出ます。0で割ったときは ZeroDivisionError を指定します。", 8),
    Entry("assert", "Pythonのテスト", "assert の後ろに「成り立ってほしい条件」を書きます。条件が成り立てば、次の行に進みます。",
          'assert 6 * 2 == 12\nprint("テストOK")', "テストOK と出ます。12を13に変えると、テストに失敗してその行で止まります。", 8),
    Entry("json.dumps() / loads()", "Python標準ライブラリ・王国の復旧", "dumps() は辞書をJSONの文字に変えます。loads() はその文字を辞書に戻します。",
          'import json\ntext = json.dumps({"hp": 20})\ndata = json.loads(text)\nprint(data["hp"])', "取り出した HP の20が出ます。", 9),
    Entry("record.write() / read()", "ゲーム専用の記録", "write() で文字を1つ記録でき、read() で取り出せます。記録は今の実行中だけ使えます。",
          'import record\nrecord.write("青い水晶")\nprint(record.read())', "青い水晶 が出ます。まだ記録がないときは FileNotFoundError になります。", 9),
    Entry("def / return", "Pythonの書き方・王国の復旧", "def で命令に名前を付け、return の後ろに呼び出し元へ渡す答えを書きます。",
          'def title():\n    return "星の森"', 'title() を使ったところに「星の森」が返ります。'),
    Entry("min() / max()", "Pythonの関数・王国の復旧", "このゲームの制作課題では、かっこに整数を2つ書きます。min() は小さい方、max() は大きい方を選びます。",
          "max(0, -3)", "0と-3のうち大きい0が答えです。", 2),
    Entry("len()", "Pythonの関数・街の依頼", "かっこに文字列や一覧を入れると、文字や品物の個数を返します。",
          'print(len("薬草店"))', "3 と表示します。空の文字列なら0です。"),
    Entry("sum()", "Pythonの関数・街の依頼", "かっこに数の一覧を入れると、全部を足した数を返します。",
          "print(sum([2, 5, 1]))", "8 と表示します。空の一覧なら0です。"),
    Entry("辞書の get()", "Pythonの辞書操作・街の依頼", "辞書.get(探す名前, なければ使う値) と書きます。名前が見つかれば、その名前と組になっている値を返します。",
          'stock = {"薬草": 4}\nprint(stock.get("薬草", 0))\nprint(stock.get("布", 0))', "薬草は見つかるので4、布は見つからないので0が出ます。"),
    Entry("sorted()", "Pythonの関数・街の依頼", "かっこに一覧を入れると、小さい順に並べた新しい一覧を返します。元の順番も残ります。",
          "weights = [8, 3]\nprint(sorted(weights))\nprint(weights)", "1行目に [3, 8]、2行目に [8, 3] が出ます。"),
    Entry("copy()", "Pythonの一覧操作・街の依頼", "一覧.copy() で、同じ中身を持つ別の一覧を作ります。新しい一覧に品物を足しても、元の一覧は変わりません。",
          "items = [4]\nother = items.copy()\nother.append(9)\nprint(items)\nprint(other)", "[4]、[4, 9] の順に出ます。"),
    Entry("strip()", "Pythonの文字操作・街の依頼", "文字.strip() は、文字の前と後ろにある空白を取った文字列を返します。",
          'print("  紙  ".strip())', "両端の空白が消えて「紙」と表示されます。"),
    Entry("split()", "Pythonの文字操作・街の依頼", "文字.split() は、空白で分けた文字を一覧にします。空白が続いても、空の項目は作りません。",
          'print("紙  布".split())', "['紙', '布'] と表示します。"),
    Entry("for / in で文字・一覧を読む", "Pythonの繰り返し", "in の後ろへ文字列や一覧を書きます。文字なら1文字ずつ、一覧なら1個ずつ、for の後ろの名前に入ります。一覧は「魔法の管理」で使えるようになります。",
          '看板 = "朝市"\nfor 文字 in 看板:\n    print(文字)', "朝、市の順に1行ずつ出ます。", 4),
    Entry("Pygameで画面を動かす", "王国の復旧・画面づくり", "Pygame はウィンドウを開いたり、キー入力を受け取ったりする道具です。入力を読み、値を更新し、絵を描く順を繰り返します。",
          "for event in pygame.event.get():\n    # キーの操作を受け取る\n    ...\npygame.display.flip()",
          "F6で実際の見本を読めます。完成した復旧のZIPには、座標と画面の課題を使う見本が入ります。", 8),
    Entry("cast() の攻撃先", "ゲーム専用の書き方・戦闘", "かっこの3つ目に敵の番号を書けます。番号を省くと、残っている敵のうち番号が小さい相手を攻撃します。",
          '属性 = ["fire", "water"]\nfor 番号 in range(2):\n    cast(属性[番号], 10, 番号 + 1)',
          "敵1に火、敵2に水を使います。それぞれの敵との属性相性でダメージが変わります。", 5),
)

@dataclass(frozen=True)
class BattleExample:
    code: str
    effect: str


ATTACK_EXAMPLES = {
    "print()": BattleExample('print(12)\ncast("fire", 12)', "print() で威力を確認し、cast() で威力12の火の魔法を使います。"),
    "print(enemy)": BattleExample('print(enemy)\ncast("fire", 14)', "敵を調べながら威力14の火の魔法を使います。分析と詠唱で基本MPは合計6です。"),
    "cast()": BattleExample('cast("fire", 14)', "威力14の火の魔法を使います。"),
    "int()": BattleExample('cast("fire", int("14"))', "文字の14を整数に直して、火の魔法の威力に使います。"),
    "float()": BattleExample('power = float("7.5") * 2\ncast("fire", int(power))', "小数で計算し、答えを整数の15に直して詠唱します。"),
    "str()": BattleExample('power = 14\nprint("威力 " + str(power))\ncast("fire", power)', "威力を文字にして表示し、詠唱には数の14を使います。"),
    "変数": BattleExample('power = 7 * 2\ncast("fire", power)', "計算した14を変数に覚えさせ、火の魔法の威力に使います。"),
    "if / elif / else": BattleExample('print(enemy)\nif enemy.element == "water":\n    cast("wind", 14)\nelif enemy.element == "fire":\n    cast("water", 14)\nelse:\n    cast("fire", 14)', "水には風、火には水、風には火を選びます。序章と第1章で解放された属性を使います。"),
    "and / or / not": BattleExample('print(enemy)\nif enemy.element == "wind" and 14 >= 10:\n    cast("fire", 14)', "敵が風で、威力が10以上という両方の条件を満たしたときだけ攻撃します。"),
    "True / False": BattleExample('attack = True\nif attack:\n    cast("fire", 14)', "attack が True なら攻撃します。False に変えると詠唱しません。"),
    "enemy.element": BattleExample('print(enemy)\nif enemy.element == "water":\n    cast("wind", 14)', "敵を調べ、水の相手にだけ風の魔法を使います。"),
    "for / range()": BattleExample('for count in range(2):\n    cast("fire", 10)', "同じ火の魔法を2回使います。消費MPは2回分です。"),
    "while": BattleExample('count = 0\nwhile count < 2:\n    cast("fire", 10)\n    count = count + 1', "回数が2になるまで、威力10の火を繰り返します。"),
    "break": BattleExample('for i in range(3):\n    if i == 2:\n        break\n    cast("fire", 10)', "i が2になった時点で止めるため、魔法は2回です。"),
    "continue": BattleExample('for i in range(3):\n    if i == 1:\n        continue\n    cast("fire", 10)', "i が1のときだけ飛ばし、0と2のときに攻撃します。"),
    "リスト [ ]": BattleExample('spells = ["fire", "water"]\nfor i in range(2):\n    cast(spells[i], 10)', "リストの先頭から、火と水の魔法を1回ずつ使います。"),
    "辞書 {鍵: 値}": BattleExample('powers = {"fire": 14, "wind": 12}\ncast("fire", powers["fire"])', "辞書の fire に対応する14を取り出し、火の威力に使います。"),
    "タプル ( )": BattleExample('powers = (10, 14)\ncast("fire", powers[1])', "タプルの2番目に入っている14を威力に使います。"),
    "集合 {値, 値} / in": BattleExample('print(enemy)\nif enemy.element in {"water", "wind"}:\n    cast("fire", 14)', "敵の属性が集合の中にあれば、火で攻撃します。"),
    "append()": BattleExample('powers = [10]\npowers.append(14)\ncast("fire", powers[1])', "リストの最後に足した14を取り出して詠唱します。"),
    "型変換で攻撃する": BattleExample('power = int("7") * 2\ncast("fire", power)', "文字を数に直してから2倍にし、威力14で攻撃します。"),
    "自作関数で攻撃する": BattleExample('def power(base):\n    return base + 4\ncast("fire", power(10))', "power(10) が返した14を威力に使います。"),
    "自作関数 def / return": BattleExample('def power(base):\n    return base * 2\ncast("fire", power(7))', "作った関数が7を2倍して返し、威力14で攻撃します。"),
    "引数の初期値": BattleExample('def boost(n, bonus=3):\n    return n + bonus\ncast("fire", boost(11))', "bonus を省略すると3になり、威力14で攻撃します。"),
    "関数の中の変数": BattleExample('power = 9\ndef boost():\n    power = 14\n    return power\ncast("fire", boost())\nprint(power)', "関数の中の14で攻撃します。外側の power を表示すると9のままです。"),
    "class / self / __init__": BattleExample('class Fox:\n    def __init__(self, power):\n        self.power = power\nfox = Fox(14)\ncast("fire", fox.power)', "作った召喚獣が覚えている14を火の威力に使います。"),
    "メソッド": BattleExample('class Bird:\n    def strike(self):\n        return 14\ncast("fire", Bird().strike())', "召喚獣のメソッドが返した14を威力に使います。"),
    "import / as": BattleExample('import spell_math as sm\ncast("fire", sm.double(7))', "別名 sm で呼んだ double() が返す14を火の威力に使います。"),
    "from ... import": BattleExample('from spell_math import boost\ncast("fire", boost(9, 5))', "読み込んだ boost() が返す14を火の威力に使います。"),
    "math.isqrt()": BattleExample('import math\ncast("fire", math.isqrt(196))', "平方根の14を火の威力に使います。"),
    "try / except": BattleExample('try:\n    power = int("火")\nexcept ValueError:\n    power = 12\ncast("fire", power)',
                                  "数に変えられなければ、代わりに12を火の威力に使います。"),
    "assert": BattleExample('power = 6 * 2\nassert power == 12\ncast("fire", power)',
                            "計算した威力が12だと確かめてから、火の魔法を使います。"),
    "json.dumps() / loads()": BattleExample('import json\ndata = json.loads(\'{"power": 14}\')\ncast("fire", data["power"])',
                                            "記録の文字を辞書に戻し、power に入っていた14で詠唱します。"),
    "record.write() / read()": BattleExample('import record\nrecord.write("14")\ncast("fire", int(record.read()))',
                                             "記録した文字を読み、数に変えて火の威力にします。"),
    "継承": BattleExample('class Bird:\n    def strike(self):\n        return 14\nclass StarBird(Bird):\n    pass\ncast("fire", StarBird().strike())', "引き継いだ strike() が返した14を威力に使います。"),
}


SPELLS = tuple(
    Entry(element, f"ゲーム専用の魔法名・{name}", f"{element}は{name}の魔法を表します。cast()のかっこの左に書きます。",
          f'cast("{element}", 14)',
          f"威力14・基本MP4の例です。{ELEMENT_NAMES[ADVANTAGE[element]]}の相手に有利です。",
          1, element)
    for element, name in ELEMENT_NAMES.items()
)

SYMBOLS = (
    Entry("( )", "丸かっこ", "関数に渡すものを囲みます。計算では先に計算する部分を囲みます。",
          'print("星")\n(2 + 3) * 4', "星を表示します。下の式は足し算が先なので20になります。"),
    Entry('\"  \'', "文字を囲む記号", "文字の両側に同じ種類の記号を書きます。半角の記号を使います。",
          'print("空")\nprint(\'空\')', "どちらも「空」と出ます。"),
    Entry(",", "コンマ", "かっこの中にいくつかのものを書くとき、その間を区切ります。",
          'print("HP", 12)', "画面に「HP 12」と出ます。"),
    Entry("#", "メモの印", "この印から行の終わりまでは、自分向けのメモになります。",
          'print("森")  # 地名', "画面には「森」だけが出ます。"),
    Entry("= ／ ==", "覚えさせる ／ 同じか調べる", "1つの = は名前に値を覚えさせます。2つつなげた == は左右が同じかを調べます。",
          "hp = 12\nprint(hp == 12)", "hp は12です。同じなので True と出ます。"),
    Entry("!= < <= > >=", "くらべる記号", "!= は違う、< はより小さい、<= は以下、> はより大きい、>= は以上です。",
          "print(4 <= 4)\nprint(4 != 4)", "順に True と False が出ます。"),
    Entry("+ - *", "足す・引く・かける", "* はかけ算です。+ は文字をつなぐときにも使えます。",
          'print(2 + 3 * 4)\nprint("星" + "の森")', "順に14と「星の森」が出ます。"),
    Entry("/ // %", "割る・商・余り", "/ は普通の割り算、// は商を小さい整数に丸める割り算、% は余りです。",
          "print(7 / 3)\nprint(7 // 3)\nprint(7 % 3)", "7÷3の答え、整数の商2、余り1が順に出ます。"),
    Entry(": と行頭の空白", "次の行を右にずらす印", "if や def の行の最後に : を書きます。その中の命令は行の先頭に空白4つを書きます。",
          'if 2 < 3:\n    print("合っている")', "条件に合うと、右にずらした行が動きます。"),
    Entry(".", "点", "1.5 のように小数を書くときや、enemy.element のように情報を取り出すときに使います。",
          "print(1.5)", "画面に1.5と出ます。"),
    Entry("_", "下線", "英語の名前を読みやすく区切ります。名前の途中で使えます。",
          "max_hp = 20\nprint(max_hp)", "max_hp が覚えた20が出ます。"),
    Entry("\\", "バックスラッシュ", "文字の中で特別な印に使います。\\n と書くと、その場所が改行になります。",
          'print("上\\n下")', "上と下が別々の行に出ます。"),
    Entry("[ ]", "角かっこ・Pythonの紹介", "Python では、いくつかの値をひとつのリストにまとめるときに使います。",
          '["薬草", "護符"]', "薬草と護符のリストです。このゲームのコードではリストは使えません。"),
    Entry("{ }", "波かっこ・Pythonの紹介", "Python では、名前と値を組にしてまとめる辞書などに使います。",
          '{"hp": 20}', "hp と20を組にした辞書です。このゲームのコードでは辞書は使えません。"),
    Entry(";", "セミコロン", "Python では、同じ行に書いた2つの命令を区切ります。ふだんは行を分けると読みやすくなります。",
          'print("上"); print("下")', "順に「上」と「下」が出ます。"),
    Entry("**", "累乗・Pythonの紹介", "同じ数を何回かかけるときに使います。右にかける回数を書きます。",
          "2 ** 3", "2を3回かけて8になります。このゲームのコードでは ** は使えません。"),
)

THINKING = (
    Entry("1. 入力と答えを確かめる", "コードを書く前に", "まず何が手元にあり、最後に何を表示すればいいかを確認します。街の依頼では、左の値をゲームが用意します。",
          "print(name)", "name が「ミラ」ならミラ、「ユイ」ならユイと表示されます。"),
    Entry("2. 小さな手順に分ける", "一度に1つ進める", "やりたいことを小さく分けます。たとえば荷物の代金なら、最初に1個の値段を確かめ、次に個数を掛けます。",
          "price = 4\ncount = 3\ntotal = price * count\nprint(total)", "price と count から total を計算し、最後に12と表示します。"),
    Entry("3. print() で途中を見る", "途中の値を調べる", "思った答えにならないときは、確かめたい行のすぐ下に print() を足します。ずれている場所が分かったら、提出前に確認用の print() を消します。",
          "stock = 8\nstock = stock - 3\nprint(stock)  # 途中の確認\ntotal = stock + 2\nprint(total)", "途中は5、最後は7です。最後だけを出す問題なら、5を表示する行を消します。"),
    Entry("4. 別の値でも試す", "境目と空の値を確かめる", "ふだんの値で動いたら、ちょうど境目の値や空の一覧でも試します。直したあとは、前に動いた例ももう一度試します。",
          'stock = 3\nif stock < 3:\n    print("補充")\nelse:\n    print("足りる")', "3個ちょうどは「足りる」です。2個に変えると「補充」です。"),
)

ENTRIES = (FUNCTIONS, SPELLS, SYMBOLS, THINKING)
