"""敵の盾を外すコード課題。答えと、実際に動いた書き方を確認する。"""

from dataclasses import dataclass

from interpreter.evaluator import Outcome
from learning.lessons import expected_output
from magic.spells import ELEMENT_NAMES, FIRE_NAME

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
    spell_targets: tuple[int, ...] = ()

    @property
    def guide(self) -> tuple[str, ...]:
        return self.writing_start or WRITING_STARTS[self.skill]

    @property
    def expected_elements(self) -> tuple[str, ...]:
        return self.spell_elements or (FIRE_NAME,) * self.cast_count

    def expected_result(self, enemy_element: str | None) -> str:
        parts = []
        if self.show_enemy_element:
            parts.append(expected_output(enemy_element) if enemy_element else "表示 調べた敵の属性名（英語）")
        elif self.output is not None:
            parts.append(expected_output(self.output))
        if self.spell_power is not None:
            elements = self.expected_elements
            if self.spell_targets:
                magic = "、".join(f"敵{target}に{ELEMENT_NAMES[element]}（{element}）"
                                 for element, target in zip(elements, self.spell_targets))
            elif len(set(elements)) == 1:
                magic = f"{ELEMENT_NAMES[elements[0]]}（{elements[0]}）"
                if len(elements) > 1:
                    magic += f" ×{len(elements)}回"
            else:
                magic = " → ".join(f"{ELEMENT_NAMES[element]}（{element}）" for element in elements)
            parts.append(f"詠唱 {magic}　威力{self.spell_power}")
        return " ／ ".join(parts)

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
            return (tuple(spell.element for spell in outcome.spells) == self.expected_elements
                    and (not self.spell_targets or tuple(spell.target for spell in outcome.spells) == self.spell_targets)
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
    "combo_text": Trial("int", "文字の7を整数にして5を足そう。答えを str() で文字に戻し、1行で「HP 12」と表示しよう。",
                        "HP 12", also=("str",), writing_start=('hp = int("□") + □', 'print("HP " + str(hp))')),
    "combo_list": Trial("for", "リスト [2, 6, 4] を順に調べ、5未満の数だけを1行ずつ表示しよう。",
                        "2\n4", also=("list", "index", "if", "range"),
                        writing_start=("values = [2, 6, 4]", "for i in range(□):", "    if values[i] < □:", "        print(values[i])")),
    "combo_function": Trial("function", "spell_math.double() で数を2倍して1を足す関数を作ろう。3と5で呼び、結果を順に表示しよう。",
                            "7\n11", also=("spell_math.double", "return", "reuse"),
                            writing_start=("import spell_math", "def power(base):", "    return spell_math.double(base) + □",
                                           "print(power(□))", "print(power(□))")),
    "combo_error": Trial("try", "「未定」を int() で整数にできなければ3を使おう。結果を double() で2倍して表示しよう。",
                         "6", also=("int", "except.ValueError", "spell_math.double"),
                         writing_start=("import spell_math", "try:", '    value = int("未定")', "except ValueError:",
                                        "    value = □", "print(spell_math.double(value))")),
    "road_stock": Trial("dict", '辞書の鍵 "stone" から6を取り出し、int() で整数にして2倍し、12と表示しよう。', "12",
                        also=("int", "index", "multiply"),
                        writing_start=('stock = {"stone": "6"}', 'amount = int(stock["stone"])', "print(amount * □)")),
    "road_total": Trial("for", "リスト [2, 3, 4] から、3以上の数だけを足そう。合計を1行表示しよう。", "7",
                        also=("range", "if", "index"),
                        writing_start=("values = [2, 3, 4]", "total = 0", "for i in range(□):", "    if values[i] >= □:",
                                       "        total = total + values[i]", "print(total)")),
    "road_report": Trial("reuse", "数を受け取って前に「残り 」を付ける関数を作ろう。6と2で呼び、順に表示しよう。",
                         "残り 6\n残り 2", also=("str", "return"),
                         writing_start=("def show(amount):", '    return "残り " + str(amount)', "print(show(□))", "print(show(□))")),
    "castle_check": Trial("try", '文字の「欠け」を数にできなければ4を使い、assert で4と同じか確かめよう。最後に「準備」と表示しよう。',
                          "準備", also=("int", "except.ValueError", "assert"),
                          writing_start=("try:", '    power = int("欠け")', "except ValueError:", "    power = □",
                                         "assert power == □", 'print("□")')),
    "castle_formula": Trial("method", "Fox に威力7を覚えさせよう。strike() で威力を2倍して返し、その答えを表示しよう。",
                            "14", also=("constructor", "multiply", "field_read"),
                            writing_start=("class Fox:", "    def __init__(self, power):", "        self.power = power",
                                           "    def strike(self):", "        return self.power * □", "print(Fox(□).strike())")),
    "castle_relay": Trial("module_call", "math.isqrt() で49の平方根を求め、str() で文字にして「鍵7」と表示しよう。",
                           "鍵7", also=("math.isqrt", "str"),
                           writing_start=("import math", "number = math.isqrt(□)", 'print("鍵" + str(number))')),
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
    "spell-vault": Trial("list", "試練の中の敵は2体。リストから火、水を順に取り出し、敵1に火、敵2に水を威力10で使おう。cast() の3つ目は敵の番号。",
                        spell_power=10, also=("index", "for"), spell_elements=("fire", "water"), spell_targets=(1, 2),
                        writing_start=('spells = ["□", "□"]', "for i in range(□):", "    cast(spells[i], □, i + 1)")),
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
    "memory-vault": Trial("method", "Crystal の power() が、spell_math.boost() で14に8を足して返すようにしよう。その答えで水の魔法を使おう。",
                          spell_power=22, spell_elements=("water",), also=("spell_math.boost", "return"),
                          writing_start=("import spell_math", "class Crystal:", "    def power(self):",
                                         "        return spell_math.boost(□, □)", 'cast("water", Crystal().power())')),
    "citadel-road": Trial("function", "10に5を足す関数を作ろう。答えが15なら、その威力で風の魔法を使おう。",
                           spell_power=15, spell_elements=("wind",), also=("if", "return"),
                           writing_start=("def power(base):", "    return base + □", "amount = power(□)",
                                          "if amount == □:", '    cast("wind", amount)')),
    "demon-castle": Trial("dict", "辞書の fire の値を13にし、boost() で9を足そう。その数が20以上なら、その威力で火の魔法を使おう。",
                           spell_power=22, also=("if", "index", "spell_math.boost"),
                           writing_start=("import spell_math", 'spells = {"fire": □}', 'power = spell_math.boost(spells["fire"], □)',
                                          "if power >= □:", '    cast("fire", power)')),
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
    "memory-vault": (Trial("dict", '辞書の鍵 "shards" に4を入れよう。その値が3以上なら「起動」と表示しよう。',
                            "起動", also=("if", "index"),
                            writing_start=('stock = {"shards": □}', 'if stock["shards"] >= □:', '    print("□")')),),
    "citadel-road": (Trial("int", "辞書の鍵 guards から文字の3を取り出して整数にし、4倍した答えを表示しよう。",
                             "12", also=("dict", "index", "multiply"),
                             writing_start=('status = {"guards": "3"}', 'number = int(status["guards"])', "print(number * □)")),),
    "demon-castle": (Trial("for", "0から3までを調べ、奇数だけを double() で2倍して1行ずつ表示しよう。",
                           "2\n6", also=("range", "if", "spell_math.double"),
                           writing_start=("import spell_math", "for i in range(□):", "    if i % 2 != 0:",
                                          "        print(spell_math.double(i))")),),
}
BOSS_MIDDLES = {
    "archive": Trial("int", '文字の "17" を int() で整数にして3を足し、封印の番号「20」を表示しよう。', "20"),
    "frost": Trial("if", '気温がマイナス2度のとき、if で0度より低いか調べ、低ければ「凍る」と表示しよう。', "凍る"),
    "loop-grove": Trial("range", "for と range で3から6まで数え、各数を2倍して1行ずつ表示しよう。",
                        "6\n8\n10\n12", also=("for", "multiply"),
                        writing_start=("for n in range(□, □):", "    print(n * □)")),
    "spell-vault": Trial("list", 'リスト [4, 7, 9] の2番目の数を取り出し、3倍した答えを表示しよう。',
                         "21", also=("index", "multiply"), writing_start=("parts = [4, 7, 9]", "print(parts[□] * □)")),
    "wind-tower": Trial("return", "受け取った数に6を足して返す関数を作ろう。9を渡して答えを表示しよう。",
                        "15", also=("argument",), writing_start=("def wind(n):", "    return n + □", "print(wind(□))")),
    "familiar-garden": Trial("method", "Bird に数の8を返す call(self) を作り、返った数を2倍して表示しよう。",
                             "16", also=("return", "multiply"), writing_start=("class Bird:", "    def call(self):",
                             "        return □", "print(Bird().call() * □)")),
    "echo-library": Trial("math.isqrt", "math.isqrt() で64の平方根を求め、それを spell_math.double() で2倍して表示しよう。",
                          "16", also=("spell_math.double",), writing_start=("import math", "import spell_math",
                          "root = math.isqrt(□)", "print(spell_math.double(root))")),
    "memory-vault": Trial("int", '文字の "6" を整数にし、spell_math.double() で2倍した答えを表示しよう。',
                          "12", also=("spell_math.double",), writing_start=("import spell_math", 'n = int("□")',
                          "print(spell_math.double(n))")),
    "citadel-road": Trial("for", "石材の数 [2, 5, 8] を for で順に調べ、5以上だけを1行ずつ表示しよう。",
                          "5\n8", also=("if", "list"), writing_start=("for n in [2, 5, 8]:", "    if n >= □:", "        print(n)")),
    "demon-castle": Trial("function", '文字の数を整数にして3倍した値を返す関数を作ろう。"7" を渡して答えを表示しよう。',
                          "21", also=("return", "multiply", "int"), writing_start=("def seal(text):", "    return int(text) * □",
                          'print(seal("□"))')),
}
BOSS_TRIALS = {area: (*trials, BOSS_MIDDLES[area], BOSS_FINALS[area]) for area, trials in BOSS_TRIALS.items()
               if area in BOSS_MIDDLES}


def boss_answer_key(area: str, index: int) -> str:
    # 旧版の最後の問題（1）の解答を引き続き参照できるようにする。
    return f"{area}:boss:{('0', 'middle', '1')[index]}"
