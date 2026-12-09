"""書き出した小規模RPGの進行。制作モードのプレビューからも使う。"""

import json
from pathlib import Path
from tempfile import NamedTemporaryFile

HERO_NAME = "あなた"
HERO_HP = 20
HERO_ATTACK = 6
HERO_MP = 5
FIRE_SPELL = ("火花", 8, 3)
ENEMY_NAME = "スライム"
ENEMY_HP = 12
HERB_NAME = "薬草"
HERB_HEALING = 8
GUIDE = ("案内役リネ", "森の魔物を倒してね。")
FOREST_QUEST = ("森の見回り", ENEMY_NAME)
SAVE_FIELDS = ("hero", "enemy", "herbs", "mp", "hints")
SAVE_LIMIT = 1024


def decode_save(text, maximum_hp, initial_enemy, initial_herbs, *, decode=json.loads):
    data = decode(text)
    if type(data) is not dict or data.keys() != set(SAVE_FIELDS):
        raise ValueError("セーブデータの形式が違います。")
    values = tuple(data[name] for name in SAVE_FIELDS)
    bounds = ((1, maximum_hp), (1, initial_enemy), (0, initial_herbs), (0, HERO_MP), (0, 1))
    if any(type(value) is not int or not low <= value <= high for value, (low, high) in zip(values, bounds, strict=True)):
        raise ValueError("セーブデータの値が範囲外です。")
    return values


def write_save(path, data, *, encode=json.dumps):
    text = encode(data)
    if len(text.encode("utf-8")) > SAVE_LIMIT:
        raise ValueError("セーブデータが大きすぎます。")
    temporary = None
    try:
        with NamedTemporaryFile(dir=path.parent, mode="w", encoding="utf-8", delete=False) as stream:
            temporary = Path(stream.name)
            stream.write(text)
        temporary.replace(path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def read_save(path, maximum_hp, initial_enemy, initial_herbs, *, decode=json.loads):
    with path.open("rb") as stream:
        data = stream.read(SAVE_LIMIT + 1)
    if len(data) > SAVE_LIMIT:
        raise ValueError("セーブデータが大きすぎます。")
    return decode_save(data.decode("utf-8"), maximum_hp, initial_enemy, initial_herbs, decode=decode)


def advance(hero, enemy, guarding, damage, battle_result, *, attack=HERO_ATTACK, enemy_damage=None):
    if not guarding:
        calculate = damage if enemy_damage is None else enemy_damage
        enemy = calculate(enemy, attack)
    if battle_result(hero, enemy) == "ongoing":
        hero = damage(hero, 2 if guarding else 4)
    return hero, enemy, battle_result(hero, enemy)


def use_herb(hero, herbs, heal, *, amount=HERB_HEALING, maximum_hp=HERO_HP):
    if herbs <= 0:
        return hero, herbs
    return heal(hero, amount, maximum_hp), herbs - 1


def cast_spell(hero, enemy, mp, spell, damage, battle_result, *, spell_damage):
    _, power, cost = spell
    if mp < cost:
        return None
    hero, enemy, state = advance(hero, enemy, False, damage, battle_result, attack=power, enemy_damage=spell_damage)
    return hero, enemy, state, mp - cost


def quest_intro(npc, quest):
    name, line = npc
    title, target = quest
    return f"{name}「{line}」", f"依頼「{title}」を受けた。{target}を倒そう。"


def victory_lines(experience, level_for, enemy_name, quest):
    previous_exp = 0
    new_exp = experience(previous_exp, 1)
    previous_level, new_level = level_for(previous_exp), level_for(new_exp)
    growth = (f"レベルアップ！ Lv.{previous_level} → Lv.{new_level}" if new_level > previous_level
              else f"現在のレベル Lv.{new_level}")
    title, target = quest
    lines = (f"経験値 +{new_exp - previous_exp}", growth)
    if enemy_name == target:
        lines += (f"依頼達成「{title}」",)
    return (*lines, f"{enemy_name}を倒した。冒険クリア！")


def play(title, damage, battle_result, experience, item_count, heal, level_for,
         make_enemy, make_player, make_item, make_spell, make_npc, make_quest, *, spell_damage, pack_save,
         encode_save=json.dumps, load_saved=json.loads):
    print(title())
    quest = make_quest(*FOREST_QUEST)
    for line in quest_intro(make_npc(*GUIDE), quest):
        print(line)
    enemy_name, enemy = make_enemy(ENEMY_NAME, ENEMY_HP)
    print(f"森で{enemy_name}が現れた！")
    hero_name, hero, attack = make_player(HERO_NAME, HERO_HP, HERO_ATTACK)
    maximum_hp = hero
    herb_name, amount = make_item(HERB_NAME, HERB_HEALING)
    herbs = item_count("herb")
    initial_enemy, initial_herbs = enemy, herbs
    state = "ongoing"
    mp = HERO_MP
    hints = 1
    save_path = Path("save.json")
    spell = make_spell(*FIRE_SPELL)
    spell_name, _, cost = spell
    while state == "ongoing":
        print(f"{hero_name} HP {hero} / {enemy_name} HP {enemy} / {herb_name} {herbs}個 / MP {mp}")
        if hints:
            print("案内  5 セーブ ／ 6 ロードで戦闘の途中から再開できます。")
        try:
            command = input(f"1 攻撃 ／ 2 防御 ／ 3 {herb_name} ／ 4 {spell_name}（MP {cost}）\n"
                            "5 セーブ ／ 6 ロード ／ 7 案内切り替え ／ 0 終了 > ").strip()
        except (EOFError, KeyboardInterrupt):
            return
        if command == "0":
            return
        if command == "5":
            try:
                write_save(save_path, pack_save(hero, enemy, herbs, mp, hints), encode=encode_save)
            except (OSError, ValueError):
                print("セーブできませんでした。")
            else:
                print("セーブしました。")
            continue
        if command == "6":
            try:
                hero, enemy, herbs, mp, hints = read_save(save_path, maximum_hp, initial_enemy, initial_herbs, decode=load_saved)
            except FileNotFoundError:
                print("セーブデータがありません。")
            except (OSError, ValueError, RecursionError):
                print("セーブデータを読めません。現在の状態で続けます。")
            else:
                print("ロードしました。")
            continue
        if command == "7":
            hints = 1 - hints
            print("案内を表示します。" if hints else "案内を非表示にします。")
            continue
        if command == "3" and herbs:
            before = hero
            hero, herbs = use_herb(hero, herbs, heal, amount=amount, maximum_hp=maximum_hp)
            print(f"{herb_name}を1個使った。HPが{hero - before}回復した。")
            continue
        if command == "3":
            print(f"{herb_name}がありません。")
            continue
        if command == "4":
            result = cast_spell(hero, enemy, mp, spell, damage, battle_result, spell_damage=spell_damage)
            if result is None:
                print("MPが足りません。")
            else:
                hero, enemy, state, mp = result
                print(f"{spell_name}を使った。消費MP {cost} / 残りMP {mp}")
            continue
        if command not in ("1", "2"):
            print("0から7までのいずれかを入力してください。")
            continue
        hero, enemy, state = advance(hero, enemy, command == "2", damage, battle_result, attack=attack)
    if state == "victory":
        for line in victory_lines(experience, level_for, enemy_name, quest):
            print(line)
    else:
        print("力尽きた。ゲームオーバー。")
