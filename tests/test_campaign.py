from collections import deque
import json
import pygame
import pytest

from core.adventure import Adventure
from core.game import CHAPTER_AREAS, MAX_HP, MAX_MP, Action, Battle, Scene
from core.skills import SKILLS
from interpreter.evaluator import evaluate
from interpreter.quest_worker import QuestEvaluator, judge_quest
from learning.battle_trials import BOSS_TRIALS, TRIALS
from learning.lessons import COMPLETED_STEP, EXAM_STEP
from learning.problem_references import PRACTICES
from learning.side_quests import QUEST_TOWNS, QUESTS
from magic.spells import COUNTER, ELEMENTS, damage_factor, fire
from persistence.storage import Storage, StorageError
from test_builder import assert_export_runs, complete_and_export_project
from ui.app import App
from ui.battle_lesson import Page
from ui.opening import STORY, TUTORIAL_STEP_MS
from ui.view import BATTLE_TRIAL_CODE_AREA, CODE_X, DIALOGUE_BOX, LOGICAL_SIZE, QUEST_CODE_AREA
from world.map_data import Enemy

FOX = "class Fox:\n    def __init__(self, power):\n        self.power = power"
BIRD = 'class Bird:\n    def call(self):\n        return "{}"'
BRANCH_SOURCE = 'if enemy.element == "water":\n    cast("wind", 16)\nelse:\n    cast("water", 16)'
ANSWERS = {
    "print": 'print("ひかり")',
    "cast": 'cast("fire", 14)',
    "variable": 'number = 7\nprint(number)',
    "multiply": 'print(6 * 2)',
    "int": 'print(int("12") + 3)',
    "float": 'print(float("1.5") + 2)',
    "str": 'print("HP " + str(8))',
    "if": 'if 3 < 5:\n    print("通る")',
    "elif": 'if 2 == 1:\n    print("一番")\nelif 2 == 2:\n    print("二番")',
    "else": 'if 3 == 1:\n    print("最初")\nelse:\n    print("残り")',
    "equal": 'print(4 == 4)',
    "and": 'print(3 > 1 and 5 > 2)',
    "enemy.element": 'print(enemy.element)',
    "for": 'for i in range(3):\n    print("こだま")',
    "range": "for i in range(2, 5):\n    print(i)",
    "while": "n = 1\nwhile n <= 3:\n    print(n)\n    n = n + 1",
    "break": "for i in range(5):\n    if i == 2:\n        break\n    print(i)",
    "continue": "for i in range(4):\n    if i == 1:\n        continue\n    print(i)",
    "list": 'print(["赤", "青", "緑"][2])',
    "dict": 'print({"mana": 24}["mana"])',
    "tuple": "print((11, 22)[1])",
    "set": "print(8 in {3, 6})",
    "append": 'items = []\nitems.append("かぎ")\nprint(items[0])',
    "in": 'print("金" in ["木", "金"])',
    "function": 'def voice():\n    print("風よ")\nvoice()',
    "argument": "def show(n):\n    print(n)\nshow(21)",
    "return": "def double(n):\n    return n * 2\nprint(double(13))",
    "scope": "wind = 9\ndef show():\n    wind = 4\n    print(wind)\nshow()\nprint(wind)",
    "default": "def bell(n=6):\n    print(n)\nbell()",
    "reuse": "def show(n):\n    print(n)\nshow(2)\nshow(5)",
    "constructor": 'class Bird:\n    def __init__(self):\n        print("誕生")\nBird()',
    "field_read": FOX + "\nprint(Fox(12).power)",
    "method": BIRD.format("羽音") + "\nprint(Bird().call())",
    "instances": FOX + "\nfox1 = Fox(3)\nfox2 = Fox(16)\nprint(fox1.power)\nprint(fox2.power)",
    "inheritance": BIRD.format("星") + "\nclass StarBird(Bird):\n    pass\nprint(StarBird().call())",
    "spell_math.double": "import spell_math\nprint(spell_math.double(9))",
    "from_import": "from spell_math import boost\nprint(boost(8, 5))",
    "import_alias": "import spell_math as sm\nprint(sm.double(7))",
    "math.isqrt": "import math\nprint(math.isqrt(81))",
    "except.ValueError": 'try:\n    power = int("火")\nexcept ValueError:\n    power = 12\nprint(power)',
    "assert": 'import spell_math\nassert spell_math.double(6) == 12\nprint("テストOK")',
    "record.read": 'import record\nrecord.write("青い水晶")\nprint(record.read())',
}
BOSS_OPENERS = {
    "ward-village": 'print("門")\nprint("ひらけ")',
    "archive": 'print(float("2.5") * 2)',
    "frost": 'if enemy.element == "water" or enemy.element == "fire":\n    print("準備")',
    "loop-grove": "n = 7\nwhile n >= 5:\n    print(n)\n    n = n - 1",
    "spell-vault": 'print({"shield": 31}["shield"] + 5)',
    "wind-tower": "def add(base, bonus=4):\n    return base + bonus\nprint(add(8))\nprint(add(8, 1))",
    "familiar-garden": BIRD.format("風") + '\nclass StormBird(Bird):\n    def call(self):\n        return "嵐"'
                       '\nprint(Bird().call())\nprint(StormBird().call())',
    "echo-library": "import spell_math as sm\nimport math\nprint(sm.boost(20, math.isqrt(9)))",
    "memory-vault": 'stock = {"shards": 4}\nif stock["shards"] >= 3:\n    print("起動")',
    "citadel-road": 'status = {"guards": "3"}\nprint(int(status["guards"]) * 4)',
    "demon-castle": "import spell_math\nfor i in range(4):\n    if i % 2 != 0:\n        print(spell_math.double(i))",
}
MIDDLES = {
    "archive": 'print(int("17") + 3)',
    "frost": 'if -2 < 0:\n    print("凍る")',
    "loop-grove": "for n in range(3, 7):\n    print(n * 2)",
    "spell-vault": "parts = [4, 7, 9]\nprint(parts[1] * 3)",
    "wind-tower": "def wind(n):\n    return n + 6\nprint(wind(9))",
    "familiar-garden": "class Bird:\n    def call(self):\n        return 8\nprint(Bird().call() * 2)",
    "echo-library": "import math\nimport spell_math\nprint(spell_math.double(math.isqrt(64)))",
    "memory-vault": 'import spell_math\nprint(spell_math.double(int("6")))',
    "citadel-road": "for n in [2, 5, 8]:\n    if n >= 5:\n        print(n)",
    "demon-castle": 'def seal(text):\n    return int(text) * 3\nprint(seal("7"))',
}
FINALS = {
    "ward-village": 'print("火")\ncast("fire", 14)',
    "archive": 'power = int("9") * 2\nprint(power)\ncast("fire", power)',
    "frost": 'if 3 < 5 and 5 < 7:\n    cast("fire", 16)',
    "loop-grove": 'for i in range(1, 5):\n    if i == 2:\n        continue\n    cast("fire", 12)',
    "spell-vault": 'spells = ["fire", "water"]\nfor i in range(2):\n    cast(spells[i], 10, i + 1)',
    "wind-tower": 'def power(base, bonus=5):\n    return base + bonus\ncast("fire", power(15))',
    "familiar-garden": 'class Fox:\n    def strike(self):\n        return 22\ncast("wind", Fox().strike())',
    "echo-library": 'import math\nimport spell_math\ncast("water", math.isqrt(81) + spell_math.double(4))',
    "memory-vault": 'import spell_math\nclass Crystal:\n    def power(self):\n        return spell_math.boost(14, 8)\ncast("water", Crystal().power())',
    "citadel-road": 'def power(base):\n    return base + 5\namount = power(10)\nif amount == 15:\n    cast("wind", amount)',
    "demon-castle": 'import spell_math\nspells = {"fire": 13}\npower = spell_math.boost(spells["fire"], 9)\nif power >= 20:\n    cast("fire", power)',
}
COMBINATION_ANSWERS = {
    "combo_text": 'hp = int("7") + 5\nprint("HP " + str(hp))',
    "combo_list": "values = [2, 6, 4]\nfor i in range(3):\n    if values[i] < 5:\n        print(values[i])",
    "combo_function": "import spell_math\ndef power(base):\n    return spell_math.double(base) + 1\nprint(power(3))\nprint(power(5))",
    "combo_error": 'import spell_math\ntry:\n    value = int("未定")\nexcept ValueError:\n    value = 3\nprint(spell_math.double(value))',
    "road_stock": 'stock = {"stone": "6"}\nprint(int(stock["stone"]) * 2)',
    "road_total": "values = [2, 3, 4]\ntotal = 0\nfor i in range(3):\n    if values[i] >= 3:\n        total = total + values[i]\nprint(total)",
    "road_report": 'def show(amount):\n    return "残り " + str(amount)\nprint(show(6))\nprint(show(2))',
    "castle_check": 'try:\n    power = int("欠け")\nexcept ValueError:\n    power = 4\nassert power == 4\nprint("準備")',
    "castle_formula": "class Fox:\n    def __init__(self, power):\n        self.power = power\n    def strike(self):\n        return self.power * 2\nprint(Fox(7).strike())",
    "castle_relay": 'import math\nprint("鍵" + str(math.isqrt(49)))',
}
MOVES = ((pygame.K_UP, (0, -1)), (pygame.K_DOWN, (0, 1)),
         (pygame.K_LEFT, (-1, 0)), (pygame.K_RIGHT, (1, 0)))


@pytest.fixture
def app(monkeypatch, tmp_path):
    monkeypatch.setenv("SDL_VIDEODRIVER", "dummy")
    monkeypatch.setenv("SDL_AUDIODRIVER", "dummy")
    game_app = App(Storage(tmp_path))
    try:
        game_app.game.new_game()
        yield game_app
    finally:
        pygame.quit()


def walk_to(app, target):
    """マップの通行判定と実際の移動処理を使い、目的のマスへ進む。"""
    game = app.game
    area = game.world
    pending = deque([(game.player.position, ())])
    seen = {game.player.position}
    hazards = {link.position for link in area.exits} | {area.encounter, game.study_position}
    hazards.update(guardian.position for guardian in game.remaining_guardians)
    while pending:
        (x, y), path = pending.popleft()
        if (x, y) == target:
            for key in path:
                app.move(key)
            return
        for key, (dx, dy) in MOVES:
            point = (x + dx, y + dy)
            if point not in seen and area.walkable(point) and (point == target or point not in hazards):
                seen.add(point)
                pending.append((point, (*path, key)))
    pytest.fail(f"{area.id} 内の {target} に到達できません。")


def cast(app, source):
    game = app.game
    result = evaluate(source, game.learning.level, game.battle.element, game.unlocked_elements, game.battle.analyzed)
    assert result.error is None and result.spell is not None
    cost = game.spell_cost(result.spells, result.function_count, efficient=result.efficient_cast) + result.analysis_cost
    if game.player.mp < cost:
        assert game.act(Action.GUARD)
    else:
        assert game.act(result.spells, function_count=result.function_count, analysis_cost=result.analysis_cost,
                        efficient=result.efficient_cast)
        game.learning.apply_spell(result.spell_level)


def clear(app, source, attempts):
    if app.game.scene == Scene.BOSS_OFFER:
        app.key(pygame.K_RETURN)
    for _ in range(attempts):
        solve_trials(app)
        cast(app, source)
        if app.game.scene == Scene.RESULT:
            break
    assert app.game.scene == Scene.RESULT and app.game.result_won
    app.view.draw(app)
    app.key(pygame.K_RETURN)
    assert app.game.scene == Scene.FIELD
    app.frame(0)


def solve_trials(app):
    game = app.game
    battle = game.battle
    if battle.at_gate:
        index = battle.trial_index
        source = (BOSS_OPENERS, MIDDLES, FINALS)[index][game.world.id]
        if battle.trial.skill == "enemy.element":
            source = "print(enemy)\n" + source
        hp, mp, turn = game.player.hp, game.player.mp, battle.turn
        app.editor.start()
        app.editor.code.seek(0)
        app.editor.code.seek(len(app.editor.code.text), selecting=True)
        app.editor.insert(source)
        app.editor.shortcut(pygame.K_F5, game)
        app.editor.close()
        assert battle.trial_index == index + 1, (app.editor.error, app.editor.message, source)
        assert not battle.trial and (game.player.hp, game.player.mp, battle.turn) == (hp, mp, turn)
        return
    while battle.trial:
        guardian_trial = battle.guardian_id.partition(":")[2]
        if guardian_trial in COMBINATION_ANSWERS:
            source = COMBINATION_ANSWERS[guardian_trial]
        elif guardian_trial == "module_debug":
            broken = "\n".join(battle.trial.guide)
            result = evaluate(broken, game.learning.level)
            assert result.output == "10\n7\n" and not battle.trial.accepts(result, battle.element)
            source = broken.replace("base - 3", "base + 3")
        else:
            source = ANSWERS[battle.trial.skill]
        if battle.trial.skill == "enemy.element" and not battle.analyzed:
            index = battle.trial_index
            app.editor.start()
            app.editor.code.seek(len(app.editor.code.text))
            app.editor.code.anchor = 0
            app.editor.insert("print(enemy)\n" + source)
            app.editor.shortcut(pygame.K_F5, game)
            app.editor.close()
            assert battle.analyzed and battle.trial_index == index + 1
            continue
        result = evaluate(source, game.learning.level, battle.element, game.unlocked_elements, battle.analyzed)
        assert game.answer_trial(result), battle.trial.prompt


def clear_guardians(app):
    game = app.game
    for guardian in game.remaining_guardians:
        walk_to(app, game.world.campfires[0])
        assert game.rest_at_campfire()
        walk_to(app, guardian.position)
        if game.scene == Scene.BATTLE_LESSON:
            lesson = app.battle_lesson
            assert lesson.page == Page.SAMPLE
            app.key(pygame.K_F5)
            for question in lesson.lesson.questions:
                lesson.choice = question.answer
                app.key(pygame.K_RETURN)
            assert lesson.page == Page.CODE
            solutions = {
                "intro": 'print("fire")',
                "power": 'power = 9 * 2\ncast("fire", power)',
                "branch": BRANCH_SOURCE,
                "loops": 'for i in range(3):\n    cast("fire", 10)',
                "collections": 'power = {"wind": 17}\nprint(power["wind"])',
                "functions": 'def power(base, bonus=3):\n    return base + bonus\nprint(power(8))',
                "classes": FOX + "\nfox = Fox(9)\nprint(fox.power)",
                "modules": "from spell_math import boost\nprint(boost(11, 6))",
                "combinations": 'import spell_math\nprint(spell_math.double(int("9")))',
                "coordination": 'def supply(amount):\n    if amount < 4:\n        return "追加"\n    return "十分"\nstock = {"small": 2, "large": 4}\nprint(supply(stock["small"]))\nprint(supply(stock["large"]))',
                "creation": 'def read_power(text):\n    try:\n        return int(text)\n    except ValueError:\n        return 1\nprint(read_power("9"))\nprint(read_power("欠け"))',
            }
            lesson.editor.insert(solutions[lesson.lesson.id])
            app.editor_key(pygame.K_F5, 0)
            assert lesson.page == Page.SUCCESS
            app.key(pygame.K_RETURN)
            assert game.scene == Scene.BATTLE
        assert game.battle.guardian_id == f"{game.world.id}:{guardian.trial}"
        element = COUNTER[guardian.enemy.element]
        assert element in game.unlocked_elements
        clear(app, f'cast("{element}", 14)', 1)
        assert game.result_unlocks == ()
    assert not game.remaining_guardians and "結界が破れた" in game.result
    walk_to(app, game.world.campfires[0])
    assert game.rest_at_campfire()


def test_dialogue_wraps_inside_the_box_and_click_and_enter_turn_pages(app, monkeypatch):
    game = app.game
    walk_to(app, (7, 9))
    app.key(pygame.K_e)
    message = ("魔導書を持って、東の結界へ行ってみよう。" * 9
               + "\n結界を見つけてね。\n入り口で待っているわ。\n無事に帰ってきてね。")
    game.dialogue = (message, "セリフの最後")
    pages = app.view.dialogue_pages(message)
    assert len(pages) > 1
    assert "".join(line for page in pages for line in page) == message.replace("\n", "")

    lines = []
    draw_text = app.view.text

    def record(value, x, y, size=24, color="#eaf1e1"):
        if value in pages[0]:
            lines.append(app.view.label(value, size, color).get_rect(topleft=(x, y)))
        draw_text(value, x, y, size, color)

    monkeypatch.setattr(app.view, "text", record)
    app.view.draw(app)
    assert len(lines) == len(pages[0])
    assert all(DIALOGUE_BOX.contains(line) and line.bottom <= 608 for line in lines)
    click_key(app, pygame.K_RETURN)
    assert game.dialogue_index == 0 and app.dialogue_page == 1
    for _ in pages[1:]:
        app.key(pygame.K_RETURN)
    assert game.dialogue_index == 1 and app.dialogue_page == 0


def test_shield_question_is_above_the_editor_and_shifted_code_accepts_pointer(app, monkeypatch):
    game = app.game
    game.prepare_developer_stage("archive")
    walk_to(app, game.remaining_guardians[0].position)
    trials = (*TRIALS.values(), *(trial for group in BOSS_TRIALS.values() for trial in group))
    assert all(1 <= len(group) <= 4 for group in BOSS_TRIALS.values())
    prompts = [trial.prompt for trial in trials]
    for lesson in app.battle_lesson.lessons:
        prompts.extend(question.prompt for question in lesson.questions)
        prompts.append(lesson.exam.prompt)
    assert len(set(prompts)) == len(prompts)
    assert all(len(app.view.wrapped_lines(trial.prompt, 1020, 20)) <= 2 for trial in trials)
    prompt = game.battle.trial.prompt
    text_positions = []
    draw_text = app.view.text

    def record(value, x, y, size=24, color="#eaf1e1"):
        if value == prompt:
            text_positions.append(y)
        draw_text(value, x, y, size, color)

    monkeypatch.setattr(app.view, "text", record)
    app.view.draw(app)
    app.editor.start()
    app.editor.insert("# memo")
    app.frame(0)
    assert len(text_positions) == 2 and all(y < 132 for y in text_positions)
    app.editor_pointer(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=(
        app.viewport().left + CODE_X * app.viewport().width // LOGICAL_SIZE[0],
        app.viewport().top + (BATTLE_TRIAL_CODE_AREA.top + 16) * app.viewport().height // LOGICAL_SIZE[1],
    )))
    assert app.editor.code.caret == 0 and app.editor.dragging


def test_guardian_and_boss_use_the_battle_editor_and_keep_guardian_progress(app):
    game = app.game
    game.prepare_developer_stage("archive")
    first, *others = game.remaining_guardians
    walk_to(app, first.position)
    assert game.scene == Scene.BATTLE
    assert not game.act(Action.ATTACK)
    app.editor.start()
    app.editor.insert('print("fire")')
    app.editor.shortcut(pygame.K_F5, game)
    assert app.editor.output == "fire\n" and game.battle.trial_index == 0
    assert app.editor.code.text == 'print("fire")'
    assert (game.battle.enemy_hp, game.battle.turn, game.player.mp) == (15, 1, MAX_MP)
    app.view.draw(app)
    app.editor.code.anchor = 0
    app.editor.insert(ANSWERS["variable"])
    app.editor.shortcut(pygame.K_F6, game)
    app.editor.shortcut(pygame.K_F5, game)
    assert game.battle.trial is None and game.battle.ward and game.player.mp == MAX_MP
    assert not app.editor.code.text and app.editor.output == "7\n"
    assert app.storage.load_spells()[0][0].source == ANSWERS["variable"]
    assert game.act(Action.ATTACK)
    assert game.player.hp == MAX_HP and not game.battle.ward
    clear(app, ANSWERS["cast"], 1)
    app.storage.load(game, automatic=True)
    assert game.remaining_guardians == tuple(others)
    walk_to(app, game.world.encounter)
    assert game.scene == Scene.FIELD and f"残り{len(others)}体" in app.notice
    clear_guardians(app)
    walk_to(app, game.world.encounter)
    assert game.scene == Scene.BOSS_OFFER and game.battle.trial is None
    app.key(pygame.K_RETURN)
    app.key(pygame.K_RETURN)
    attack = 'cast("wind", 14)'
    app.editor.insert(attack)
    for index, source in enumerate((BOSS_OPENERS["archive"], MIDDLES["archive"], FINALS["archive"])):
        app.editor_key(pygame.K_F5, 0)
        assert game.battle.enemy_hp == 36 - index * 12
        assert game.battle.at_gate and not app.editor.code.text
        app.editor.insert(source)
        app.editor_key(pygame.K_F5, 0)
        assert game.battle.trial_index == index + 1 and not game.battle.trial
        assert app.editor.code.text == attack
    assert game.player.hp == MAX_HP
    app.editor_key(pygame.K_F5, 0)
    assert game.scene == Scene.RESULT and not game.battle.bonus


def reach_boss(app, area="archive"):
    game = app.game
    game.prepare_developer_stage(area)
    for i, topic in enumerate(game.learning.topics.values()):
        if i < game.world.enemy.lesson:
            topic.step = COMPLETED_STEP
    game.adventure.guardians_defeated.update(f"{area}:{g.trial}" for g in game.world.guardians)
    walk_to(app, game.world.encounter)
    assert game.scene == Scene.BOSS_OFFER and game.battle.enemy.greeting
    assert not game.battle.trial and not game.act(fire(30))
    app.frame(0)


def test_limited_trial_hint_pause_penalty_and_equipment(app):
    game = app.game
    reach_boss(app)
    app.key(pygame.K_ESCAPE)
    assert game.scene == Scene.FIELD and game.player.position != game.world.encounter
    walk_to(app, game.world.encounter)
    app.frame(0)
    app.click(next(entry.rect.center for entry in app.view.click_targets if entry.index == 1))
    battle = game.battle
    assert battle.limited and game.scene == Scene.BATTLE
    app.key(pygame.K_RETURN)
    app.editor.insert('cast("wind", 14)')
    app.editor_key(pygame.K_F5, 0)
    assert battle.at_gate and battle.enemy_hp == 36
    app.editor_key(pygame.K_F1, 0)
    assert not battle.show_hint
    app.editor.insert("print(enemy)")
    app.editor_key(pygame.K_F5, 0)
    assert battle.analyzed and battle.mistakes == 0
    app.editor.code.anchor = 0
    app.editor.insert("print(1)")
    mp = game.player.mp
    for attempt in (1, 2):
        app.editor_key(pygame.K_F5, 0)
        assert battle.mistakes == attempt and not battle.show_hint
        assert not any(game.act(action) for action in (Action.GUARD, Action.HERB, Action.ANALYZE, fire(30)))
        assert (game.player.hp, game.player.mp, battle.turn) == (MAX_HP, mp, 2)
    assert app.confirmation == "trial_hint"
    app.key(pygame.K_ESCAPE)
    assert not battle.show_hint and not app.confirmation
    app.editor_key(pygame.K_F1, 0)
    assert battle.show_hint
    app.editor_key(pygame.K_F5, 0)
    assert not battle.at_gate and not battle.show_hint and battle.mistakes == 0
    assert game.player.hp == MAX_HP - battle.enemy.hit * 2
    assert battle.enemy_hp == 36 and "強攻撃" in app.editor.message
    assert app.editor.code.text == 'cast("wind", 14)'
    app.editor_key(pygame.K_F5, 0)
    assert battle.enemy_hp == 24 and battle.trial_index == 1 and not battle.hint_available
    solve_trials(app)
    clear(app, 'cast("wind", 14)', 2)
    assert game.adventure.boss_gear == {"archive"} and "封印の外套" in battle.bonus
    assert "封印の外套" in game.adventure.equip_gear("armor")
    assert game.adventure.protection == 2
    app.storage.save(game)
    app.storage.load(game)
    assert game.adventure.protection == 2


def test_unlimited_trial_chain_thresholds_and_escape(app):
    game = app.game
    reach_boss(app, "spell-vault")
    app.key(pygame.K_RETURN)
    battle = game.battle
    assert not battle.limited
    assert game.act((fire(30), fire(30), fire(30)))
    assert battle.last_spell_damage == 17 and battle.enemy_hp == 51
    start = game.player.hp, game.player.mp, battle.turn
    for _ in range(8):
        assert not game.answer_trial(evaluate("print(1)", 5))
        assert battle.at_gate and (game.player.hp, game.player.mp, battle.turn) == start
    solve_trials(app)
    game.debug_infinite_mp = True
    for hp in (34, 17):
        assert game.act((fire(30), fire(30)))
        assert battle.enemy_hp == hp and battle.last_spell_damage == 17
        solve_trials(app)
    assert game.act((fire(30), fire(30), fire(30)))
    assert game.scene == Scene.RESULT and game.result_won and not battle.bonus


def test_unlimited_clear_unlocks_one_equipment_rematch_after_load(app):
    game = app.game
    reach_boss(app)
    clear(app, 'cast("wind", 24)', 4)
    assert game.can_rematch and game.player.position != game.world.encounter
    app.autosave()
    app.storage.load(game, automatic=True)
    before = game.adventure.gold, game.adventure.points(True), game.spell_slot_count
    origin = game.player.position

    walk_to(app, game.world.encounter)
    assert game.scene == Scene.BOSS_OFFER and "再挑戦" in app.options(game.scene)[0]
    app.key(pygame.K_ESCAPE)
    assert game.scene == Scene.FIELD and game.player.position == origin
    walk_to(app, game.world.encounter)
    app.key(pygame.K_DOWN)
    app.key(pygame.K_RETURN)
    assert game.scene == Scene.FIELD and game.player.position == game.world.encounter
    walk_to(app, origin)
    walk_to(app, game.world.encounter)
    app.key(pygame.K_RETURN)
    assert game.battle.limited and game.act(Action.FLEE)
    assert game.can_rematch and game.player.position == origin
    walk_to(app, game.world.encounter)
    app.view.draw(app)
    app.click((220, 480))
    assert game.scene == Scene.BATTLE and game.battle.limited
    game.take_damage(MAX_HP)
    app.key(pygame.K_RETURN)
    assert game.can_rematch and game.area_cleared and not game.adventure.boss_gear

    walk_to(app, game.world.encounter)
    app.key(pygame.K_RETURN)
    battle = game.battle
    clear(app, 'cast("wind", 24)', 4)
    assert battle.trial_index == 3 and "封印の外套" in battle.bonus
    assert not game.result_quest and not game.result_unlocks and "再挑戦" in game.result
    app.autosave()
    app.storage.load(game, automatic=True)
    assert before == (game.adventure.gold, game.adventure.points(True), game.spell_slot_count)
    assert game.adventure.boss_gear == {"archive"} and not game.can_rematch
    walk_to(app, origin)
    walk_to(app, game.world.encounter)
    assert game.scene == Scene.FIELD and game.battle is None


def test_each_chapter_has_distinct_boss_art_and_magic_only_attacks(app):
    game = app.game
    portraits = set()
    for area in CHAPTER_AREAS:
        reach_boss(app, area)
        theme = game.world.theme
        art = app.view.boss_sprites[theme]
        portraits.add(pygame.image.tobytes(art, "RGBA"))
        assert theme in app.view.field_bosses and theme in app.view.small_boss_sprites
        app.key(pygame.K_RETURN)
        assert app.battle_actions() == (None, Action.GUARD, Action.FLEE)
        assert not game.act(Action.ATTACK) and game.battle.turn == 1
        if game.battle.companion:
            game.battle.enemy_hp = 0
            assert not game.act(Action.ATTACK)
        game.player.mp = 0
        app.view.draw(app)
        app.click(next(item.rect.center for item in app.view.click_targets if item.index == 1))
        assert game.player.mp == game.guard_mp
        app.key(pygame.K_DOWN)
        app.key(pygame.K_RETURN)
        assert game.scene == Scene.FIELD
    assert len(portraits) == len(CHAPTER_AREAS)


def test_boss_rejects_staff_and_lethal_strike_allows_retry(app):
    game = app.game
    reach_boss(app)
    app.key(pygame.K_DOWN)
    app.key(pygame.K_RETURN)
    battle = game.battle
    game.player.hp = 1
    battle.enemy_hp = battle.gate_hp + 1
    assert len(app.options(Scene.BATTLE)) == 3 and app.options(Scene.BATTLE)[0].startswith("コード")
    assert not game.act(Action.ATTACK) and battle.staff_attacks == 0
    assert battle.enemy_hp == 37 and battle.turn == 1 and game.player.hp == 1
    assert game.act(fire(14)) and battle.at_gate and battle.enemy_hp == 36
    for _ in range(3):
        assert not game.answer_trial(evaluate("print(", 2))
    assert game.scene == Scene.RESULT and game.player.hp == 0 and not game.result_won
    assert not game.adventure.boss_gear
    app.key(pygame.K_RETURN)
    walk_to(app, game.world.encounter)
    assert game.scene == Scene.BOSS_OFFER and game.battle.enemy_hp == game.world.enemy.hp


def test_enemy_analysis_reveals_status_only_on_successful_f5_for_this_battle(app, monkeypatch):
    game = app.game
    game.prepare_developer_stage("frost")
    guardian = game.remaining_guardians[0]
    walk_to(app, guardian.position)
    battle = game.battle
    assert not battle.is_boss
    original_turn = (battle.turn, game.player.hp, game.player.mp, battle.enemy_hp, battle.trial_index)

    texts = []
    draw = app.view.text

    def remember(value, *args, **kwargs):
        texts.append(value)
        return draw(value, *args, **kwargs)

    monkeypatch.setattr(app.view, "text", remember)
    frame = app.view.draw(app)
    art = app.view.battle_sprites[game.world.theme]
    art_box = art.get_rect(midbottom=(792, 388))
    assert frame.get_at(art_box.center) == art.get_at(art.get_rect().center)
    assert "未分析の敵" in texts and battle.enemy.name not in texts
    app.editor.start()
    app.open_matchups()
    texts.clear()
    app.view.draw(app)
    assert any("敵の属性は未分析" in value for value in texts)
    assert f"HP  {battle.enemy.hp} / {battle.enemy.hp}" not in texts
    assert battle.enemy.name not in texts and "属性  水" not in texts
    app.key(pygame.K_ESCAPE)

    app.editor.insert("print(enemy.element)")
    app.editor.shortcut(pygame.K_F5, game)
    assert app.editor.error.kind == "未分析" and not battle.analyzed
    app.editor.code.anchor = 0
    app.editor.insert('print("enemy")')
    app.editor.shortcut(pygame.K_F5, game)
    assert app.editor.output == "enemy\n" and not battle.analyzed
    app.editor.code.anchor = 0
    app.editor.insert("print(enemy)\nprint(1 / 0)")
    app.editor.shortcut(pygame.K_F5, game)
    assert app.editor.error.kind == "ZeroDivisionError" and not battle.analyzed
    app.editor.code.anchor = 0
    app.editor.insert("print(enemy)")
    app.editor.shortcut(pygame.K_F6, game)
    assert not battle.analyzed
    app.editor.shortcut(pygame.K_F5, game)
    assert battle.analyzed and "敵の情報" in app.editor.message
    turn, hp, mp, enemy_hp, trial_index = original_turn
    assert (battle.turn, game.player.mp, battle.enemy_hp, battle.trial_index) == (turn + 1, mp, enemy_hp, trial_index)
    assert game.player.hp == hp - battle.enemy.hit and battle.effects == ("counter",)

    app.open_matchups()
    texts.clear()
    app.view.draw(app)
    assert f"HP  {battle.enemy.hp} / {battle.enemy.hp}" in texts
    assert battle.enemy.name in texts and "現在の敵の属性  " in texts and "水" in texts
    app.key(pygame.K_ESCAPE)
    app.editor.close()
    texts.clear()
    app.view.draw(app)
    assert battle.enemy.name in texts and "属性  " in texts and "水" in texts
    assert game.act(Action.FLEE)
    walk_to(app, guardian.position)
    assert game.battle is not battle and not game.battle.analyzed


def test_tutorial_replay_and_personal_answers_are_read_only(app):
    game = app.game
    game.prepare_developer_stage("frost")
    original = (game.world.id, game.player.position, game.learning.level)
    for lesson in app.battle_lesson.lessons:
        app.open_lesson_preview(lesson)
        app.view.draw(app)
        assert app.preview_result.error is None
        if lesson.id != "branch":
            for _ in range(8):
                app.key(pygame.K_RIGHT)
            step = app.lesson_preview_step()
            assert step.output_lines == len(app.preview_result.output.splitlines())
            assert step.cast == bool(app.preview_result.spells)
        app.key(pygame.K_ESCAPE)
    app.switch(Scene.PAUSE, app.pause_index("tutorials"))
    app.key(pygame.K_RETURN)
    assert app.confirmation == "tutorials"
    assert "branch" not in {lesson.id for lesson in app.review_lessons()}
    app.key(pygame.K_DOWN)
    app.key(pygame.K_DOWN)
    app.key(pygame.K_DOWN)
    assert app.review_index == 2
    app.review_index = 0
    app.key(pygame.K_RETURN)
    assert game.scene == Scene.TUTORIAL
    app.editor_key(pygame.K_F11, 0)
    assert app.confirmation == "code_index"
    app.key(pygame.K_ESCAPE)
    app.editor_key(pygame.K_ESCAPE, 0)
    assert game.scene == Scene.PAUSE
    assert (game.world.id, game.player.position, game.learning.level) == original

    game.learning.topics["branch"].step = COMPLETED_STEP
    assert "branch" not in {lesson.id for lesson in app.review_lessons()}
    app.switch(Scene.FIELD)
    guardian = game.world.guardians[0]
    walk_to(app, guardian.position)
    app.editor.start()
    source = ANSWERS[game.battle.trial.skill]
    app.editor.insert(source)
    app.editor_key(pygame.K_F5, 0)
    assert game.learning.answers[game.battle.guardian_id] == source
    app.editor.insert("# 戦闘の下書き")
    app.editor_key(pygame.K_F3, 0)
    assert app.confirmation == "answers" and app.answer_entries()[0][2] == source
    app.key(pygame.K_ESCAPE)
    assert app.editor.code.text == "# 戦闘の下書き"
    app.editor.close()
    assert "branch" not in {lesson.id for lesson in app.review_lessons()}
    clear(app, 'cast("wind", 24)', 2)
    app.storage.load(game, automatic=True)
    assert app.answer_entries()[0][2] == source
    assert [lesson.id for lesson in app.review_lessons()] == ["intro", "power", "branch"]
    app.switch(Scene.PAUSE, app.pause_index("tutorials"))
    app.key(pygame.K_RETURN)
    app.review_index = 3
    app.key(pygame.K_RETURN)
    assert app.confirmation == "lesson_preview" and app.preview_result.output == "water\n"
    assert app.lesson_preview_step().line == 2
    app.key(pygame.K_2)
    assert app.preview_result.output == "fire\n" and app.lesson_preview_step().line == 4
    app.key(pygame.K_3)
    assert app.preview_result.output == "wind\n" and app.lesson_preview_step().line == 6
    app.key(pygame.K_ESCAPE)
    assert app.confirmation == "tutorials"


def test_cast_with_analysis_shows_and_charges_extra_mp_only_on_success(app):
    game = app.game
    game.learning.topics["intro"].step = COMPLETED_STEP
    game.battle = Battle(enemy_hp=30)
    app.switch(Scene.BATTLE)
    app.editor.start()
    app.editor.insert('print(enemy)\ncast("fire", 14)')
    game.player.mp = 5
    app.editor.run_spell(game)
    assert "消費MP 6" in app.editor.estimate_label(game)
    app.editor.shortcut(pygame.K_F5, game)
    assert "MP不足" in app.editor.message
    assert not game.battle.analyzed and game.battle.turn == 1 and game.player.mp == 5
    assert game.battle.enemy_hp == 30
    game.player.mp = 6
    app.editor.shortcut(pygame.K_F5, game)
    assert game.battle.analyzed and game.battle.turn == 2 and game.player.mp == 0
    assert game.battle.enemy_hp == 12
    game.player.mp = 2
    app.editor.code.anchor = 0
    app.editor.insert('print(enemy)\nprint("確認")')
    app.editor.shortcut(pygame.K_F5, game)
    assert game.battle.turn == 3 and game.player.mp == 0


def test_spell_slot_capacity_follows_cleared_chapters_and_preserves_new_slot(app):
    game = app.game
    assert game.spell_slot_count == 3
    game.prepare_developer_stage("frost")
    assert game.spell_slot_count == 4
    app.switch(Scene.PAUSE, app.pause_index(Scene.CODE_EDITOR))
    app.key(pygame.K_RETURN)
    for _ in range(3):
        app.editor_key(pygame.K_F7, 0)
    assert app.menu_editor.slot == 3
    source = 'cast("wind", 12)'
    app.menu_editor.insert(source)
    app.editor_key(pygame.K_F6, 0)
    app.key(pygame.K_RETURN)
    assert app.storage.load_spells()[3][0].source == source
    app.editor_key(pygame.K_F7, 0)
    assert app.menu_editor.slot == 0
    app.menu_editor.close()
    game.new_game()
    app.switch(Scene.PAUSE, app.pause_index(Scene.CODE_EDITOR))
    app.menu_editor.slot = 3
    app.key(pygame.K_RETURN)
    assert app.menu_editor.slot < game.spell_slot_count == 3
    assert app.storage.load_spells()[3][0].source == source


def test_archive_str_trial_accepts_extra_spaces_and_explains_missing_str(app):
    game = app.game
    game.prepare_developer_stage("archive")
    guardian = next(guardian for guardian in game.remaining_guardians if guardian.trial == "str")
    walk_to(app, guardian.position)
    app.editor.start()

    app.editor.insert('print("HP", 8)')
    app.editor.shortcut(pygame.K_F5, game)
    assert app.editor.output == "HP 8\n"
    assert "表示は合っています" in app.editor.message and "str(8)" in app.editor.message
    assert game.battle.trial is TRIALS["str"] and app.editor.code.text == 'print("HP", 8)'

    app.editor.code.anchor = 0
    app.editor.insert('print("HP ", str(8))')
    app.editor.shortcut(pygame.K_F5, game)
    assert app.editor.output == "HP  8\n"
    assert game.battle.trial is None and game.battle.ward


def test_class_trial_examples_show_complete_code_and_accept_equivalent_work(app, monkeypatch):
    game = app.game
    game.prepare_developer_stage("familiar-garden")
    game.learning.topics["classes"].step = COMPLETED_STEP
    alternatives = {
        "two_familiars": ("3", "16"),
        "inherit_familiar": ("星",),
        "boss": ("風", "嵐"),
    }
    for name, replacements in alternatives.items():
        trial = BOSS_TRIALS["familiar-garden"][0] if name == "boss" else TRIALS[name]
        source = "\n".join(trial.guide)
        for replacement in replacements:
            source = source.replace("□", replacement, 1)
        result = evaluate(source, 7, "water")
        assert result.error is None and trial.accepts(result, "water")

    trial = TRIALS["read_familiar"]
    alternate = "class Companion:\n    pass\npet = Companion()\npet.power = 8 + 4\nprint(pet.power)"
    assert trial.accepts(evaluate(alternate, 7), "water")
    assert not trial.accepts(evaluate('print(12)', 7), "water")
    assert not trial.accepts(evaluate(alternate + '\ncast("wind", 12)', 7), "water")

    game.battle = Battle(trials=BOSS_TRIALS["familiar-garden"])
    app.switch(Scene.BATTLE)
    app.editor.start()
    lines = []
    draw_code = app.view.code_text

    def record(value, x, y, size=19, color="#eaf1e1"):
        if x == 158:
            lines.append((value, y))
        draw_code(value, x, y, size, color)

    monkeypatch.setattr(app.view, "code_text", record)
    app.frame(0)
    assert not lines
    app.editor_key(pygame.K_F1, 0)
    app.frame(0)
    assert tuple(value for value, _ in lines) == game.battle.trial.guide
    assert lines[0][1] < lines[-1][1] < 661


def test_new_game_to_final_chapter_and_rpg_export(app, tmp_path):
    game = app.game
    app.switch(Scene.TITLE)
    app.frame(0)
    click_key(app, pygame.K_RETURN)
    for page in range(len(STORY)):
        assert game.scene == Scene.INTRO and app.opening_page == page
        click_key(app, pygame.K_RETURN)
    assert game.scene == Scene.TUTORIAL
    click_key(app, pygame.K_F11)
    assert app.confirmation == "code_index"
    click_key(app, pygame.K_ESCAPE)
    assert game.scene == Scene.TUTORIAL and not app.confirmation
    editor = app.active_editor
    editor.code.anchor, editor.code.caret = 0, len(editor.code.text)
    editor.insert('print("途中")\nprint(missing)')
    click_key(app, pygame.K_F5)
    assert editor.output == "途中\n" and editor.error is not None and not editor.message
    click_key(app, pygame.K_F8)
    click_key(app, pygame.K_F5)
    assert editor.output.splitlines() == ["おはよう", "5", "旅に出よう"]
    app.frame(3 * TUTORIAL_STEP_MS)
    click_key(app, pygame.K_F10)
    assert game.scene == Scene.FIELD
    assert game.unlocked_elements == ("fire",)
    assert "ミラ" in game.objective()
    for world in game.worlds.values():
        assert len(world.tiles) == 13 and all(len(row) == 24 for row in world.tiles)
        assert all(world.walkable(guardian.position) for guardian in world.guardians)
        for link in world.exits:
            assert world.walkable(link.position)
            assert game.worlds[link.destination].walkable(link.arrival)

    walk_to(app, (22, 6))
    assert game.world == game.home and "練習" in app.notice
    app.storage.save(game)
    walk_to(app, (7, 9))
    game.talk()
    while game.scene == Scene.DIALOGUE:
        game.advance_dialogue()
    assert game.world.encounter is None and not game.remaining_guardians
    walk_to(app, game.study_position)
    assert game.scene == Scene.BATTLE_LESSON and game.battle is None
    lesson = app.battle_lesson
    app.key(pygame.K_F5)
    for question in lesson.lesson.questions:
        lesson.choice = question.answer
        app.key(pygame.K_RETURN)
    lesson.editor.insert('print("fire")')
    app.editor_key(pygame.K_F5, 0)
    assert lesson.page == Page.SUCCESS and game.battle is None
    app.key(pygame.K_RETURN)
    assert game.scene == Scene.FIELD and game.won_battle and game.study_position is None
    assert game.result_unlocks == ("wind",)
    assert game.result_quest.startswith("メインクエ達成")
    assert "封印書庫" in game.objective()
    assert game.adventure.points(game.won_battle) == 1
    assert "商店" not in app.options(Scene.PAUSE)
    walk_to(app, (5, 9))
    app.key(pygame.K_e)
    assert game.scene == Scene.SHOP and game.speaker.merchant
    app.selection = 1
    app.key(pygame.K_RETURN)
    assert game.adventure.charm_owned
    app.selection = 2
    app.key(pygame.K_RETURN)
    assert (game.player.hp, game.player.mp) == (MAX_HP, MAX_MP)
    app.key(pygame.K_ESCAPE)
    assert game.scene == Scene.FIELD
    app.switch(Scene.PAUSE, app.pause_index(Scene.INVENTORY))
    app.key(pygame.K_RETURN)
    app.selection = 1
    app.key(pygame.K_RETURN)
    assert app.inventory_page == "equipment"
    app.key(pygame.K_DOWN)
    app.key(pygame.K_RETURN)
    assert game.adventure.charm_equipped
    app.key(pygame.K_ESCAPE)
    app.key(pygame.K_ESCAPE)
    app.selection = app.pause_index(Scene.SKILLS)
    app.key(pygame.K_RETURN)
    app.key(pygame.K_RETURN)
    assert game.adventure.skills == {"focus"}
    app.key(pygame.K_ESCAPE)
    app.selection = app.pause_index(Scene.QUESTS)
    app.key(pygame.K_RETURN)
    app.selection = 1
    app.key(pygame.K_RETURN)
    assert game.adventure.side_reward and game.adventure.points(game.won_battle) == 1
    assert app.confirmation == "quest_reward"
    app.frame(0)
    click_key(app, pygame.K_RETURN)
    assert not app.confirmation and game.scene == Scene.QUESTS
    app.key(pygame.K_RETURN)
    assert game.adventure.points(game.won_battle) == 1 and not app.confirmation
    app.key(pygame.K_ESCAPE)
    app.key(pygame.K_ESCAPE)

    walk_to(app, (22, 6))
    assert game.world.id == "archive"
    app.frame(0)
    assert app.storage.has_save(automatic=True)
    clear_guardians(app)
    walk_to(app, game.world.encounter)
    assert game.battle.enemy.name == "書庫の石番"
    assert game.battle.is_boss
    clear(app, 'cast("wind", 24)', 4)
    assert game.result_unlocks == ("water",)
    walk_to(app, (22, 6))
    assert game.world.id == "frost"
    walk_to(app, game.world.encounter)
    assert game.scene == Scene.FIELD and "残り6体" in app.notice
    clear_guardians(app)
    walk_to(app, (22, 6))
    assert game.world.id == "frost" and "番人" in app.notice
    walk_to(app, game.world.encounter)
    assert game.battle.element == "water"
    app.key(pygame.K_RETURN)
    assert game.act(Action.ANALYZE)
    clear(app, BRANCH_SOURCE, 15)
    assert not game.finished and "第3章" in game.chapter
    assert game.result_unlocks == ()
    assert game.learning.level == 3
    app.storage.load(game, automatic=True)
    assert game.world.id == "frost" and not game.learning.topics["loops"].learned

    walk_to(app, (22, 6))
    assert game.world.id == "canal-town"
    walk_to(app, (22, 6))
    assert game.world.id == "loop-grove"
    clear_guardians(app)
    walk_to(app, game.world.encounter)
    clear(app, 'cast("water", 24)', 10)
    assert not game.finished and "第4章" in game.chapter
    walk_to(app, (22, 6))
    assert game.world.id == "spell-vault"
    clear_guardians(app)
    walk_to(app, game.world.encounter)
    clear(app, 'cast("fire", 24)', 10)
    assert not game.finished and "第5章" in game.chapter
    walk_to(app, (22, 6))
    assert game.world.id == "forge-town"
    app.frame(0)
    app.storage.load(game, automatic=True)
    walk_to(app, (22, 6))
    assert game.world.id == "wind-tower" and game.learning.level == 5
    clear_guardians(app)
    walk_to(app, game.world.encounter)
    clear(app, 'cast("fire", 24)', 10)
    assert not game.finished and "第6章" in game.chapter
    app.storage.load(game, automatic=True)
    walk_to(app, (22, 6))
    assert game.world.id == "familiar-garden" and game.learning.level == 6
    walk_to(app, game.world.encounter)
    assert game.scene == Scene.FIELD and "残り5体" in app.notice
    clear_guardians(app)
    walk_to(app, game.world.encounter)
    clear(app, 'cast("wind", 24)', 10)
    assert not game.finished and "第7章" in game.chapter
    app.storage.load(game, automatic=True)
    walk_to(app, (22, 6))
    assert game.world.id == "echo-library" and game.learning.level == 7
    clear_guardians(app)
    walk_to(app, game.world.encounter)
    clear(app, 'cast("water", 24)', 10)
    assert not game.finished and game.chapter == "第8章・記憶の水晶庫"

    app.storage.load(game)
    assert game.world == game.home and not game.won_battle
    app.storage.load(game, automatic=True)
    assert game.world.id == "echo-library" and "echo-library" in game.adventure.defeated
    assert game.adventure.charm_equipped and game.adventure.skills == {"focus"}
    assert game.learning.level == 8 and game.learning.topics["branch"].applied and game.learning.topics["loops"].applied
    assert game.learning.topics["collections"].applied
    assert game.learning.topics["functions"].applied
    assert game.learning.topics["classes"].applied
    assert game.learning.topics["modules"].applied
    assert len(game.adventure.guardians_defeated) == 40
    assert set(game.unlocked_elements) == set(ELEMENTS)
    app.storage.load(game, automatic=True)
    assert game.learning.level == 8 and not game.learning.topics["combinations"].learned
    walk_to(app, (22, 6))
    assert game.world.id == "crystal-town" and any(npc.merchant for npc in game.world.people)
    walk_to(app, (22, 6))
    assert game.world.id == "memory-vault"
    clear_guardians(app)
    assert not game.remaining_guardians and game.learning.level == 9
    walk_to(app, game.world.encounter)
    clear(app, 'cast("water", 24)', 10)
    assert not game.finished and game.chapter == "第9章・王都への街道"
    app.storage.load(game, automatic=True)
    assert game.world.id == "memory-vault" and len(game.adventure.guardians_defeated) == 44
    walk_to(app, (22, 3))
    assert game.world.id == "harbor-town"
    walk_to(app, (22, 6))
    assert game.world.id == "citadel-road"
    clear_guardians(app)
    walk_to(app, game.world.encounter)
    clear(app, 'cast("wind", 24)', 4)
    walk_to(app, (22, 6))
    assert game.world.id == "demon-castle"
    clear_guardians(app)
    walk_to(app, game.world.encounter)
    clear(app, 'cast("fire", 30)', 20)
    app.storage.load(game, automatic=True)
    assert game.finished and game.chapter == "最終章クリア" and game.learning.level == 11
    assert len(game.adventure.guardians_defeated) == 50
    path = complete_and_export_project(app)
    assert_export_runs(path, tmp_path)


def test_old_chapter_eight_clear_leads_to_the_new_chapters(app):
    game = app.game
    game.prepare_developer_stage("citadel-road")
    game.world = game.worlds["memory-vault"]
    game.player.position = game.world.start
    game.adventure.guardians_defeated.add("memory-vault:record_json")
    app.storage.save(game)
    old_save = json.loads(app.storage.save_path.read_bytes())
    old_save["learning"]["records"] = old_save["learning"].pop("combinations")
    old_save["learning"]["answers"]["memory-vault:boss:0"] = 'print("案内あり")'
    app.storage.save_path.write_text(json.dumps(old_save), encoding="utf-8")

    app.storage.load(game)
    assert game.learning.level == 9 and game.learning.topics["combinations"].learned
    assert game.area_cleared and not game.finished
    assert "memory-vault:boss:0" not in game.learning.answers
    assert ("記憶の水晶庫の旧ボス問題1", "旧版の記録の問題", 'print("案内あり")') in app.answer_entries()
    walk_to(app, (22, 3))
    walk_to(app, (22, 6))
    assert game.world.id == "citadel-road"


def test_conditions_change_spell_without_exposing_host_objects():
    assert evaluate(BRANCH_SOURCE, 2, "water").error.kind == "未習得"
    assert evaluate(BRANCH_SOURCE, 3, "water").spell.element == "wind"
    assert evaluate(BRANCH_SOURCE, 3, "fire").spell.element == "water"
    assert evaluate("print(enemy.name)", 3, "fire").error.kind == "使用不可"
    result = evaluate('if not False and (True or missing):\n    print("yes")\nelif True:\n    print("no")', 3)
    assert result.error is None and result.output == "yes\n"


def click_key(app, key):
    target = next(target for target in app.view.click_targets if target.key == key)
    x, y = target.rect.center
    viewport = app.viewport()
    position = (viewport.x + x * viewport.width // LOGICAL_SIZE[0],
                viewport.y + y * viewport.height // LOGICAL_SIZE[1])
    pygame.event.post(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=position))
    app.frame(0)


def test_all_maps_offer_clickable_rest_and_save_restored_stats(app):
    game = app.game
    game.met_npc = game.won_battle = True
    game.adventure.defeated.update(CHAPTER_AREAS)
    for topic in game.learning.topics.values():
        topic.step = 4
    for world in game.worlds.values():
        assert world.campfires and all(world.walkable(position) for position in world.campfires)
        game.world = world
        game.player.position = world.start
        game.player.hp, game.player.mp = 11, 3
        app.key(pygame.K_c)
        assert (game.player.hp, game.player.mp) == (11, 3)
        walk_to(app, world.campfires[0])
        app.frame(0)
        click_key(app, pygame.K_c)
        assert (game.player.hp, game.player.mp) == (MAX_HP, MAX_MP)
        assert "焚火" in app.notice
    game.player.hp = 2
    app.storage.load(game, automatic=True)
    assert game.world.id == "harbor-town" and game.player.hp == MAX_HP and game.player.mp == MAX_MP


def test_all_chapter_towns_have_three_runnable_code_quests(app):
    names = [person.name for world in app.game.worlds.values() for person in world.people]
    assert len(names) == len(set(names))
    for town_id, (chapter, level) in QUEST_TOWNS.items():
        town = app.game.worlds[town_id]
        origin = app.game.home if chapter == "prologue" else app.game.worlds[chapter]
        assert any(link.destination == town_id and link.guard == chapter and link.lesson == level for link in origin.exits)
        giver, = (npc for npc in town.people if npc.quest_board)
        assert len(giver.dialogue) == len(QUESTS[town_id])
        assert giver.after != giver.dialogue
        x, y = giver.position
        assert town.tiles[y][x] == "." and any(town.walkable(point) for point in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)))
        assert len(QUESTS[town_id]) == 3
        for task in QUESTS[town_id]:
            assert len(task.cases) >= 2
            rows = app.view.wrapped_lines(task.prompt, 607, 18)
            assert 147 + 21 * len(rows) <= QUEST_CODE_AREA.top
            report = judge_quest(task.answer, task, level)
            assert report.passed, (task.title, report)


def finish_quest_practice(app):
    board = app.code_quests
    while board.practice is not None:
        app.key(pygame.K_1 + board.practice.answer)
    assert board.editor.active


def test_quest_practice_examples_match_the_answers():
    multiline_choices = {"get()": "4\n0", "for / in": "宿\n店"}
    for name, practice in PRACTICES.items():
        result = QuestEvaluator(9, {}).run("\n".join(practice.sample))
        expected = multiline_choices.get(name, practice.options[practice.answer])
        assert result.output == expected + "\n", name


def test_town_code_quests_require_order_and_persist_each_reward(app):
    game = app.game
    game.prepare_developer_stage("loop-grove")
    walk_to(app, (1, 6))
    assert game.world.id == "canal-town"
    giver = next(npc for npc in game.world.people if npc.quest_board)
    walk_to(app, (giver.position[0], giver.position[1] + 1))
    app.frame(0)
    point = next(target.rect.center for target in app.view.click_targets
                 if target.key == pygame.K_e and target.index == game.world.people.index(giver))
    app.click(point)
    assert game.scene == Scene.DIALOGUE and game.dialogue == giver.dialogue[:1]
    while game.scene == Scene.DIALOGUE:
        app.frame(0)
        click_key(app, pygame.K_RETURN)
    assert game.scene == Scene.CODE_QUEST
    board = app.code_quests
    initial_points = game.adventure.points(game.won_battle)
    app.editor_key(pygame.K_F3, 0)
    assert board.index == 0
    board.editor.insert('print("補充")')
    app.editor_key(pygame.K_F5, 0)
    assert "テスト2" in board.editor.message and board.cleared(game) == 0
    assert board.editor.output == "補充\n"
    for index, task in enumerate(board.tasks):
        assert board.index == index
        if index == 1:
            assert board.practice_name == "get()" and not board.editor.active
            assert "get()" in dict(task.references)
            app.key(pygame.K_2)
            assert board.practice_feedback and not board.editor.active
            app.frame(0)
            click_key(app, pygame.K_1)
            assert board.practice is None and board.editor.active
        board.editor.code.seek(0)
        board.editor.code.seek(len(board.editor.code.text), selecting=True)
        board.editor.insert(task.answer)
        app.editor_key(pygame.K_F5, 0)
        assert "依頼達成" in board.editor.message and board.cleared(game) == index + 1
        if index < len(board.tasks) - 1:
            assert game.scene == Scene.FIELD and not board.editor.active
            app.interact_npc(giver)
            assert game.dialogue == (giver.dialogue[index + 1],)
            app.key(pygame.K_RETURN)
    assert game.scene == Scene.FIELD and not board.editor.active
    assert "すべて達成" in app.notice
    assert game.player.position == (giver.position[0], giver.position[1] + 1)
    assert game.adventure.points(game.won_battle) == initial_points + 3
    app.frame(0)
    app.storage.load(game, automatic=True)
    assert game.scene == Scene.FIELD and game.adventure.code_quests == {"canal-town": 3}
    assert sum(key.startswith("side:canal-town:") for key in game.learning.answers) == 3
    app.interact_npc(giver)
    assert game.scene == Scene.DIALOGUE and game.dialogue == giver.after
    while game.scene == Scene.DIALOGUE:
        app.key(pygame.K_RETURN)
    assert game.scene == Scene.CODE_QUEST and board.practice is None


def test_dawn_town_quests_run_before_learning_combat_power(app):
    game = app.game
    game.met_npc = True
    game.learning.topics["intro"].step = EXAM_STEP
    walk_to(app, game.study_position)
    app.active_editor.insert('print("fire")')
    app.editor_key(pygame.K_F5, 0)
    app.key(pygame.K_RETURN)
    walk_to(app, (22, 3))
    assert game.world.id == "dawn-town" and game.learning.level == 1
    giver = next(person for person in game.world.people if person.quest_board)
    walk_to(app, (giver.position[0], giver.position[1] + 1))
    app.interact_npc(giver)
    board = app.code_quests
    assert game.scene == Scene.DIALOGUE
    while game.scene == Scene.DIALOGUE:
        app.key(pygame.K_RETURN)
    assert game.scene == Scene.CODE_QUEST
    board.editor.insert('cast("fire", 14)')
    app.editor_key(pygame.K_F5, 0)
    assert board.editor.error.kind == "戦闘専用" and board.cleared(game) == 0
    board.editor.code.seek(0, selecting=True)
    board.editor.insert('print("ミラ")\nprint("手紙")')
    app.editor_key(pygame.K_F5, 0)
    assert "テスト2" in board.editor.message and board.cleared(game) == 0
    board.editor.code.seek(0, selecting=True)
    board.editor.insert("print(name)\nprint(item)")
    for index, task in enumerate(board.tasks):
        if index:
            finish_quest_practice(app)
            board.editor.insert(task.answer)
        app.editor_key(pygame.K_F5, 0)
        assert board.cleared(game) == index + 1
        if index < len(board.tasks) - 1:
            assert game.scene == Scene.FIELD
            app.interact_npc(giver)
            assert game.dialogue == (giver.dialogue[index + 1],)
            app.key(pygame.K_RETURN)
    assert game.scene == Scene.FIELD
    app.frame(0)
    app.storage.load(game, automatic=True)
    assert game.world.id == "dawn-town" and game.adventure.code_quests == {"dawn-town": 3}
    assert game.adventure.points(game.won_battle) == 4


def test_old_prologue_save_can_finish_at_the_study_marker(app):
    game = app.game
    game.met_npc = True
    game.learning.topics["intro"].step = COMPLETED_STEP
    game.adventure.guardians_defeated.add(f"{game.home.id}:print")
    game.adventure.gold += 3
    original_gold = game.adventure.gold
    app.storage.save(game)
    app.storage.load(game)
    walk_to(app, game.study_position)
    assert app.battle_lesson.page == Page.SUCCESS and game.battle is None
    app.key(pygame.K_RETURN)
    assert game.won_battle and game.study_position is None
    assert game.adventure.gold == original_gold + 13


def test_fourth_hint_can_return_to_earlier_hints_without_double_counting(app):
    app.game.met_npc = True
    topic = app.game.learning.topics["intro"]
    topic.step = EXAM_STEP
    walk_to(app, app.game.study_position)
    app.frame(0)
    for _ in range(4):
        click_key(app, pygame.K_F1)
    assert app.battle_lesson.hint_level == 4 and topic.hints == 4
    for _ in range(3):
        click_key(app, pygame.K_F2)
    assert app.battle_lesson.hint_level == 1 and topic.hints == 4
    click_key(app, pygame.K_F1)
    assert app.battle_lesson.hint_level == 2 and topic.hints == 4


def test_town_residents_merchants_and_equipment_survive_save(app):
    game = app.game
    game.prepare_developer_stage("loop-grove")
    walk_to(app, (1, 6))
    assert game.world.id == "canal-town" and game.world.encounter is None
    assert len(game.world.people) >= 3
    first = game.world.npc
    x, y = first.position
    walk_to(app, (x, y + 1))
    app.key(pygame.K_e)
    assert game.scene == Scene.DIALOGUE and game.speaker == first
    while game.scene == Scene.DIALOGUE:
        app.key(pygame.K_RETURN)

    merchant = next(person for person in game.world.people if person.merchant)
    x, y = merchant.position
    walk_to(app, (x, y + 1))
    app.frame(0)
    target = next(entry for entry in app.view.click_targets
                  if entry.key == pygame.K_e and entry.index == game.world.people.index(merchant))
    app.click(target.rect.center)
    assert game.scene == Scene.SHOP and game.speaker == merchant
    assert all(any(name in option for option in app.options(Scene.SHOP)) for name in ("薬草", "外套", "杖"))
    game.adventure.gold = 50
    app.frame(0)
    armor_row = next(entry.rect.center for entry in app.view.click_targets if entry.index == 2)
    app.click(armor_row)
    assert app.selection == 2 and game.adventure.gold == 50
    app.frame(0)
    assert game.adventure.gear_owned == set()
    app.click(armor_row)
    assert game.adventure.gear_owned == {"armor"}
    for index in (0, 3, 3):
        app.selection = index
        app.key(pygame.K_RETURN)
    assert game.adventure.herbs == 2 and game.adventure.gold == 6
    assert game.adventure.gear_owned == {"armor", "staff"}
    app.key(pygame.K_ESCAPE)
    assert game.scene == Scene.FIELD
    app.switch(Scene.PAUSE, app.pause_index(Scene.INVENTORY))
    app.key(pygame.K_RETURN)
    app.frame(0)
    equipment = next(entry.rect.center for entry in app.view.click_targets if entry.index == 1)
    app.click(equipment)
    assert not app.inventory_page
    app.click(equipment)
    assert app.inventory_page == "equipment"
    assert tuple(option.split()[0] for option in app.options(Scene.INVENTORY)) == ("胴体", "アクセサリー", "武器", "戻る")
    app.frame(0)
    click_key(app, pygame.K_KP_ENTER)
    app.key(pygame.K_UP)
    app.key(pygame.K_UP)
    app.key(pygame.K_RETURN)
    assert game.adventure.gear_equipped == {"armor", "staff"}
    app.key(pygame.K_ESCAPE)
    assert app.selection == 1 and not app.inventory_page
    app.key(pygame.K_UP)
    app.key(pygame.K_RETURN)
    assert app.inventory_page == "items"
    game.player.hp -= 3
    app.key(pygame.K_RETURN)
    assert game.player.hp == MAX_HP and game.adventure.herbs == 1
    app.key(pygame.K_ESCAPE)
    app.key(pygame.K_ESCAPE)
    app.key(pygame.K_ESCAPE)
    app.storage.save(game)
    game.new_game()
    app.storage.load(game)
    assert game.world.id == "canal-town"
    assert game.adventure.gear_equipped == {"armor", "staff"} and game.adventure.herbs == 1


def test_skill_tree_selection_prerequisites_and_save(app):
    game = app.game
    game.won_battle = True
    game.adventure.charm_owned = game.adventure.charm_equipped = True
    app.switch(Scene.QUESTS)
    app.frame(0)
    side = next(target.rect.center for target in app.view.click_targets if target.index == 1)
    app.click(side)
    assert app.selection == 1 and not game.adventure.side_reward
    app.frame(0)
    reward = next(target.rect.center for target in app.view.click_targets if target.key == pygame.K_KP_ENTER)
    app.key(pygame.K_UP)
    app.click(reward)
    assert not game.adventure.side_reward
    app.click(side)
    app.frame(0)
    app.click(reward)
    assert game.adventure.side_reward and game.adventure.points(True) == 2
    app.key(pygame.K_RETURN)
    app.key(pygame.K_ESCAPE)

    app.switch(Scene.SKILLS)
    app.frame(0)
    app.key(pygame.K_LEFT)
    assert tuple(SKILLS)[app.selection] == "guard"
    app.key(pygame.K_RETURN)
    assert "集中" in app.notice and not game.adventure.skills
    focus = next(target.rect.center for target in app.view.click_targets if target.index == 0)
    app.click(focus)
    assert not game.adventure.skills
    app.click(focus)
    assert game.adventure.skills == {"focus"}
    app.key(pygame.K_w)
    assert tuple(SKILLS)[app.selection] == "flow"
    app.key(pygame.K_RETURN)
    assert game.adventure.skills == {"focus", "flow"}
    app.key(pygame.K_d)
    app.key(pygame.K_RETURN)
    assert "足りません" in app.notice and game.adventure.points(True) == 0
    app.key(pygame.K_ESCAPE)
    assert game.scene == Scene.PAUSE
    app.key(pygame.K_ESCAPE)
    app.frame(0)
    app.storage.load(game, automatic=True)
    assert game.adventure.side_reward and game.adventure.skills == {"focus", "flow"}
    assert game.adventure.points(True) == 0

    save = game.adventure.to_json()
    save["skills"] = ["focus", "chain"]
    with pytest.raises(ValueError):
        Adventure.from_json(save, set(CHAPTER_AREAS), True)


def test_skill_branches_change_staff_spells_guard_healing_and_gold(app):
    game = app.game
    game.learning.topics["intro"].step = COMPLETED_STEP
    game.adventure.skills.update(("focus", "guard", "brace", "balm", "staff", "bounty"))
    enemy = Enemy(hp=30, hit=6, element="wind", alternate="fire", reward=5)
    game.battle = Battle(enemy_hp=30, enemy=enemy, turn=3)
    game.scene = Scene.BATTLE
    assert game.act(Action.ATTACK)
    assert game.battle.enemy_hp == 24 and game.player.hp == MAX_HP - 7
    assert game.act(Action.GUARD)
    assert game.player.hp == MAX_HP - 8
    game.player.hp = 5
    assert game.use_herb() == "薬草でHPが24回復しました。"

    game.adventure.skills = {"focus", "flow", "chain", "edge"}
    game.player.mp = 0
    assert game.act(Action.GUARD) and game.player.mp == 3
    assert game.spell_cost((fire(14), fire(14), fire(14))) == 7
    game.battle.turn = 5
    assert game.act(fire(14))
    assert game.battle.enemy_hp == 1 and game.player.mp == 0

    game.adventure.skills = {"focus", "staff", "bounty"}
    game.player.mp = MAX_MP
    assert game.act(fire(14))
    assert game.adventure.gold == 19 and game.result_won


def test_maximum_stats_increase_on_rank_up_and_limit_recovery(app):
    game = app.game
    game.prepare_developer_stage("demon-castle")
    game.player.hp, game.player.mp = 12, 9
    for key in ("focus", "guard", "brace", "balm", "vigor", "flow", "chain", "edge", "potency"):
        game.learn_skill(key)
    assert (game.player.hp, game.player.mp) == (15, 11)
    assert (game.adventure.max_hp, game.adventure.max_mp) == (39, 27)
    game.player.position = game.world.campfires[0]
    assert game.rest_at_campfire()
    assert (game.player.hp, game.player.mp) == (39, 27)
    game.player.hp += 1
    with pytest.raises(StorageError):
        app.storage.save(game)
    game.player.hp -= 2
    assert "1回復" in game.use_herb() and game.player.hp == 39
    game.player.mp -= 1
    game.battle = Battle()
    game.scene = Scene.BATTLE
    assert game.act(Action.GUARD) and game.player.mp == 27
    game.take_damage(100)
    game.leave_result()
    assert (game.player.hp, game.player.mp) == (39, 27)


def test_all_quest_points_can_buy_skills_and_ranks(app):
    game = app.game
    game.won_battle = True
    adventure = game.adventure
    adventure.charm_owned = adventure.side_reward = True
    adventure.defeated.update(CHAPTER_AREAS)
    adventure.code_quests = {town: len(quests) for town, quests in QUESTS.items()}
    assert adventure.points(True) == sum(skill.max_rank for skill in SKILLS.values()) == 39

    app.switch(Scene.SKILLS)
    for index, (key, skill) in enumerate(SKILLS.items()):
        app.selection = index
        for _ in range(skill.max_rank):
            app.key(pygame.K_RETURN)
        assert adventure.skill_rank(key) == skill.max_rank
    assert adventure.points(True) == 0 and game.herb_healing == 24
    assert (game.player.hp, game.player.mp) == (adventure.max_hp, adventure.max_mp) == (76, 55)
    app.frame(0)
    app.key(pygame.K_RETURN)
    assert "最大ランク" in app.notice
    app.key(pygame.K_ESCAPE)
    app.storage.save(game)
    game.new_game()
    app.storage.load(game)
    assert game.adventure.skill_ranks == {"vigor": 10, "potency": 10, "fortune": 10}
    assert game.adventure.points(True) == 0
    assert (game.player.hp, game.player.mp) == (76, 55)

    data = game.adventure.to_json()
    data["skill_ranks"]["potency"] = 11
    with pytest.raises(ValueError, match="ランク"):
        Adventure.from_json(data, set(CHAPTER_AREAS), True)

    game.battle = Battle(enemy_hp=100, enemy=Enemy(hp=100, element="fire", reward=5), guardian_id="test")
    game.scene = Scene.BATTLE
    assert game.act((fire(14), fire(14)))
    assert game.battle.last_spell_damage == 28
    game.battle.enemy_hp = 1
    assert game.act(fire(14)) and game.result_won
    assert game.adventure.gold == 19


def test_retreat_saves_tutorial_step_and_reentering_resumes_the_same_stage(app):
    game = app.game
    training = game.study_position
    walk_to(app, training)
    assert game.scene == Scene.BATTLE_LESSON
    app.key(pygame.K_F5)
    assert app.battle_lesson.page == Page.QUESTION
    retreat = game.study_retreat
    app.key(pygame.K_ESCAPE)
    app.frame(0)
    assert game.scene == Scene.FIELD and game.player.position == retreat
    app.storage.load(game, automatic=True)
    walk_to(app, training)
    assert app.battle_lesson.page == Page.QUESTION
    assert game.learning.topics["intro"].step == 1


def test_wind_attack_via_worker_affects_hp_and_names_its_element(app):
    assert evaluate('print("wind")', 2).spell is None
    game = app.game
    game.met_npc = game.won_battle = True
    game.adventure.defeated.add("archive")
    for topic in game.learning.topics.values():
        topic.step = 4
    game.world = game.worlds["frost"]
    game.player.position = game.world.start
    clear_guardians(app)
    walk_to(app, game.world.encounter)
    app.key(pygame.K_RETURN)
    assert not game.rest_at_campfire()
    assert game.battle.element == "water"
    app.editor.start()
    app.editor.insert('cast("wind", 16)')
    app.editor.shortcut(pygame.K_F6, game)
    assert app.storage.load_spells()[0][0].element == "wind"
    app.editor.shortcut(pygame.K_F5, game)
    assert game.battle.enemy_hp == 42 and game.battle.at_gate
    assert "風の魔法で 14 ダメージ" in " ".join(game.battle.messages)
    solve_trials(app)
    app.editor.start()
    app.editor.code.anchor = 0
    app.editor.insert('cast("wind", 14)')
    app.editor.shortcut(pygame.K_F5, game)
    assert game.battle.enemy_hp == 35
    assert game.learning.topics["branch"].applied


def test_element_matchups_follow_the_three_element_cycle():
    assert set(ELEMENTS) == {"fire", "water", "wind"}
    for attack, defend in (("fire", "wind"), ("water", "fire"), ("wind", "water")):
        assert damage_factor(attack, defend) == 3
        assert damage_factor(defend, attack) == 1
        assert damage_factor(attack, attack) == 2


def test_chapter_lock_and_disadvantage_in_combat(app):
    game = app.game
    game.prepare_developer_stage("archive")
    clear_guardians(app)
    walk_to(app, game.world.encounter)
    app.key(pygame.K_RETURN)
    app.editor.start()
    app.editor.insert('cast("water", 15)')
    app.editor.shortcut(pygame.K_F5, game)
    assert app.editor.error.kind == "未解放の属性" and "第1章" in app.editor.error.message
    assert (game.battle.enemy_hp, game.battle.turn, game.player.mp) == (48, 1, MAX_MP)
    app.editor.code.anchor = 0
    app.editor.insert('print("lightning")')
    app.editor.shortcut(pygame.K_F5, game)
    assert app.editor.output == "lightning\n"
    assert game.battle.turn == 1 and game.battle.enemy_hp == 48 and game.player.mp == MAX_MP
    app.editor.code.anchor = 0
    app.editor.insert('cast("wind", 14)')
    app.editor.shortcut(pygame.K_F5, game)
    assert game.battle.enemy_hp == 36 and game.battle.at_gate

    game.prepare_developer_stage("frost")
    clear_guardians(app)
    walk_to(app, game.world.encounter)
    app.key(pygame.K_RETURN)
    assert game.act(Action.ANALYZE)
    assert game.act(Action.GUARD)
    assert game.battle.element == "water"
    app.editor.start()
    app.editor.insert('cast("fire", 15)')
    app.editor.shortcut(pygame.K_F5, game)
    assert game.battle.enemy_hp == 49
    assert "不利な属性（0.5倍）" in game.battle.messages


def test_developer_menu_uses_a_separate_save(monkeypatch, tmp_path):
    monkeypatch.setenv("SDL_VIDEODRIVER", "dummy")
    monkeypatch.setenv("SDL_AUDIODRIVER", "dummy")
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    normal = App()
    try:
        normal.game.new_game()
        normal.key(pygame.K_F12)
        assert normal.game.scene == Scene.FIELD
        normal.save()
        original = normal.storage.save_path.read_bytes()

        developer = App(dev_mode=True)
        assert developer.storage.save_path.parent == normal.storage.save_path.parent / "developer"
        developer.game.new_game()
        developer.frame(0)
        click_key(developer, pygame.K_F12)
        assert developer.game.scene == Scene.DEVELOPER
        developer.selection = next(index for index, label in enumerate(developer.options(Scene.DEVELOPER)) if label.startswith("無限MP"))
        toggle_index = developer.selection
        developer.key(pygame.K_RETURN)
        assert developer.game.debug_infinite_mp
        developer.selection = 2
        developer.key(pygame.K_RETURN)
        assert developer.game.world.id == "frost" and developer.game.scene == Scene.FIELD
        developer.key(pygame.K_F12)
        developer.selection = 4
        developer.key(pygame.K_RETURN)
        assert set(developer.game.unlocked_elements) == set(ELEMENTS)
        assert all(topic.step == COMPLETED_STEP for topic in developer.game.learning.topics.values())
        developer.key(pygame.K_ESCAPE)
        assert developer.game.debug_infinite_mp
        developer.game.battle = Battle(enemy_hp=30)
        developer.game.player.mp = 0
        developer.switch(Scene.BATTLE)
        developer.editor.start()
        developer.editor.insert('print(enemy)\ncast("fire", 14)')
        developer.editor.shortcut(pygame.K_F5, developer.game)
        assert developer.editor.error is None, developer.editor.error
        assert developer.game.player.mp == 0 and developer.game.battle.enemy_hp == 12
        assert "消費MP 0" in developer.editor.message
        developer.editor.close()
        assert developer.game.act(Action.FLEE)
        developer.key(pygame.K_F12)
        developer.selection = toggle_index
        developer.key(pygame.K_RETURN)
        assert not developer.game.debug_infinite_mp
        developer.key(pygame.K_ESCAPE)
        developer.frame(0)
        developer.save()
        assert normal.storage.save_path.read_bytes() == original
        developer.storage.load(developer.game)
        assert developer.game.world.id == "frost"
        assert not developer.game.debug_elements
        assert set(developer.game.unlocked_elements) == set(ELEMENTS)
    finally:
        pygame.quit()
