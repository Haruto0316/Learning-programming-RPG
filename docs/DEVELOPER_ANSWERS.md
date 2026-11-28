# 開発者用の模範解答

現在遊べる課題の動作確認に使う解答例です。同じ結果になる別の書き方も使えます。

## 魔導書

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

- 練習1は **2番** の `enemy.element == "ice"`。同じかどうかは `==` で調べます。
- 練習2は **2番** の「else の下」。

実践では相手に応じて、威力16の火か風を使います。

```python
if enemy.element == "ice":
    cast("fire", 16)
else:
    cast("wind", 16)
```

復習では威力を12にします。

```python
if enemy.element == "ice":
    cast("fire", 12)
else:
    cast("wind", 12)
```

## RPG制作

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
