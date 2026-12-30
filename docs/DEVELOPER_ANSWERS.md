# 開発者用の模範解答

現在遊べる課題の動作確認に使う解答例です。同じ結果になる別の書き方も使えます。

## 戦闘チュートリアル

### 序章「はじめての火花」

- 練習1は **2番** の `"Sun"`。文字の両側を `"` で囲みます。
- 練習2は **3番** の `print("Moon")`。先に `print`、その後ろのかっこに文字を書きます。

実践では小文字の fire を1行だけ表示します。

```python
print("fire")
```

復習では大文字 L から始まる Light を1行だけ表示します。

```python
print("Light")
```

### 第1章「威力を変える」

- 練習1は **2番** の `12`。
- 練習2は **2番** の `power = 10`。先に数を覚えさせます。

実践では `power` に18を覚えさせて、火の魔法の威力に使います。

```python
power = 18
cast("fire", power)
```

復習では威力を12にします。

```python
power = 12
cast("fire", power)
```

### 第2章「相手に合わせて選ぶ」

- 練習1は **2番** の `enemy.element == "water"`。同じかどうかは `==` で調べます。
- 練習2は **2番** の「else の下」。

実践では水の相手に風、火の相手に水を威力16で使います。

```python
if enemy.element == "water":
    cast("wind", 16)
else:
    cast("water", 16)
```

復習では威力を12にします。

```python
if enemy.element == "water":
    cast("wind", 12)
else:
    cast("water", 12)
```

### 第3章「繰り返す魔法」

- 練習1は **1番** の `0`。`range(3)` では0、1、2の順に数えます。
- 練習2は **2番** の `continue`。今回だけ飛ばして次に進みます。

実践では、威力10の火の魔法を3回使います。

```python
for i in range(3):
    cast("fire", 10)
```

復習では、威力12の火の魔法を2回使います。

```python
for i in range(2):
    cast("fire", 12)
```

こだまの森のボスの最後の問題では、1から4まで数えて2の回を飛ばし、威力12の火の魔法を3回使います。

```python
for i in range(1, 5):
    if i == 2:
        continue
    cast("fire", 12)
```

### 第4章「魔法の管理」

- 練習1は **2番** の `1`。リストの位置は0から数えます。
- 練習2は **1番** の `append`。リストの最後に項目を足します。

```python
power = {"wind": 17}
print(power["wind"])
```

工房のボスの最後の問題では、火と水をリストから順番に取り出します。敵の番号は1から始まるので、リストの位置に1を足して渡します。

```python
spells = ["fire", "water"]
for i in range(2):
    cast(spells[i], 10, i + 1)
```

### 第5章「魔法の創造」

選択問題の答えは「7」と「return」です。実践試験の出力は `11` です。

```python
def power(base, bonus=3):
    return base + bonus

print(power(8))
```

守護モンスター戦で指定される出力と、練習する書き方を示します。名前は問題文に合わせてください。

| 問題 | 書き方 |
| --- | --- |
| 関数の定義 | `def voice():` の中で `print("風よ")` を実行し、外で `voice()` を呼ぶ |
| 引数 | `def show(n):` の中で `print(n)` を実行し、外で `show(21)` を呼ぶ |
| 戻り値 | `def double(n):` の中で `return n * 2` と書き、外で `print(double(13))` を実行する |
| 関数の中の変数 | 外で `wind = 9`、関数の中で `wind = 4` として順に `4` と `9` を表示する |
| デフォルト引数 | `def bell(n=6):` の中で `print(n)` を実行し、外で `bell()` を呼ぶ |
| 再利用 | `def show(n):` の中で `print(n)` を実行し、外で `show(2)` と `show(5)` を呼ぶ |

ボス戦の最初は、`add(base, bonus=4)` の中で `return base + bonus` と書き、`print(add(8))` と `print(add(8, 1))` を順に実行すると `12` と `9` が出ます。最後の問題では、作った関数の答えを魔法の威力に使います。

```python
def power(base, bonus=5):
    return base + bonus

cast("fire", power(15))
```

### 第6章「生命の創造」

選択問題の答えは「威力が6の召喚獣」と「今作っている召喚獣」です。実践試験は威力9の実体を作ります。

```python
class Fox:
    def __init__(self, power):
        self.power = power

fox = Fox(9)
print(fox.power)
```

最初のボス問題では、`Bird.call()` が「風」、それを引き継ぐ `StormBird.call()` が「嵐」を返すようにして順に表示します。最後はメソッドが返す22を風の威力に使います。

```python
class Fox:
    def strike(self):
        return 22

cast("wind", Fox().strike())
```

### 第7章「魔法の統合」

選択問題の答えは `spell_math.double(6)` と `boost(4, 5)` です。実践試験は次のコードで17を出します。

```python
from spell_math import boost
print(boost(11, 6))
```

「誤記の見張り」では、10に3を足して13になるように直し、途中の10と答えの13を表示します。

```python
import spell_math
base = spell_math.double(5)
answer = base + 3
print(base)
print(answer)
```

「変換の番人」では、数に変えられなかったときだけ代わりに12を使います。

```python
try:
    power = int("火")
except ValueError:
    power = 12
print(power)
```

「検算の番人」では、6を2倍すると12になることをテストしてから、成功を表示します。

```python
import spell_math
assert spell_math.double(6) == 12
print("テストOK")
```

ボスの最初の問題では `import spell_math as sm` と `import math` を書き、`print(sm.boost(20, math.isqrt(9)))` で23を出します。最後は2つのモジュールから得た9と8を足して、水の魔法に使います。

```python
import math
import spell_math
power = math.isqrt(81) + spell_math.double(4)
cast("water", power)
```

### 第8章から最終章までの実践試験

第8章は、文字を整数にして、その答えを `double()` に渡します。

```python
import spell_math
print(spell_math.double(int("9")))
```

第9章は、辞書の値を同じ関数に渡して判定します。

```python
def supply(amount):
    if amount < 4:
        return "追加"
    return "十分"

stock = {"small": 2, "large": 4}
print(supply(stock["small"]))
print(supply(stock["large"]))
```

最終章は、数に変えられない文字が来た場合も、関数から代わりの値を返します。

```python
def read_power(text):
    try:
        return int(text)
    except ValueError:
        return 1

print(read_power("9"))
print(read_power("欠け"))
```

守護モンスターとボスの解答例は、検証で使用している [`tests/test_campaign.py`](../tests/test_campaign.py) の `COMBINATION_ANSWERS`、`BOSS_OPENERS`、`FINALS` にあります。

## 王国の復旧

課題15以降の解答例は、実行プレビューでも使う [`builder/missions.py`](../builder/missions.py) の `FALLBACKS` にあります。記録を辞書にまとめ、JSONの文字に変え、読み戻す課題に続いて、王都の座標と画面の切り替え、復旧後の一文を作ります。

### 課題1 `presentation.py`

ゲームを始めると、最初に「星の森」と表示されます。

```python
def title():
    return "星の森"
```

### 課題2 `combat.py`

第1章の解答例です。たとえば `damage(10, 3)` の答えは `7`、`damage(5, 20)` の答えは `0` です。

```python
def damage(hp, amount):
    return max(0, hp - max(0, amount))
```

第2章のレッスンに合格した後は、`if` でも書けます。

```python
def damage(hp, amount):
    if amount < 0:
        amount = 0
    remaining = hp - amount
    if remaining < 0:
        return 0
    return remaining
```

### 課題3 `outcome.py`

自分の体力が0以下なら負けです。相手だけが0以下なら勝ちで、両方に体力があれば戦いが続きます。

```python
def battle_result(hero_hp, enemy_hp):
    if hero_hp <= 0:
        return "defeat"
    if enemy_hp <= 0:
        return "victory"
    return "ongoing"
```

### 課題4 `experience.py`

勝った回数だけ5を足して、新しい経験値を返します。

```python
def experience(current, wins):
    for i in range(wins):
        current = current + 5
    return current
```

### 課題5 `inventory.py`

```python
def item_count(name):
    items = {"herb": 2, "key": 1}
    if name in items:
        return items[name]
    return 0
```

### 課題6 `recovery.py`

HPが17のときに8回復しても、最大HPが20なら答えは20です。回復量がマイナスのときは0を使います。

```python
def heal(hp, amount, maximum):
    after = hp + max(0, amount)
    return min(after, maximum)
```

### 課題7 `growth.py`

`// 5` で、経験値に5が何回入るかを数えます。例えば経験値が9なら5は1回入るので、レベルは2です。

```python
def level_for(exp):
    gains = max(0, exp) // 5
    return 1 + gains
```

### 課題8 `enemy.py`

受け取った名前とHPを、今作っている敵の `self.name` と `self.hp` に入れます。

```python
class Enemy:
    def __init__(self, name, hp):
        self.name = name
        self.hp = hp
```

### 課題9 `player.py`

名前、HP、攻撃力を、今作っている主人公に覚えさせます。

```python
class Player:
    def __init__(self, name, hp, attack):
        self.name = name
        self.hp = hp
        self.attack = attack
```

### 課題10 `item.py`

道具を1個作るたびに、受け取った名前と回復量をその道具に覚えさせます。

```python
class Item:
    def __init__(self, name, recovery):
        self.name = name
        self.recovery = recovery
```

### 課題11 `spell.py`

受け取った名前、威力、消費MPを、作った魔法に覚えさせます。

```python
class Spell:
    def __init__(self, name, power, cost):
        self.name = name
        self.power = power
        self.cost = cost
```

### 課題12 `npc.py`

案内役に、受け取った名前とセリフを覚えさせます。

```python
class NPC:
    def __init__(self, name, line):
        self.name = name
        self.line = line
```

### 課題13 `quest.py`

作った依頼に、受け取った名前と討伐する敵を覚えさせます。

```python
class Quest:
    def __init__(self, title, target):
        self.title = title
        self.target = target
```

### 課題14 `spell_damage.py`

課題2の `combat.py` から `damage()` を読み込みます。残りHPの計算はその関数に任せます。

```python
from combat import damage

def spell_damage(hp, power):
    return damage(hp, power)
```

### 課題15 `savegame.py`

```python
def pack_save(hero, enemy, herbs, mp, hints):
    return {"hero": hero, "enemy": enemy, "herbs": herbs, "mp": mp, "hints": hints}
```

## 残りHPが50%になったときのボスの試練

各章の最初の問題は残り75%、最後の問題は残り25%で出題する。以下は2問目の解答例。

### 封印書庫

```python
print(int("17") + 3)
```

### 氷の回廊

```python
if -2 < 0:
    print("凍る")
```

### こだまの森

```python
for n in range(3, 7):
    print(n * 2)
```

### 魔法の工房

```python
parts = [4, 7, 9]
print(parts[1] * 3)
```

### 風鳴りの塔

```python
def wind(n):
    return n + 6
print(wind(9))
```

### 星灯りの庭

```python
class Bird:
    def call(self):
        return 8
print(Bird().call() * 2)
```

### 反響の書院

```python
import math
import spell_math
print(spell_math.double(math.isqrt(64)))
```

### 記憶の水晶庫

```python
import spell_math
print(spell_math.double(int("6")))
```

### 王都への街道

```python
for n in [2, 5, 8]:
    if n >= 5:
        print(n)
```

### 魔王の城

```python
def seal(text):
    return int(text) * 3
print(seal("7"))
```
