"""書き出した小規模RPGの進行。制作モードのプレビューからも使う。"""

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
         make_enemy, make_player, make_item, make_spell, make_npc, make_quest, *, spell_damage):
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
    state = "ongoing"
    mp = HERO_MP
    spell = make_spell(*FIRE_SPELL)
    spell_name, _, cost = spell
    while state == "ongoing":
        print(f"{hero_name} HP {hero} / {enemy_name} HP {enemy} / {herb_name} {herbs}個 / MP {mp}")
        try:
            command = input(f"1 攻撃 ／ 2 防御 ／ 3 {herb_name} ／ 4 {spell_name}（MP {cost}） ／ 0 終了 > ").strip()
        except (EOFError, KeyboardInterrupt):
            return
        if command == "0":
            return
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
            print("1、2、3、4、0のいずれかを入力してください。")
            continue
        hero, enemy, state = advance(hero, enemy, command == "2", damage, battle_result, attack=attack)
    if state == "victory":
        for line in victory_lines(experience, level_for, enemy_name, quest):
            print(line)
    else:
        print("力尽きた。ゲームオーバー。")
