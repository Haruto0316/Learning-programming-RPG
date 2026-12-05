"""見本を使って、実行の流れを一手ずつ説明する。"""

from dataclasses import dataclass

from learning.lessons import Lesson


@dataclass(frozen=True)
class PreviewStep:
    line: int
    explanation: str
    output_lines: int = 0
    cast: bool = False


BRANCH_SOURCE = (
    'if enemy.element == "water":\n'
    '    print("water")\n'
    'elif enemy.element == "fire":\n'
    '    print("fire")\n'
    'else:\n'
    '    print("wind")'
)

STEPS = {
    "intro": (
        PreviewStep(1, "# から始まる行はメモです。画面には何も出ません。"),
        PreviewStep(2, "最初の print() が文字を画面に出します。", 1),
        PreviewStep(3, "次の print() が数を別の行に出します。", 2),
    ),
    "power": (
        PreviewStep(1, "7と2を掛け、答えの14を power に覚えさせます。"),
        PreviewStep(2, "power が覚えた14を print() で表示します。", 1),
        PreviewStep(3, "cast() は同じ14を威力に使い、火の魔法を出します。", 1, True),
    ),
    "loops": (
        PreviewStep(1, "range(3) は0、1、2を順番に用意します。"),
        PreviewStep(2, "最初は i に0が入り、0を表示します。", 1),
        PreviewStep(2, "上の for に戻り、次の1を入れて表示します。", 2),
        PreviewStep(2, "最後の2を表示します。用意した数を使い終わり、繰り返しが止まります。", 3),
    ),
    "collections": (
        PreviewStep(1, "火と水の名前を順番にリストに入れます。"),
        PreviewStep(2, "位置は0から数えます。spells[0] は最初の fire です。", 1),
    ),
    "functions": (
        PreviewStep(1, "def で power を用意します。まだ計算はしません。"),
        PreviewStep(3, "power(7) で呼び出します。base に7、bonus に初期値3が入ります。"),
        PreviewStep(2, "7と3を足し、return で答えの10を呼び出した場所に返します。"),
        PreviewStep(3, "返った10を print() で表示します。", 1),
    ),
    "classes": (
        PreviewStep(1, "class で Fox の設計図を用意します。まだ1体も作っていません。"),
        PreviewStep(4, "Fox(6) が1体を作ると、最初の設定 __init__ が動きます。"),
        PreviewStep(3, "self は今作った1体です。その1体に威力6を覚えさせます。"),
        PreviewStep(5, "fox.power で、その1体が覚えた6を読み、表示します。", 1),
    ),
    "modules": (
        PreviewStep(1, "import で spell_math にまとめられた関数を使えるようにします。"),
        PreviewStep(2, "モジュール名の後ろに点を付け、double() を呼びます。6が12になります。"),
        PreviewStep(3, "power に覚えた12を画面に表示します。", 1),
    ),
    "records": (
        PreviewStep(1, "辞書とJSONの文字を行き来できる json を用意します。"),
        PreviewStep(2, "練習用の記録を使うために record を読み込みます。"),
        PreviewStep(3, "HP20を辞書に入れ、JSONの文字に変えて記録します。"),
        PreviewStep(4, "記録した文字を取り出し、辞書に戻します。"),
        PreviewStep(5, "鍵 hp の値20を取り出して画面に出します。", 1),
    ),
}


def preview_source(lesson: Lesson) -> str:
    return BRANCH_SOURCE if lesson.id == "branch" else lesson.sample


def branch_step(enemy: str) -> PreviewStep:
    return {
        "water": PreviewStep(2, "最初の if に当てはまったので、その下だけが動きます。", 1),
        "fire": PreviewStep(4, "if に当てはまらず、次の条件 elif に当てはまったので、その下が動きます。", 1),
        "wind": PreviewStep(6, "if と elif のどちらにも当てはまらず、else の下が動きます。", 1),
    }[enemy]
