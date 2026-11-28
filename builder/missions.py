"""制作ミッションの関数、解放条件、テストケース。"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Mission:
    filename: str
    label: str
    function: str
    parameters: tuple[str, ...]
    level: int
    task: str
    starter: str
    hints: tuple[str, ...]
    cases: tuple[tuple[tuple[int, ...], int | str], ...] = ()

    @property
    def signature(self) -> str:
        return f"{self.function}({', '.join(self.parameters)})"


MISSIONS = (
    Mission("presentation.py", "タイトルを決める", "title", (), 1,
            "ゲームの名前を1〜24文字で返します。遊ぶ人が最初に見る名前です。",
            'def title():\n    return ""\n',
            ('return の後ろに、ゲームの名前を書きます。', '例  return "星の森"')),
    Mission("combat.py", "ダメージを計算する", "damage", ("hp", "amount"), 2,
            "HPからダメージを引いた値を返します。ダメージが負なら0として扱い、残りHPも0を下回らないようにします。",
            "def damage(hp, amount):\n    return hp\n",
            ("max(0, amount) は、0とダメージのうち大きい方を返します。",
             "引き算の答えも max(0, 残りHP) に渡すと、0を下回りません。"),
            (((10, 3), 7), ((5, 20), 0), ((6, -2), 6), ((0, 1), 0), ((-1, 0), 0), ((7, 0), 7))),
    Mission("outcome.py", "勝敗を判定する", "battle_result", ("hero_hp", "enemy_hp"), 3,
            "自分のHPが0以下なら「defeat」、そうでなく相手が0以下なら「victory」、その他は「ongoing」を返します。",
            'def battle_result(hero_hp, enemy_hp):\n    return "ongoing"\n',
            ("if で自分のHPが0以下かを確認します。",
             "自分が負けていなければ、次に相手のHPが0以下かを確認します。"),
            (((10, 3), "ongoing"), ((10, 0), "victory"), ((10, -2), "victory"),
             ((0, 3), "defeat"), ((-1, 10), "defeat"), ((0, 0), "defeat"))),
)

FALLBACKS = ('def title():\n    return "名前のない冒険"\n',
             "def damage(hp, amount):\n    return max(0, hp - max(0, amount))\n",
             'def battle_result(hero_hp, enemy_hp):\n    if hero_hp <= 0:\n        return "defeat"\n'
             '    if enemy_hp <= 0:\n        return "victory"\n    return "ongoing"\n')
