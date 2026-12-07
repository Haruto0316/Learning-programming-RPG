"""敵の盾を外すコード課題。答えと、実際に動いた書き方を確認する。"""

from dataclasses import dataclass

from interpreter.evaluator import Outcome

WRITING_STARTS = {
    "print": ('print("表示する文字")',),
    "cast": ('cast("属性名", 威力)',),
    "variable": ("number = □", "print(number)"),
    "multiply": ("print(□ * □)",),
    "int": ('number = int("数字")', "print(number + □)"),
    "float": ('number = float("小数")', "print(number □ □)"),
    "str": ('# "HP " は P の後ろに空白1つ', 'print("HP " + str(□))'),
    "if": ("if □ < □:", '    print("□")'),
    "elif": ("if □ == □:", '    print("□")', "elif □ == □:", '    print("□")'),
    "else": ("if □ == □:", '    print("□")', "else:", '    print("□")'),
    "equal": ("print(□ == □)",),
    "and": ("if 条件 and 条件:", "    □"),
    "enemy.element": ("print(enemy)", "print(enemy.element)"),
    "for": ("for i in range(□):", "    □"),
    "range": ("for i in range(開始, 終了):", "    print(i)"),
    "while": ("n = □", "while 条件:", "    print(n)", "    n = n □ 1"),
    "break": ("for i in range(□):", "    if i == □:", "        break", "    print(i)"),
    "continue": ("for i in range(□):", "    if i == □:", "        continue", "    print(i)"),
    "list": ('items = ["□", "□"]', "print(items[位置])"),
    "dict": ('items = {"鍵": □}', 'print(items["鍵"])'),
    "tuple": ("items = (□, □)", "print(items[位置])"),
    "set": ("items = {□, □}", "print(□ in items)"),
    "append": ("items = []", 'items.append("□")', "print(items[位置])"),
    "in": ('items = ["□", "□"]', 'print("探す値" in items)'),
    "function": ("def voice():", '    print("□")', "voice()"),
    "argument": ("def show(n):", "    print(n)", "show(□)"),
    "return": ("def double(n):", "    return n * □", "print(double(□))"),
    "scope": ("wind = □", "def show():", "    wind = □", "    print(wind)"),
    "default": ("def bell(n=□):", "    print(n)", "bell()"),
    "reuse": ("def show(n):", "    print(n)", "show(□)", "show(□)"),
}

@dataclass(frozen=True)
class Trial:
    skill: str
    prompt: str
    output: str | None = None
    spell_power: int | None = None
    also: tuple[str, ...] = ()
    show_enemy_element: bool = False
    ignore_extra_spaces: bool = False
    cast_count: int = 1
    spell_elements: tuple[str, ...] = ()
    writing_start: tuple[str, ...] = ()

    @property
    def guide(self) -> tuple[str, ...]:
        return self.writing_start or WRITING_STARTS[self.skill]

    def output_matches(self, output: str, enemy_element: str) -> bool:
        expected = enemy_element if self.show_enemy_element else self.output
        if expected is None or [line.strip() for line in output.splitlines()] == expected.splitlines():
            return True
        if self.ignore_extra_spaces:
            line, newline, rest = output.partition("\n")
            return bool(newline) and not rest and line.split() == expected.split()
        return False

    def accepts(self, outcome: Outcome, enemy_element: str) -> bool:
        if outcome.error or not set((self.skill, *self.also)).issubset(outcome.features):
            return False
        if not self.output_matches(outcome.output, enemy_element):
            return False
        if self.spell_power is not None:
            elements = self.spell_elements or ("fire",) * self.cast_count
            return (tuple(spell.element for spell in outcome.spells) == elements
                    and all(spell.damage == self.spell_power for spell in outcome.spells))
        return not outcome.spells


TRIALS = {
    "print": Trial("print", 'print() で「ひかり」と1行表示しよう。', "ひかり"),
    "cast": Trial("cast", "cast() で威力14の火（fire）を詠唱しよう。", spell_power=14),
    "variable": Trial("variable", "変数に7を覚えさせ、その名前をprint()に入れて7と出そう。", "7"),
    "arithmetic": Trial("multiply", "6と2を掛け算して、print()で12と出そう。", "12"),
    "int": Trial("int", '文字の "12" をint()で整数に変え、3を足して15と出そう。', "15"),
    "float": Trial("float", '文字の "1.5" をfloat()で数に変え、2を足して3.5と出そう。', "3.5"),
    "str": Trial("str", "数の8を str() で文字に変えて「HP 8」と表示しよう。HPと8の間は半角スペース1つ。", "HP 8",
                 ignore_extra_spaces=True),
    "if": Trial("if", 'ifで3が5より小さいか調べ、当てはまる行から「通る」と出そう。', "通る"),
    "elif": Trial("elif", 'ifで2が1か、次にelifで2が2か調べ、「二番」と出そう。', "二番"),
    "else": Trial("else", 'ifで3が1か調べ、elseの行から「残り」と出そう。', "残り"),
    "compare": Trial("equal", "4と4が等しいか == で比べ、その答え True を出そう。", "True"),
    "logic": Trial("and", "2つの大小を and でつなぎ、答えを print() に入れよう。3が1より大きく、5が2より大きければ True。",
                   "True", writing_start=("print((□ > □) and (□ > □))",)),
    "element": Trial("enemy.element", "敵を調べてから、print(enemy.element) で今の属性を1行で表示しよう。", show_enemy_element=True),
    "for": Trial("for", "forで3回繰り返し、「こだま」と1行ずつ表示しよう。", "こだま\nこだま\nこだま"),
    "range": Trial("range", "range(2, 5) を使って2、3、4を1行ずつ表示しよう。", "2\n3\n4"),
    "while": Trial("while", "1から数え始め、whileで数が3以下の間、1、2、3を1行ずつ表示しよう。", "1\n2\n3"),
    "break": Trial("break", "range(5)で数え、2になったらbreakで終わろう。0と1だけを1行ずつ表示しよう。", "0\n1"),
    "continue": Trial("continue", "range(4)で数え、1の回だけcontinueで飛ばし、0、2、3を1行ずつ表示しよう。", "0\n2\n3"),
    "list": Trial("list", 'リストに「赤」「青」「緑」を入れ、3番目を表示しよう。', "緑", also=("index",),
                  writing_start=('items = ["□", "□", "□"]', "print(items[位置])")),
    "dict": Trial("dict", '辞書で mana に24を対応させ、鍵 mana から値を表示しよう。', "24", also=("index",)),
    "tuple": Trial("tuple", "タプルに11と22を入れ、後ろの値を取り出して表示しよう。", "22", also=("index",)),
    "set": Trial("set", "集合に3と6を入れ、8があるか in で調べて答えを表示しよう。", "False", also=("in",)),
    "append": Trial("append", "リストの最後に「かぎ」を足し、足した値を表示しよう。", "かぎ"),
    "membership": Trial("in", '「金」がリスト ["木", "金"] に入っているか調べ、答えを表示しよう。', "True", also=("list",)),
    "function": Trial("function", "voice() を作ろう。中で「風よ」を表示し、最後に voice() を1回呼ぼう。", "風よ"),
    "argument": Trial("argument", "数を受け取って表示する関数を作り、21を渡そう。", "21"),
    "return": Trial("return", "受け取った数を2倍して返す関数を作ろう。13を渡し、返ってきた26を表示しよう。", "26"),
    "scope": Trial("scope", "外で wind を9にする。関数の中だけ wind を4にして表示し、呼んだあと外でも wind を表示しよう。", "4\n9"),
    "default": Trial("default", "引数の初期値を6にして表示する関数を作り、かっこを空にして呼ぼう。", "6"),
    "reuse": Trial("reuse", "数を表示する関数を1つ作り、2、5の順に渡して2回呼ぼう。", "2\n5"),
    "make_familiar": Trial("constructor", "Bird を作り、__init__ の中で「誕生」と表示しよう。最後に Bird() を使おう。", "誕生",
                           writing_start=("class Bird:", "    def __init__(self):", '        print("□")', "Bird()")),
    "read_familiar": Trial("field_read", "Fox に威力12を覚えさせ、作った1体の .power を表示しよう。", "12",
                           writing_start=("class Fox:", "    def __init__(self, power):", "        self.power = power", "print(Fox(□).power)")),
    "use_method": Trial("method", "Bird に call(self) を作り、「羽音」を返そう。Bird().call() の答えを表示しよう。", "羽音", also=("return",),
                        writing_start=("class Bird:", "    def call(self):", '        return "□"', "print(Bird().call())")),
    "two_familiars": Trial("instances", "Fox から威力3の1体と16の1体を作ろう。それぞれの .power を順に表示しよう。", "3\n16",
                            also=("field_read",), writing_start=("class Fox:", "    def __init__(self, power):", "        self.power = power",
                                           "fox1 = Fox(□)", "fox2 = Fox(□)", "print(fox1.power)", "print(fox2.power)")),
    "inherit_familiar": Trial("inheritance", "Bird の call() は「星」を返す。Bird を引き継いだ StarBird から call() を使い表示しよう。", "星",
                               also=("method",), writing_start=("class Bird:", "    def call(self):", '        return "□"',
                                              "class StarBird(Bird):", "    pass", "print(StarBird().call())")),
    "module_import": Trial("spell_math.double", "spell_math の double() に9を渡し、答えを表示しよう。", "18",
                           writing_start=("import spell_math", "print(spell_math.double(□))")),
    "module_from": Trial("from_import", "from で boost だけを読み込み、8と5を渡して答えを表示しよう。", "13",
                         also=("spell_math.boost",), writing_start=("from spell_math import boost", "print(boost(□, □))")),
    "module_alias": Trial("import_alias", "spell_math を sm という短い名前で読み込み、7を2倍して表示しよう。", "14",
                          also=("spell_math.double",), writing_start=("import spell_math as sm", "print(sm.double(□))")),
    "module_math": Trial("math.isqrt", "math の isqrt() で、何を2回掛けると81になるか調べ、答えを表示しよう。", "9",
                         writing_start=("import math", "print(math.isqrt(□))")),
    "module_debug": Trial("spell_math.double", "ヒントのコードは符号が違います。5を2倍して3を足し、途中の10と答えの13を順に表示しよう。",
                          "10\n13", also=("variable",),
                          writing_start=("import spell_math", "base = spell_math.double(5)", "answer = base - 3",
                                         "print(base)", "print(answer)")),
    "module_exception": Trial("except.ValueError", 'try の中で int("火") を実行しよう。数に変えられなかったら except ValueError で代わりに12を入れ、最後に表示しよう。',
                              "12", also=("int",),
                              writing_start=("try:", '    power = int("火")', "except ValueError:",
                                             "    power = □", "print(power)")),
    "module_test": Trial("assert", "spell_math.double(6) の答えが12か、assert と == で確かめよう。成功したら「テストOK」と表示しよう。",
                         "テストOK", also=("spell_math.double", "equal"),
                         writing_start=("import spell_math", "assert spell_math.double(6) == □", 'print("テストOK")')),
    "record_json": Trial("json.loads", "鍵 hp に16を入れた辞書をJSONに変え、辞書に戻してHPを表示しよう。",
                          "16", also=("json.dumps", "index"),
                          writing_start=("import json", 'text = json.dumps({"hp": □})',
                                         "data = json.loads(text)", 'print(data["hp"])')),
    "record_slot": Trial("record.read", "「青い水晶」という文字を記録してから、取り出して表示しよう。",
                          "青い水晶", also=("record.write",),
                          writing_start=("import record", 'record.write("□")', "print(record.read())")),
    "record_corrupt": Trial("json.loads", 'try の中で json.loads("壊れた記録") を実行し、失敗したら except ValueError で「読み直し」と表示しよう。',
                             "読み直し", also=("except.ValueError",),
                             writing_start=("import json", "try:", '    json.loads("壊れた記録")',
                                            "except ValueError:", '    print("□")')),
    "record_missing": Trial("record.read", "まだ記録していない状態で読み、except FileNotFoundError で「記録なし」と表示しよう。",
                             "記録なし", also=("except.FileNotFoundError",),
                             writing_start=("import record", "try:", "    record.read()", "except FileNotFoundError:", '    print("□")')),
}

BOSS_FINALS = {
    "ward-village": Trial("print", "1行目で「火」を表示し、2行目で威力14の火（fire）を詠唱しよう。",
                          "火", spell_power=14, writing_start=('print("□")', 'cast("fire", □)')),
    "archive": Trial("int", 'int()で "9" を整数に変えて2倍しよう。答えを変数に入れ、表示と火の威力に使おう。',
                     "18", spell_power=18, also=("multiply", "variable"),
                     writing_start=('power = int("□") * □', "print(power)", 'cast("fire", power)')),
    "frost": Trial("and", "ifとandで3が5より小さく、5が7より小さいか調べ、両方当てはまれば威力16の火を詠唱しよう。",
                   spell_power=16, also=("if",)),
    "loop-grove": Trial("for", "1から4まで数え、2の回だけcontinueで飛ばそう。他の3回は威力12の火の魔法を使おう。",
                        spell_power=12, also=("continue",), cast_count=3,
                        writing_start=("for i in range(□, □):", "    if i == □:", "        continue", '    cast("fire", □)')),
    "spell-vault": Trial("list", "リストから火と水を順に取り出し、威力10の魔法を1回ずつ使おう。",
                        spell_power=10, also=("index", "for"), spell_elements=("fire", "water"),
                        writing_start=('spells = ["□", "□"]', "for i in range(□):", "    cast(spells[i], □)")),
    "wind-tower": Trial("function", "初期値5を足して返す関数を作り、15を渡そう。その答えを火の魔法の威力に使おう。",
                       spell_power=20, also=("argument", "default", "return"),
                       writing_start=("def power(base, bonus=□):", "    return □", 'cast("fire", power(□))')),
    "familiar-garden": Trial("method", "威力22を返す Fox の strike() を作り、返った数で風（wind）の魔法を使おう。",
                            spell_power=22, spell_elements=("wind",),
                            writing_start=("class Fox:", "    def strike(self):", "        return □", 'cast("wind", Fox().strike())')),
    "echo-library": Trial("module_call", "81の平方根と4を2倍した数を足そう。その答えを水（water）の威力に使おう。",
                          spell_power=17, spell_elements=("water",), also=("math.isqrt", "spell_math.double"),
                          writing_start=("import math", "import spell_math", "root = math.isqrt(□)", "extra = spell_math.double(□)", "power = root + extra",
                                         'cast("water", power)')),
    "memory-vault": Trial("json.loads", "威力18を鍵 power に入れてJSONで記録しよう。読み戻した威力で水（water）の魔法を使おう。",
                           spell_power=18, spell_elements=("water",), also=("json.dumps", "record.write", "record.read", "index"),
                           writing_start=("import json", "import record", 'text = json.dumps({"power": □})',
                                          "record.write(text)", "data = json.loads(record.read())", 'cast("water", data["power"])')),
}

BOSS_TRIALS = {
    "ward-village": (Trial("print", "合図として「門」と「ひらけ」を順番に1行ずつ表示しよう。", "門\nひらけ"),),
    "archive": (Trial("float", '文字の "2.5" を小数にして2倍し、答えを表示しよう。', "5.0", also=("multiply",)),),
    "frost": (Trial("enemy.element", "敵を調べ、属性が水か火なら「準備」と表示しよう。", "準備",
                    writing_start=("print(enemy)", "if 条件 or 条件:", "    print(□)")),),
    "loop-grove": (Trial("while", "7から数を1ずつ減らし、5以上の間だけ1行ずつ表示しよう。", "7\n6\n5"),),
    "spell-vault": (Trial("dict", '鍵 shield に31を対応させ、その値を5増やして36と表示しよう。', "36", also=("index",)),),
    "wind-tower": (Trial("reuse", "初期値4を足して返す関数を作ろう。8だけを渡した答えと、8と1を渡した答えを順に表示しよう。",
                         "12\n9", also=("default", "return"),
                         writing_start=("def add(base, bonus=□):", "    return □", "print(add(□))", "print(add(□, □))")),),
    "familiar-garden": (Trial("inheritance", "Bird の call() は「風」を返す。StormBird で「嵐」を返すよう上書きし、両方を順に表示しよう。",
                              "風\n嵐", also=("method", "instances"),
                              writing_start=("class Bird:", "    def call(self):", '        return "□"',
                                             "class StormBird(Bird):", "    def call(self):", '        return "□"',
                                             "print(Bird().call())", "print(StormBird().call())")),),
    "echo-library": (Trial("import_alias", "spell_math を sm として使い、20と9の平方根を boost() に渡して答えを表示しよう。",
                            "23", also=("spell_math.boost", "math.isqrt"),
                            writing_start=("import spell_math as sm", "import math", "root = math.isqrt(□)", "print(sm.boost(□, root))")),),
    "memory-vault": (Trial("json.loads", 'JSONの {"hints": 1} を辞書に戻し、鍵 hints の値が1なら「案内あり」と表示しよう。',
                             "案内あり", also=("if", "index"),
                             writing_start=("import json", """text = '{"hints": 1}'""", "settings = json.loads(text)",
                                            'if settings["hints"] == □:', '    print("□")')),),
}
BOSS_TRIALS = {area: (*trials, BOSS_FINALS[area]) for area, trials in BOSS_TRIALS.items()}
