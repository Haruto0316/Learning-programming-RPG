"""書き出した小規模RPGの進行。制作モードのプレビューからも使う。"""

HERO_HP = 20
ENEMY_HP = 12


def advance(hero, enemy, guarding, damage, battle_result):
    if not guarding:
        enemy = damage(enemy, 6)
    if battle_result(hero, enemy) == "ongoing":
        hero = damage(hero, 2 if guarding else 4)
    return hero, enemy, battle_result(hero, enemy)


def play(title, damage, battle_result, experience, item_count):
    print(title())
    print("森でスライムが現れた！")
    hero, enemy = HERO_HP, ENEMY_HP
    herbs = item_count("herb")
    state = "ongoing"
    while state == "ongoing":
        print(f"あなた HP {hero} / スライム HP {enemy} / 薬草 {herbs}個")
        try:
            command = input("1 攻撃 ／ 2 防御 ／ 3 薬草 ／ 0 終了 > ").strip()
        except (EOFError, KeyboardInterrupt):
            return
        if command == "0":
            return
        if command == "3" and herbs:
            hero = min(HERO_HP, hero + 8)
            herbs -= 1
            print("薬草を1個使った。")
            continue
        if command == "3":
            print("薬草がありません。")
            continue
        if command not in ("1", "2"):
            print("1、2、3、0のいずれかを入力してください。")
            continue
        hero, enemy, state = advance(hero, enemy, command == "2", damage, battle_result)
    if state == "victory":
        print(f"経験値 +{experience(0, 1)}")
        print("スライムを倒した。冒険クリア！")
    else:
        print("力尽きた。ゲームオーバー。")
