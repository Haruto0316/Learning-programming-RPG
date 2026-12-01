"""書き出した小規模RPGの進行。制作モードのプレビューからも使う。"""

HERO_HP = 20
ENEMY_HP = 12


def advance(hero, enemy, guarding, damage, battle_result):
    if not guarding:
        enemy = damage(enemy, 6)
    if battle_result(hero, enemy) == "ongoing":
        hero = damage(hero, 2 if guarding else 4)
    return hero, enemy, battle_result(hero, enemy)


def play(title, damage, battle_result, experience):
    print(title())
    print("森でスライムが現れた！")
    hero, enemy = HERO_HP, ENEMY_HP
    state = "ongoing"
    while state == "ongoing":
        print(f"あなた HP {hero} / スライム HP {enemy}")
        try:
            command = input("1 攻撃 ／ 2 防御 ／ 0 終了 > ").strip()
        except (EOFError, KeyboardInterrupt):
            return
        if command == "0":
            return
        if command not in ("1", "2"):
            print("1、2、0のいずれかを入力してください。")
            continue
        hero, enemy, state = advance(hero, enemy, command == "2", damage, battle_result)
    if state == "victory":
        print(f"経験値 +{experience(0, 1)}")
        print("スライムを倒した。冒険クリア！")
    else:
        print("力尽きた。ゲームオーバー。")
