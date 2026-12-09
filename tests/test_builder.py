"""制作モードのテスト、保存、実際の独立起動。"""

import json
import subprocess
import sys
from zipfile import ZipFile

import pygame

from builder.engine import verify
from builder.missions import FALLBACKS, MISSIONS, SPELL_DAMAGE_INDEX
from builder.project import Projects
from core.game import CHAPTER_AREAS, Scene
from learning.lessons import COMPLETED_STEP
from magic.spells import SPARK
from persistence.storage import Storage
from ui.app import App

TITLE = 'def title():\n    return "星の塔"\n'
DAMAGE = "def damage(hp, amount):\n    reduced = hp - max(amount, 0)\n    return max(reduced, 0)\n"
DAMAGE_WITH_IF = ("def damage(hp, amount):\n    if amount < 0:\n        amount = 0\n"
                  "    remaining = hp - amount\n    if remaining < 0:\n        return 0\n    return remaining\n")
RESULT = ('def battle_result(hero_hp, enemy_hp):\n    if hero_hp > 0 and enemy_hp <= 0:\n'
          '        return "victory"\n    if hero_hp <= 0:\n        return "defeat"\n    return "ongoing"\n')
EXPERIENCE = ("def experience(current, wins):\n    for i in range(wins):\n"
              "        current = current + 5\n    return current\n")
INVENTORY = ('def item_count(name):\n    items = {"herb": 2, "key": 1}\n'
             '    if name in items:\n        return items[name]\n    return 0\n')

RECOVERY = ("def heal(hp, amount, maximum):\n"
            "    after = hp + max(0, amount)\n"
            "    return min(after, maximum)\n")
GROWTH = ("def level_for(exp):\n"
          "    gains = max(exp, 0) // 5\n"
          "    return gains + 1\n")
ENEMY = ("class Enemy:\n"
         "    def __init__(self, name, hp):\n"
         "        starting_hp = hp\n"
         "        self.hp = starting_hp\n"
         "        self.name = name\n")


PLAYER = ("class Player:\n"
          "    def __init__(self, name, hp, attack):\n"
          "        self.name = name\n"
          "        self.hp = hp\n"
          "        self.attack = attack\n")


ITEM = ("class Item:\n"
        "    def __init__(self, name, recovery):\n"
        "        self.recovery = recovery\n"
        "        self.name = name\n")


SPELL = ("class Spell:\n"
         "    def __init__(self, name, power, cost):\n"
         "        self.cost = cost\n"
         "        self.power = power\n"
         "        self.name = name\n")


NPC = ("class NPC:\n"
       "    def __init__(self, name, line):\n"
       "        self.name = name\n"
       "        self.line = line\n")
QUEST = ("class Quest:\n"
         "    def __init__(self, title, target):\n"
         "        self.title = title\n"
         "        self.target = target\n")
SPELL_DAMAGE = "from combat import damage\n\ndef spell_damage(hp, power):\n    return damage(hp, power)\n"
PACK_SAVE = ('def pack_save(hero, enemy, herbs, mp, hints):\n'
             '    return {"hero": hero, "enemy": enemy, "herbs": herbs, "mp": mp, "hints": hints}\n')
ENCODE_SAVE, LOAD_SAVED, WORLD_MOTION, WORLD_SCENE, ENDING = FALLBACKS[-5:]


def test_builder_validates_full_tree_and_integration():
    sources = (TITLE, DAMAGE, RESULT, EXPERIENCE, INVENTORY, RECOVERY, GROWTH, ENEMY, PLAYER, ITEM, SPELL, NPC, QUEST, SPELL_DAMAGE,
               PACK_SAVE, ENCODE_SAVE, LOAD_SAVED, WORLD_MOTION, WORLD_SCENE, ENDING)
    reports = verify(tuple(enumerate(sources)), preview=True)
    assert len(reports) == len(MISSIONS) + 1 and all(report.passed for report in reports)
    assert "星の塔" in reports[-1].output and "経験値 +5" in reports[-1].output
    assert "薬草 2個" in reports[-1].output
    assert "薬草  HP 18 → 20 ／ 残り 1個" in reports[-1].output
    assert "レベルアップ！ Lv.1 → Lv.2" in reports[-1].output
    assert verify(((7, MISSIONS[7].starter),), level=7)[0].error.kind == "SyntaxError"
    assert "火花  スライム HP 4 ／ 残りMP 2" in reports[-1].output
    assert "案内役リネ「森の魔物を倒してね。」" in reports[-1].output
    assert "依頼達成「森の見回り」" in reports[-1].output
    assert "セーブ・ロード  HP 16 ／ MP 2" in reports[-1].output
    without_call = SPELL_DAMAGE.replace("damage(hp, power)\n", "max(0, hp - max(0, power))\n")
    assert verify(((SPELL_DAMAGE_INDEX, without_call),))[0].error.kind == "関数が呼ばれていません"
    wrong_module = SPELL_DAMAGE.replace("from combat", "from spell")
    assert verify(((SPELL_DAMAGE_INDEX, wrong_module),))[0].error.kind == "読み込みの書き方"
    broken_combat = DAMAGE.replace("    reduced", "    if hp == 12 and amount == 8:\n        return 0\n    reduced")
    linked = verify(tuple(enumerate((sources[0], broken_combat, *sources[2:]))), preview=True, level=8)
    assert all(report.passed for report in linked[:-1])
    assert linked[-1].error.kind == "統合テスト不合格"
    fixed_target = QUEST.replace("self.target = target", 'self.target = "スライム"')
    failed = verify(((12, fixed_target),), level=7)[0]
    assert failed.error.kind == "テスト不合格" and "木の番人" in failed.output
    fixed_cost = SPELL.replace("self.cost = cost", "self.cost = 3")
    failed = verify(((10, fixed_cost),), level=7)[0]
    assert failed.error.kind == "テスト不合格" and "水の矢" in failed.output
    fixed_recovery = ITEM.replace("self.recovery = recovery", "self.recovery = 8")
    failed = verify(((9, fixed_recovery),), level=7)[0]
    assert failed.error.kind == "テスト不合格" and "上薬草" in failed.output
    fixed_attack = PLAYER.replace("self.attack = attack", "self.attack = 6")
    failed = verify(((8, fixed_attack),), level=7)[0]
    assert failed.error.kind == "テスト不合格" and "リネ" in failed.output
    missing = ENEMY.replace("        self.name = name\n", "")
    failed = verify(((7, missing),), level=7)[0]
    assert failed.error.kind == "値がありません" and "self.name" in failed.error.message
    fixed_hp = ENEMY.replace("self.hp = starting_hp", "self.hp = 12")
    failed = verify(((7, fixed_hp),), level=7)[0]
    assert failed.error.kind == "テスト不合格" and "森の鳥" in failed.output
    wrong = GROWTH.replace("// 5", "// 6")
    failed = verify(((6, wrong),), level=6)[0]
    assert failed.error.kind == "テスト不合格" and "結果 1\n期待 2" in failed.output
    uncapped = RECOVERY.replace("min(after, maximum)", "after")
    failed = verify(((5, uncapped),), level=6)[0]
    assert failed.error.kind == "テスト不合格" and "heal(17, 8, 20)" in failed.output
    unbounded = EXPERIENCE.replace("range(wins)", "range(1000)")
    assert verify(((3, unbounded),))[0].error.kind == "実行制限"
    custom_name = EXPERIENCE.replace("for i in", "for 回数 in")
    assert verify(((3, custom_name),))[0].passed
    renamed = DAMAGE.replace("hp", "体力").replace("amount", "攻撃力")
    assert verify(((1, renamed),))[0].passed
    renamed_receiver = ENEMY.replace("self", "本体")
    assert verify(((7, renamed_receiver),))[0].passed
    title_loop = 'def title():\n    名前 = ""\n    for 文字 in "星の塔":\n        名前 = 名前 + 文字\n    return 名前'
    assert verify(((0, title_loop),), level=4)[0].output == "星の塔"
    rejected = verify(((2, RESULT + "    import math\n"),))[0]
    assert rejected.error.kind == "使用不可"
    rejected = verify(((0, 'def title():\n    return str(5)\n'),))[0]
    assert rejected.error.kind == "使用不可"
    rejected = verify(((1, "def damage(hp, amount):\n    return hp - amount\n"),))[0]
    assert rejected.error.kind == "テスト不合格" and "期待" in rejected.output
    locked = verify(((1, DAMAGE_WITH_IF),), level=2)[0]
    assert locked.error.kind == "未習得" and "相手に合わせて選ぶ" in locked.error.hint


def test_builder_ui_retains_drafts_and_exports_a_playable_project(monkeypatch, tmp_path):
    monkeypatch.setenv("SDL_VIDEODRIVER", "dummy")
    monkeypatch.setenv("SDL_AUDIODRIVER", "dummy")
    app = App(Storage(tmp_path))
    try:
        app.game.new_game()
        app.switch(Scene.PAUSE, app.pause_index(Scene.BUILDER))
        app.key(pygame.K_RETURN)
        assert app.game.scene == Scene.BUILDER and not app.active_editor.active
        app.key(pygame.K_F7)
        assert "名前のない冒険" in app.active_editor.output
        app.builder.select(5, 5)
        assert app.builder.index == 5 and not app.active_editor.active
        app.builder.select(6, 5)
        assert app.builder.index == 6 and not app.active_editor.active
        app.builder.select(7, 6)
        assert app.builder.index == 7 and not app.active_editor.active
        app.builder.select(8, 6)
        assert app.builder.index == 8 and not app.active_editor.active
        app.builder.select(9, 6)
        assert app.builder.index == 9 and not app.active_editor.active
        app.builder.select(10, 6)
        assert app.builder.index == 10 and not app.active_editor.active
        app.builder.select(11, 6)
        assert app.builder.index == 11 and not app.active_editor.active
        app.builder.select(12, 6)
        assert app.builder.index == 12 and not app.active_editor.active
        app.builder.select(SPELL_DAMAGE_INDEX, 7)
        assert app.builder.index == SPELL_DAMAGE_INDEX and not app.active_editor.active
        app.builder.select(len(MISSIONS) - 1, 7)
        assert app.builder.index == len(MISSIONS) - 1 and not app.active_editor.active
        app.key(pygame.K_F8)
        assert not app.builder.store.exports.exists()
        app.key(pygame.K_ESCAPE)
        for topic in app.game.learning.topics.values():
            topic.step = COMPLETED_STEP
        app.game.adventure.defeated.update(CHAPTER_AREAS)
        app.key(pygame.K_RETURN)
        assert app.active_editor.active

        def edit(source):
            editor = app.active_editor
            editor.code.anchor, editor.code.caret = 0, len(editor.code.text)
            editor.insert(source)

        sources = (TITLE, DAMAGE_WITH_IF, RESULT, EXPERIENCE, INVENTORY, RECOVERY, GROWTH, ENEMY, PLAYER, ITEM, SPELL, NPC,
                   QUEST, SPELL_DAMAGE, PACK_SAVE, ENCODE_SAVE, LOAD_SAVED, WORLD_MOTION, WORLD_SCENE, ENDING)
        for index, source in enumerate(sources):
            app.frame(0)
            target = next(target for target in app.view.click_targets if target.index == index)
            app.click(target.rect.center)
            edit(source)
            if index == 1:
                app.frame(0)
                guide = next(target for target in app.view.click_targets if target.key == pygame.K_F4)
                app.click(guide.rect.center)
                assert app.confirmation == "builder_guide"
                assert app.active_editor.code.text == source
                app.frame(0)
                app.click(next(target.rect.center for target in app.view.click_targets if target.key == pygame.K_ESCAPE))
                assert not app.confirmation and app.active_editor.active
            app.editor_key(pygame.K_F5, 0)
            assert app.builder.project.modules[index].accepted == source
        assert app.confirmation == "restoration_ending"
        app.frame(0)
        app.click(next(target.rect.center for target in app.view.click_targets if target.key == pygame.K_RETURN))
        assert not app.confirmation
        app.builder.select(2, app.game.learning.level)
        edit('def battle_result(hero_hp, enemy_hp):\n    print("ここまで動きました")\n    return missing')
        app.editor_key(pygame.K_F5, 0)
        assert app.active_editor.error.kind == "NameError"
        assert app.active_editor.output == "ここまで動きました\n"
        store = Projects(tmp_path)
        restored = store.load()
        assert restored.modules[2].accepted == RESULT
        assert restored.modules[2].draft.endswith("return missing")
        assert restored.modules[2].history[0] == RESULT
        app.editor_key(pygame.K_F10, 0)
        assert app.active_editor.code.text == RESULT
        app.editor_key(pygame.K_F8, 0)
        path, = store.exports.glob("*.zip")
    finally:
        pygame.quit()

    extracted = tmp_path / "standalone"
    with ZipFile(path) as archive:
        assert archive.read("presentation.py").decode("utf-8") == TITLE
        assert archive.read("combat.py").decode("utf-8") == DAMAGE_WITH_IF
        assert archive.read("outcome.py").decode("utf-8") == RESULT
        assert archive.read("experience.py").decode("utf-8") == EXPERIENCE
        assert archive.read("inventory.py").decode("utf-8") == INVENTORY
        assert archive.read("recovery.py").decode("utf-8") == RECOVERY
        assert archive.read("growth.py").decode("utf-8") == GROWTH
        assert archive.read("enemy.py").decode("utf-8") == ENEMY
        assert archive.read("player.py").decode("utf-8") == PLAYER
        assert archive.read("item.py").decode("utf-8") == ITEM
        assert archive.read("spell.py").decode("utf-8") == SPELL
        assert archive.read("npc.py").decode("utf-8") == NPC
        assert archive.read("quest.py").decode("utf-8") == QUEST
        assert archive.read("spell_damage.py").decode("utf-8") == SPELL_DAMAGE
        assert archive.read("savegame.py").decode("utf-8") == PACK_SAVE
        assert archive.read("save_text.py").decode("utf-8") == ENCODE_SAVE
        assert archive.read("load_text.py").decode("utf-8") == LOAD_SAVED
        assert archive.read("world_motion.py").decode("utf-8") == WORLD_MOTION
        assert archive.read("world_scene.py").decode("utf-8") == WORLD_SCENE
        assert archive.read("kingdom_story.py").decode("utf-8") == ENDING
        archive.extractall(extracted)
    subprocess.run([sys.executable, "kingdom_view.py", "--smoke-test"], cwd=extracted, capture_output=True, timeout=15, check=True)
    run = subprocess.run([sys.executable, "-X", "utf8", "main.py"], cwd=extracted,
                         input="2\n3\n4\n4\n1\n", text=True, encoding="utf-8", capture_output=True, timeout=15, check=True)
    assert "星の塔" in run.stdout and "経験値 +5" in run.stdout and "冒険クリア" in run.stdout
    assert "レベルアップ！ Lv.1 → Lv.2" in run.stdout
    assert "薬草を1個使った。HPが2回復した。" in run.stdout
    assert "火花を使った。消費MP 3 / 残りMP 2" in run.stdout
    assert "MPが足りません。" in run.stdout
    assert run.stdout.index("案内役リネ") < run.stdout.index("森でスライム")
    assert "依頼達成「森の見回り」" in run.stdout
    assert "あなた HP 20 / スライム HP 12 / 薬草 1個" in run.stdout
    saved = subprocess.run([sys.executable, "-X", "utf8", "main.py"], cwd=extracted,
                           input="4\n7\n5\n0\n", text=True, encoding="utf-8", capture_output=True, timeout=15, check=True)
    assert "セーブしました。" in saved.stdout
    save_path = extracted / "save.json"
    assert json.loads(save_path.read_text(encoding="utf-8")) == {"hero": 16, "enemy": 4, "herbs": 2, "mp": 2, "hints": 0}
    loaded = subprocess.run([sys.executable, "-X", "utf8", "main.py"], cwd=extracted,
                            input="6\n0\n", text=True, encoding="utf-8", capture_output=True, timeout=15, check=True)
    assert "ロードしました。" in loaded.stdout and "あなた HP 16 / スライム HP 4" in loaded.stdout
    save_path.write_text('{"hero": -1}', encoding="utf-8")
    corrupt = subprocess.run([sys.executable, "-X", "utf8", "main.py"], cwd=extracted,
                             input="6\n0\n", text=True, encoding="utf-8", capture_output=True, timeout=15, check=True)
    assert "現在の状態で続けます。" in corrupt.stdout
    subprocess.run([sys.executable, "-m", "unittest"], cwd=extracted,
                   capture_output=True, timeout=15, check=True)
    subprocess.run([sys.executable, "build.py"], cwd=extracted, capture_output=True, timeout=15, check=True)
    run = subprocess.run([sys.executable, "-X", "utf8", "my-rpg.pyz"], cwd=extracted, input="2\n" * 10,
                         text=True, encoding="utf-8", capture_output=True, timeout=15, check=True)
    assert "ゲームオーバー" in run.stdout and "レベルアップ" not in run.stdout and "依頼達成" not in run.stdout


def test_three_file_project_loads_with_a_new_experience_draft(tmp_path):
    store = Projects(tmp_path)
    project = store.load()
    project.update(0, TITLE, passed=True)
    store.save(project)
    old = json.loads(store.path.read_bytes())
    del old["modules"][3:]
    store.path.write_text(json.dumps(old), encoding="utf-8")
    restored = store.load()
    assert restored.modules[0].accepted == TITLE
    assert restored.modules[3].accepted is None
    assert restored.modules[3].draft.startswith("def experience(")
    assert restored.modules[5].draft.startswith("def heal(")
    assert restored.modules[6].draft.startswith("def level_for(")
    assert restored.modules[7].draft.startswith("class Enemy:")
    assert restored.modules[8].draft.startswith("class Player:")
    assert restored.modules[9].draft.startswith("class Item:")
    assert restored.modules[10].draft.startswith("class Spell:")
    assert restored.modules[11].draft.startswith("class NPC:")
    assert restored.modules[12].draft.startswith("class Quest:")
    assert restored.modules[SPELL_DAMAGE_INDEX].draft == MISSIONS[SPELL_DAMAGE_INDEX].starter


def test_content_update_uses_empty_spell_and_project_storage(tmp_path):
    first = Storage(tmp_path, revision="old")
    first.save_spell(0, 'cast("fire", 14)', SPARK)
    project_store = Projects(tmp_path, revision="old")
    project = project_store.load()
    project.update(0, TITLE, passed=True)
    project_store.save(project)
    second = Storage(tmp_path, revision="new")
    assert not any(second.load_spells())
    assert Projects(tmp_path, revision="new").load().modules[0].accepted is None
    assert Storage(tmp_path, revision="old").load_spells()[0][0].source == 'cast("fire", 14)'
    assert Projects(tmp_path, revision="old").load().modules[0].accepted == TITLE
    assert second.save_path == first.save_path and second.settings_path == first.settings_path
    assert Projects(tmp_path, revision="new").exports == project_store.exports
