"""コードを書く場面ごとに使う、短い操作チュートリアル。"""

from dataclasses import dataclass

from core.game import Scene


@dataclass(frozen=True)
class GuideCard:
    title: str
    body: str
    example: str = ""


EDITOR_BASICS = (
    GuideCard("改行と行の順番", "Enter で次の行へ移ります。上の行から順に動くので、数を覚えさせる行を、それを使う行より先に書きます。",
              "fruit = 3\nprint(fruit)"),
)
LESSON_BASICS = {
    "intro": GuideCard("文字を出すときのかっこ", 'print() の中に出したいものを書きます。文字を出すときは、半角の " で両側を囲みます。',
                       'print("こんにちは")'),
    "power": EDITOR_BASICS[0],
    "branch": GuideCard("字下げで if の中に入れる", "Tab で4つぶん右へ、Shift＋Tab で左へ戻せます。if の最後の : のあとで Enter を押すと、自動で右にずれます。else は if と同じ位置にそろえます。",
                        'if 2 < 3:\n    print("当てはまる")\nelse:\n    print("当てはまらない")'),
    "loops": GuideCard("繰り返す行を字下げする", "for の行の最後に : を書いて Enter を押します。繰り返したい行は空白4つぶん右に置きます。",
                       "for i in range(3):\n    print(i)"),
    "collections": GuideCard("入れ物から値を取り出す", "名前の後ろに [ ] を書きます。リストは0から数え、辞書は鍵を使います。",
                             'power = {"wind": 17}\nprint(power["wind"])'),
    "functions": GuideCard("自分の関数を書く", "def の行の次を字下げして答えを返します。関数を呼び出す行は左端から書きます。",
                           "def double(n):\n    return n * 2\nprint(double(7))"),
    "classes": GuideCard("クラスの中にメソッドを書く", "class の下は空白4つ、メソッドで動かす行は8つです。召喚獣を作る行は左端に戻します。",
                         "class Fox:\n    def __init__(self, power):\n        self.power = power\nfox = Fox(6)"),
    "modules": GuideCard("まとめた関数を読み込む", "先に import を書きます。使うときは、モジュールの名前と関数の名前を半角の点でつなぎます。",
                         "import spell_math\nprint(spell_math.double(6))"),
}
RUN = GuideCard("F5  実行", "いま書いてあるコードを動かします。下の「出力結果」を見ると、画面に出した文字や数を確認できます。")
CHECK = GuideCard("F5  判定", "いまの答えを試します。間違えたときは下の説明を読み、書き直して何度でも試せます。")
HINT = GuideCard("F1  ヒント", "次に何を書けばよいか迷ったときに押します。押すたびに、少しずつ詳しいヒントに進みます。")
PREV_HINT = GuideCard("F2  前のヒント", "ひとつ前のヒントに戻ります。自分で考えたいときに、短い説明を読み直せます。")
SAVE = GuideCard("F6  保存", "保存先の枠を確認し、Enter で保存します。途中のコードも保存できます。")
SLOTS = GuideCard("F7  保存枠を選ぶ", "F7 で次の枠に進み、Shift+F7 で前の枠に戻れます。保存済みコードの上にあるボタンでも選べます。")
LOAD = GuideCard("F8  呼び出す", "枠を選び、F8 で確認を開きます。Enter を押すと、編集欄が保存したコードに置き換わります。")
RESET = GuideCard("F9  リセット", "いま編集中のコードを空にします。Ctrl＋Z で戻せます。")
INDEX = GuideCard("F11  コード図鑑", "関数の使い方や記号の意味を調べます。閉じると、書いていたコードに戻れます。")

EXAM_GUIDES = (CHECK, HINT, PREV_HINT, RESET, INDEX)
SCENE_GUIDES = {
    Scene.TUTORIAL: (RUN, LESSON_BASICS["intro"], *EDITOR_BASICS,
                     GuideCard("F8  見本に戻す", "書き換える前の3行をエディターに戻します。"), RESET,
                     GuideCard("F10  旅を始める", "見本を動かしたら、村へ進みます。")),
    Scene.BATTLE: (
        GuideCard("F5  コードを実行", "盾があるときは、画面上部の問題に答えましょう。正解すると入力欄が空になります。敵の盾が外れたら cast() で魔法を使えます。"),
        GuideCard("敵を調べる", "このコードを書いて F5 を押すと、敵の名前・HP・属性が分かります。ターンやMPは使いません。",
                  "print(enemy)"),
        GuideCard("F4  属性相性表", "相手にどの魔法が効きやすいかを確認します。表を見ている間は戦いが進みません。"),
        SAVE, SLOTS, LOAD, RESET, INDEX,
    ),
    Scene.CODE_EDITOR: (SAVE, SLOTS, LOAD, RESET, INDEX),
    Scene.BUILDER: (
        GuideCard("def の次の行を書く", "def の行の下に、関数の動きを書きます。Enter のあと、右にずれた位置に答えを書きます。",
                  'def title():\n    return "星の森"'),
        GuideCard("F5  テスト", "コードの答えが課題の条件に合うか確かめます。合格すると、そのコードがRPGに加わります。"),
        HINT,
        GuideCard("F2  前のファイル", "制作するファイルを1つ前へ切り替えます。"),
        GuideCard("F3  次のファイル", "制作するファイルを1つ次へ切り替えます。"),
        GuideCard("F4  書き方・魔法", "いまの課題で使う書き方や魔法を確認します。"),
        GuideCard("F6  下書き保存", "いま開いているファイルのコードを下書きとして残します。"),
        GuideCard("F7  プレビュー", "合格したコードを組み合わせたRPGの動きを確認します。"),
        GuideCard("F8  ZIP出力", "すべての制作課題に合格したら、自作RPGをZIPに書き出します。"),
        RESET,
        GuideCard("F10  履歴", "このファイルで前に保存したコードを表示します。"), INDEX,
    ),
}
