"""制作ミッションの関数、解放条件、テストケース。"""

from dataclasses import dataclass

LEARNING_STEPS = (("序章", "はじめての火花"), ("第1章", "威力を変える"), ("第2章", "相手に合わせて選ぶ"),
                  ("第3章", "繰り返す魔法"), ("第4章", "魔法の管理"), ("第5章", "魔法の創造"),
                  ("第6章", "生命の創造"), ("第7章", "魔法の統合"), ("第8章", "魔法を組み合わせる"))
COMBAT_INDEX = 1
SPELL_DAMAGE_INDEX = 13


@dataclass(frozen=True)
class Mission:
    filename: str
    label: str
    function: str
    parameters: tuple[str, ...]
    level: int
    task: tuple[str, ...]
    starter: str
    hints: tuple[str, ...]
    writing: str
    cases: tuple[tuple[tuple[int | str | dict[str, int], ...], int | str | tuple[int | str, ...] | dict[str, int]], ...] = ()
    fields: tuple[str, ...] = ()

    @property
    def signature(self) -> str:
        return f"{self.function}({', '.join(self.parameters)})"

    @property
    def recommendation(self) -> str:
        return LEARNING_STEPS[self.level - 1][0]

    @property
    def lesson(self) -> str:
        return LEARNING_STEPS[self.level - 1][1]


MISSIONS = (
    Mission("presentation.py", "タイトルを決める", "title", (), 1,
            ("ゲームの名前を1〜24文字で決めます。",
             "return の後ろに書くと、",
             "その名前が最初の画面に出ます。"),
            "def title():\n    return \n",
            ('return の後ろに半角の引用符で囲んだ名前を書きます。', '"星の森" と書くと、星の森 と表示されます。'),
            'def / return / "文字"'),
    Mission("combat.py", "ダメージを計算する", "damage", ("hp", "amount"), 2,
            ("体力（hp）からダメージ（amount）",
             "を引きます。ダメージも残りの体力も、",
             "0より小さければ0にします。"),
            "def damage(hp, amount):\n    return \n",
            ("max(0, amount) は0とダメージを比べ、大きい方を選びます。",
             "引き算の答えも max(0, 残りの体力) で0より小さくならないようにします。"),
            "def / return / - / max()",
            (((10, 3), 7), ((5, 20), 0), ((6, -2), 6), ((0, 1), 0), ((-1, 0), 0), ((7, 0), 7))),
    Mission("outcome.py", "勝敗を判定する", "battle_result", ("hero_hp", "enemy_hp"), 3,
            ("自分の体力が0以下なら敗北 defeat。",
             "相手だけ0以下なら勝利 victory。",
             "両方に体力があれば続行 ongoing。"),
            "def battle_result(hero_hp, enemy_hp):\n    \n",
            ("hero_hp は自分の体力です。if と <= で0以下かを調べます。",
             "enemy_hp は相手の体力です。自分が負けていなければ次に調べます。"),
            "def / return / if / <= / \"文字\"",
            (((10, 3), "ongoing"), ((10, 0), "victory"), ((10, -2), "victory"),
             ((0, 3), "defeat"), ((-1, 10), "defeat"), ((0, 0), "defeat"))),
    Mission("experience.py", "経験値を増やす", "experience", ("current", "wins"), 4,
            ("current は今の経験値です。", "勝った回数 wins だけ、5ずつ足して",
             "新しい経験値を返しましょう。"),
            "def experience(current, wins):\n    \n",
            ("for i in range(wins): で勝った回数だけ繰り返します。",
             "繰り返しの中で current = current + 5 と書き、最後に current を返します。"),
            "def / return / for / range() / +",
            (((0, 1), 5), ((8, 3), 23), ((2, 0), 2), ((10, 4), 30))),
    Mission("inventory.py", "道具の個数を調べる", "item_count", ("name",), 5,
            ("herb は2個、key は1個です。", "道具の名前を鍵にして個数を探し、",
             "ない道具のときは0を返します。"),
            'def item_count(name):\n    items = {"herb": 2, "key": 1}\n    \n',
            ("name in items で、その道具があるか調べます。",
             "あれば items[name]、なければ0を返します。"),
            "def / return / dict / in / [鍵]",
            ((("herb",), 2), (("key",), 1), (("potion",), 0), (("",), 0))),
    Mission("recovery.py", "薬草で回復する", "heal", ("hp", "amount", "maximum"), 6,
            ("今のHP（hp）に回復量を足します。",
             "最大HP（maximum）まで回復できます。",
             "回復量（amount）がマイナスなら0です。"),
            "def heal(hp, amount, maximum):\n    return \n",
            ("max(0, amount) で回復量を0以上にします。",
             "回復したHPと maximum の小さい方を返します。",
             "HPが17、回復量が8、最大HPが20なら、答えは20です。"),
            "def / return / + / min() / max()",
            (((8, 5, 20), 13), ((17, 8, 20), 20), ((9, -4, 20), 9), ((8, 8, 12), 12), ((20, 8, 20), 20))),
    Mission("growth.py", "経験値からレベルを決める", "level_for", ("exp",), 6,
            ("経験値（exp）が5増えるごとに",
             "レベル1から1ずつ上がります。",
             "経験値がマイナスなら0にします。"),
            "def level_for(exp):\n    return \n",
            ("経験値が0、4、5、10なら順にレベル1、1、2、3です。",
             "exp // 5 で、経験値に5が何回入るか数えられます。",
             "max(0, exp) で経験値を0以上にしてから割り、1を足します。"),
            "def / return / max() / // / +",
            (((0,), 1), ((4,), 1), ((5,), 2), ((9,), 2), ((10,), 3), ((24,), 5), ((-8,), 1))),
    Mission("enemy.py", "敵の名前とHPを覚えさせる", "Enemy", ("name", "hp"), 7,
            ("Enemy は敵を作る設計図です。",
             "名前 name を self.name に入れます。",
             "体力 hp を self.hp に入れます。"),
            "class Enemy:\n    def __init__(self, name, hp):\n        self.name = \n        self.hp = \n",
            ("self は今作っている1体です。そこに名前とHPを覚えさせましょう。",
             "self.name = name で、受け取った名前をその1体に入れます。",
             "HPも同じように、self.hp に hp を入れます。"),
            "class / def __init__() / self.項目 = 値",
            ((("スライム", 12), ("スライム", 12)), (("森の鳥", 7), ("森の鳥", 7)),
             (("星の精", 25), ("星の精", 25)), (("影", 1), ("影", 1))), fields=("name", "hp")),
    Mission("player.py", "主人公の名前・HP・攻撃力", "Player", ("name", "hp", "attack"), 7,
            ("Player は主人公を作る設計図です。",
             "名前 name と体力 hp を覚えさせ、",
             "攻撃力 attack も覚えさせます。"),
            ("class Player:\n    def __init__(self, name, hp, attack):\n"
             "        self.name = \n        self.hp = \n        self.attack = \n"),
            ("name は名前、hp は体力、attack は攻撃力です。",
             "self.attack = attack で、受け取った攻撃力をその1人に入れます。"),
            "class / def __init__() / self.項目 = 値",
            ((("あなた", 20, 6), ("あなた", 20, 6)), (("リネ", 12, 9), ("リネ", 12, 9)),
             (("ノア", 31, 1), ("ノア", 31, 1))), fields=("name", "hp", "attack")),
    Mission("item.py", "道具の名前と回復量を決める", "Item", ("name", "recovery"), 7,
            ("Item は道具を作る設計図です。",
             "名前 name と回復量 recovery を、",
             "その道具の self. の項目に入れます。"),
            "class Item:\n    def __init__(self, name, recovery):\n        self.name = \n        self.recovery = \n",
            ("self.name に name を入れます。", "self.recovery に recovery を入れます。"),
            "class / def __init__() / self.項目 = 値",
            ((("薬草", 8), ("薬草", 8)), (("上薬草", 12), ("上薬草", 12)), (("空き瓶", 0), ("空き瓶", 0))),
            fields=("name", "recovery")),
    Mission("spell.py", "魔法の名前・威力・消費MP", "Spell", ("name", "power", "cost"), 7,
            ("Spell は魔法を作る設計図です。",
             "名前 name と威力 power を覚えさせ、",
             "消費MP cost も覚えさせます。"),
            ("class Spell:\n    def __init__(self, name, power, cost):\n"
             "        self.name = \n        self.power = \n        self.cost = \n"),
            ("名前は self.name、威力は self.power に入れます。", "消費MPは self.cost に入れます。"),
            "class / def __init__() / self.項目 = 値",
            ((("火花", 8, 3), ("火花", 8, 3)), (("水の矢", 12, 4), ("水の矢", 12, 4)),
             (("そよ風", 1, 1), ("そよ風", 1, 1))), fields=("name", "power", "cost")),
    Mission("npc.py", "案内役の名前とセリフ", "NPC", ("name", "line"), 7,
            ("NPC は会話する登場人物の設計図です。",
             "名前 name とセリフ line を受け取り、",
             "その人物の self. の項目に入れます。"),
            "class NPC:\n    def __init__(self, name, line):\n        self.name = \n        self.line = \n",
            ("self.name に name を入れます。", "self.line に line を入れます。"),
            "class / def __init__() / self.項目 = 値",
            ((("案内役リネ", "森の魔物を倒してね。"), ("案内役リネ", "森の魔物を倒してね。")),
             (("門番", "東の道を進んでね。"), ("門番", "東の道を進んでね。")),
             (("旅人", "こんにちは。"), ("旅人", "こんにちは。"))), fields=("name", "line")),
    Mission("quest.py", "依頼の名前と討伐する敵", "Quest", ("title", "target"), 7,
            ("Quest は依頼を作る設計図です。",
             "依頼の名前 title と敵の名前 target を、",
             "その依頼の self. の項目に入れます。"),
            "class Quest:\n    def __init__(self, title, target):\n        self.title = \n        self.target = \n",
            ("self.title に title を入れます。", "self.target に target を入れます。"),
            "class / def __init__() / self.項目 = 値",
            ((("森の見回り", "スライム"), ("森の見回り", "スライム")),
             (("橋の見回り", "木の番人"), ("橋の見回り", "木の番人")),
             (("夜の見回り", "影"), ("夜の見回り", "影"))), fields=("title", "target")),
    Mission("spell_damage.py", "魔法のダメージをつなぐ", "spell_damage", ("hp", "power"), 8,
            ("combat.py の damage を読み込みます。",
             "HPと魔法の威力を damage に渡し、",
             "残りのHPを返しましょう。"),
            "\n\ndef spell_damage(hp, power):\n    return \n",
            ("最初の空行に from combat import damage と書きます。",
             "damage(hp, power) で、受け取ったHPと威力を渡せます。",
             "return の後ろに damage(hp, power) を書くと、その答えを返せます。"),
            "from / import / damage() / return",
            (((12, 8), 4), ((5, 20), 0), ((6, -2), 6), ((-1, 0), 0), ((7, 0), 7))),
    Mission("savegame.py", "冒険の状態を記録する", "pack_save", ("hero", "enemy", "herbs", "mp", "hints"), 8,
            ("自分と敵のHP、薬草、MP、案内設定を",
             "それぞれ同じ名前の鍵に入れて、",
             "保存用の辞書を返しましょう。"),
            "def pack_save(hero, enemy, herbs, mp, hints):\n    return \n",
            ('辞書は {"hero": hero} のように、鍵と値を : でつなぎます。',
             "hero、enemy、herbs、mp、hints の5つを、同じ名前の鍵でまとめます。"),
            "def / return / {鍵: 値}",
            (((16, 4, 1, 2, 1), {"hero": 16, "enemy": 4, "herbs": 1, "mp": 2, "hints": 1}),
             ((20, 12, 2, 5, 0), {"hero": 20, "enemy": 12, "herbs": 2, "mp": 5, "hints": 0}),
             ((1, 1, 0, 0, 0), {"hero": 1, "enemy": 1, "herbs": 0, "mp": 0, "hints": 0}))),
    Mission("save_text.py", "記録用の文字を作る", "encode_save", ("data",), 8,
            ("data に入った辞書を JSON の文字にし、", "その文字を返しましょう。ゲームが", "返った文字をセーブ用のファイルに書きます。"),
            "import json\n\ndef encode_save(data):\n    return \n",
            ('json.dumps({"hp": 6}) は、辞書を \'{"hp": 6}\' のような文字に変えます。',
             "json.dumps(data) の答えを return しましょう。"),
            "import / json.dumps(data) / return",
            ((({"hp": 18, "mp": 7},), {"hp": 18, "mp": 7}), (({"herbs": 0},), {"herbs": 0}), (({},), {}))),
    Mission("load_text.py", "記録を読み戻す", "load_saved", ("text",), 8,
            ("ゲームがセーブから読んだ text を、", "JSONの文字から辞書に戻しましょう。", "文字が壊れていたら空の辞書を返します。"),
            "import json\n\ndef load_saved(text):\n    try:\n        return \n    except ValueError:\n        return \n",
            ('json.loads(\'{"hp": 6}\') の答えは、hp に6が入った辞書です。',
             "try の下で json.loads(text) の答えを返します。文字が壊れていると ValueError になり、except の下が動きます。",
             "空の辞書は {} と書きます。"),
            "import / json.loads(text) / try / except ValueError / return",
            ((('{"hero": 18,"mp": 2}',), {"hero": 18, "mp": 2}), (('{"herbs": 0}',), {"herbs": 0}), (("破損",), {}))),
    Mission("world_motion.py", "王都を歩けるようにする", "next_position", ("x", "y", "dx", "dy"), 8,
            ("今の座標 x・y に移動分 dx・dy を足す。", "移動先が横0〜9、縦0〜5の外にあるか、",
             "壁 (4, 2) なら動かず、座標を辞書で返す。"),
            "def next_position(x, y, dx, dy):\n    \n    return \n",
            ("まず移動先を2つの変数に入れます。右は x が1増え、上は y が1減ります。",
             "範囲外か、横4かつ縦2に当てはまるときは、元の x と y を返します。",
             '戻す辞書は {"x": x, "y": y} の形です。'),
            "if / and / or / return / {鍵: 値}",
            (((1, 1, 1, 0), {"x": 2, "y": 1}), ((1, 1, 0, 1), {"x": 1, "y": 2}), ((9, 2, 1, 0), {"x": 9, "y": 2}),
             ((0, 1, -1, 0), {"x": 0, "y": 1}), ((2, 0, 0, -1), {"x": 2, "y": 0}), ((2, 5, 0, 1), {"x": 2, "y": 5}),
             ((3, 2, 1, 0), {"x": 3, "y": 2}))),
    Mission("world_scene.py", "入力で画面を切り替える", "next_scene", ("scene", "action"), 8,
            ("title で enter を押すと field へ。",
             "field で talk／battle が届いたらその画面へ。",
             "talk／battle で back が届けば field へ。",
             "それ以外では元の scene を返します。"),
            "def next_scene(scene, action):\n    \n    return \n",
            ('if scene == "title" and action == "enter": で、画面と操作を両方調べます。',
             "移動先の画面名を return します。どれにも当てはまらなければ scene を返しましょう。"),
            "if / and / or / return",
            ((("title", "enter"), "field"), (("field", "talk"), "talk"), (("field", "battle"), "battle"),
             (("talk", "back"), "field"), (("battle", "back"), "field"), (("field", "back"), "field"),
             (("talk", "talk"), "talk"), (("title", "battle"), "title"))),
    Mission("kingdom_story.py", "復旧後の一言を書く", "restoration_message", (), 9,
            ("魔王襲来前の暮らしが戻ったとき、", "王都の広場に出す一文を自分で書こう。", "1文字以上、28文字以内にします。"),
            "def restoration_message():\n    return \n",
            ("たとえば、復旧したと分かる場所や、人々の暮らしの変化を一つ選びます。",
             "return の後に、書いた一文を引用符で囲みます。"),
            'def / return / "文字"'),
)

FALLBACKS = ('def title():\n    return "名前のない冒険"\n',
             "def damage(hp, amount):\n    return max(0, hp - max(0, amount))\n",
             'def battle_result(hero_hp, enemy_hp):\n    if hero_hp <= 0:\n        return "defeat"\n'
             '    if enemy_hp <= 0:\n        return "victory"\n    return "ongoing"\n',
             "def experience(current, wins):\n    for i in range(wins):\n        current = current + 5\n    return current\n",
             'def item_count(name):\n    items = {"herb": 2, "key": 1}\n    if name in items:\n        return items[name]\n    return 0\n',
             "def heal(hp, amount, maximum):\n    return min(maximum, hp + max(0, amount))\n",
             "def level_for(exp):\n    return 1 + max(0, exp) // 5\n",
             "class Enemy:\n    def __init__(self, name, hp):\n        self.name = name\n        self.hp = hp\n",
             "class Player:\n    def __init__(self, name, hp, attack):\n        self.name = name\n        self.hp = hp\n        self.attack = attack\n",
             "class Item:\n    def __init__(self, name, recovery):\n        self.name = name\n        self.recovery = recovery\n",
             "class Spell:\n    def __init__(self, name, power, cost):\n        self.name = name\n        self.power = power\n        self.cost = cost\n",
             "class NPC:\n    def __init__(self, name, line):\n        self.name = name\n        self.line = line\n",
             "class Quest:\n    def __init__(self, title, target):\n        self.title = title\n        self.target = target\n",
             "from combat import damage\n\ndef spell_damage(hp, power):\n    return damage(hp, power)\n",
             'def pack_save(hero, enemy, herbs, mp, hints):\n'
             '    return {"hero": hero, "enemy": enemy, "herbs": herbs, "mp": mp, "hints": hints}\n',
             "import json\n\ndef encode_save(data):\n    return json.dumps(data)\n",
             "import json\n\ndef load_saved(text):\n    try:\n        return json.loads(text)\n    except ValueError:\n        return {}\n",
             'def next_position(x, y, dx, dy):\n'
             '    nx = x + dx\n    ny = y + dy\n'
             '    if nx < 0 or nx > 9 or ny < 0 or ny > 5 or (nx == 4 and ny == 2):\n'
             '        return {"x": x, "y": y}\n    return {"x": nx, "y": ny}\n',
             'def next_scene(scene, action):\n'
             '    if scene == "title" and action == "enter":\n        return "field"\n'
             '    if scene == "field" and (action == "talk" or action == "battle"):\n        return action\n'
             '    if (scene == "talk" or scene == "battle") and action == "back":\n        return "field"\n'
             '    return scene\n',
             'def restoration_message():\n    return "レイナ王国に灯りと暮らしが戻りました。"\n')
