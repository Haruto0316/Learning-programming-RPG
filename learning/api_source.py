"""図鑑に表示する、ゲーム専用APIの実装抜粋。"""

import ast
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from textwrap import dedent

from content_revision import PACKAGED


@dataclass(frozen=True)
class ApiSource:
    title: str
    file: str
    names: tuple[str, ...]
    explanation: str

    @lru_cache
    def lines(self) -> tuple[str, ...]:
        if PACKAGED:
            from play_materials import PAGES

            return PAGES[self.title]
        source = (Path(__file__).resolve().parents[1] / self.file).read_text(encoding="utf-8")
        rows = source.splitlines()
        definitions = {node.name: node for node in ast.walk(ast.parse(source))
                       if isinstance(node, (ast.FunctionDef, ast.ClassDef))}
        snippets = []
        for name in self.names:
            node = definitions[name]
            snippets.append(dedent("\n".join(rows[node.lineno - 1:node.end_lineno])))
        return tuple("\n\n\n".join(snippets).splitlines())


RECORD = ApiSource("record", "interpreter/game_api.py", ("VirtualRecord",),
                   "write() は文字を self.text に保存します。read() はその文字を返します。"
                   "json.loads(record.read()) では、先に read() が動き、返った文字を loads() が辞書に戻します。")
SPELL_MATH = ApiSource("spell_math", "interpreter/game_api.py", ("boost", "double"),
                       "boost() は2つの数を足し、double() は渡された数を2倍して返します。"
                       "import すると、spell_math の後ろに点を付けてこの関数を呼べます。")
CAST = ApiSource("cast()", "magic/spells.py", ("elemental_spell",),
                 "cast() はこの処理で属性と威力を確かめ、戦闘に渡す魔法を作ります。"
                 "Spell に威力、基本の消費MP、属性、攻撃先の番号を入れて返します。")
ANALYZE = ApiSource("print(enemy)", "interpreter/evaluator.py", ("analyze_enemy",),
                    "この書き方を見つけると、ゲームは敵を分析する印を付けます。"
                    "戦闘画面には、印を受け取ってから敵の情報が表示されます。")
ENEMY_ELEMENT = ApiSource("enemy.element", "interpreter/evaluator.py", ("read_enemy_element",),
                          "敵を分析済みか確かめ、相手の属性を文字列で返します。"
                          "たとえば水の敵なら water を返すので、if で比べられます。")
KINGDOM_VIEW = ApiSource("Pygame の見本", "builder/kingdom_view.py", ("run", "tile_at", "draw"),
                         "run() は入力を読み、座標や画面を変え、最後に描きます。tile_at() はマスの場所をピクセルに変えます。"
                         "draw() が灯りに使う数は時間で変わるので、点滅のように見えます。")

API_SOURCES = {
    "record.write() / read()": RECORD,
    "import / as": SPELL_MATH,
    "from ... import": SPELL_MATH,
    "cast()": CAST,
    "cast() の攻撃先": CAST,
    "print(enemy)": ANALYZE,
    "enemy.element": ENEMY_ELEMENT,
    "型変換で攻撃する": CAST,
    "自作関数で攻撃する": CAST,
    "fire": CAST,
    "water": CAST,
    "wind": CAST,
    "Pygameで画面を動かす": KINGDOM_VIEW,
}
