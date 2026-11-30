"""敵の盾を外すコード課題。答えと、実際に動いた書き方を確認する。"""

from dataclasses import dataclass

from interpreter.evaluator import Outcome


@dataclass(frozen=True)
class Trial:
    skill: str
    prompt: str
    output: str | None = None
    fire_power: int | None = None
    also: tuple[str, ...] = ()
    show_enemy_element: bool = False
    ignore_extra_spaces: bool = False
    cast_count: int = 1

    def output_matches(self, output: str, enemy_element: str) -> bool:
        expected = enemy_element if self.show_enemy_element else self.output
        if expected is None or output == expected + "\n":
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
        if self.fire_power is not None:
            return len(outcome.spells) == self.cast_count and all(
                spell.element == "fire" and spell.damage == self.fire_power for spell in outcome.spells)
        return True


TRIALS = {
    "print": Trial("print", 'print() で「ひかり」と1行表示しよう。', "ひかり"),
    "cast": Trial("cast", "cast() で威力14の火（fire）を詠唱しよう。", fire_power=14),
    "variable": Trial("variable", "変数に7を覚えさせ、その名前をprint()に入れて7と出そう。", "7"),
    "arithmetic": Trial("multiply", "6と2を掛け算して、print()で12と出そう。", "12"),
    "int": Trial("int", '文字の "12" をint()で整数に変え、3を足して15と出そう。', "15"),
    "float": Trial("float", '文字の "1.5" をfloat()で数に変え、2を足して3.5と出そう。', "3.5"),
    "str": Trial("str", "数の8を str() で文字に変えて、「HP 8」と1行で表示しよう。", "HP 8",
                 ignore_extra_spaces=True),
    "if": Trial("if", 'ifで3が5より小さいか調べ、当てはまる行から「通る」と出そう。', "通る"),
    "elif": Trial("elif", 'ifで2が1か、次にelifで2が2か調べ、「二番」と出そう。', "二番"),
    "else": Trial("else", 'ifで3が1か調べ、elseの行から「残り」と出そう。', "残り"),
    "compare": Trial("equal", "4と4が等しいか == で比べ、その答え True を出そう。", "True"),
    "logic": Trial("and", "3が1より大きく、5が2より大きいかをandで調べてTrueと出そう。", "True"),
    "element": Trial("enemy.element", "敵を調べてから、print(enemy.element) で今の属性を1行で表示しよう。", show_enemy_element=True),
    "for": Trial("for", "forで3回繰り返し、「こだま」と1行ずつ表示しよう。", "こだま\nこだま\nこだま"),
    "range": Trial("range", "range(2, 5) を使って2、3、4を1行ずつ表示しよう。", "2\n3\n4"),
    "while": Trial("while", "1から数え始め、whileで数が3以下の間、1、2、3を1行ずつ表示しよう。", "1\n2\n3"),
    "break": Trial("break", "range(5)で数え、2になったらbreakで終わろう。0と1だけを1行ずつ表示しよう。", "0\n1"),
    "continue": Trial("continue", "range(4)で数え、1の回だけcontinueで飛ばし、0、2、3を1行ずつ表示しよう。", "0\n2\n3"),
}

BOSS_FINALS = {
    "ward-village": Trial("print", "「火」と表示し、次の行で威力14の火（fire）を詠唱しよう。", "火", fire_power=14),
    "archive": Trial("int", 'int()で "9" を整数に変えて2倍しよう。答えを変数に入れ、表示と火の威力に使おう。',
                     "18", fire_power=18, also=("multiply", "variable")),
    "frost": Trial("and", "ifとandで3が5より小さく、5が7より小さいか調べ、両方当てはまれば威力16の火を詠唱しよう。",
                   fire_power=16, also=("if",)),
    "loop-grove": Trial("for", "0から3まで数え、1の回だけcontinueで飛ばそう。他の3回は威力12の火の魔法を使おう。",
                        fire_power=12, also=("continue",), cast_count=3),
}
