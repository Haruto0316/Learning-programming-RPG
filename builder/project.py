"""制作プロジェクトのローカル保存とソースのZIP書き出し。"""

from dataclasses import asdict, dataclass, field
from io import BytesIO
from pathlib import Path
from uuid import uuid4
from zipfile import ZIP_DEFLATED, ZipFile

from builder.missions import MISSIONS, SPELL_DAMAGE_INDEX
from content_revision import PACKAGED
from interpreter.evaluator import Rejected, read_source
from persistence.storage import VERSION, StorageError, _atomic_write, _encode, _read

HISTORY_LIMIT = 4

ENTRY_POINT = """from presentation import title
from combat import damage
from enemy import Enemy
from outcome import battle_result
from experience import experience
from growth import level_for
from inventory import item_count
from recovery import heal
from player import Player
from item import Item
from spell import Spell
from npc import NPC
from quest import Quest
from spell_damage import spell_damage
from savegame import pack_save
from save_text import encode_save
from load_text import load_saved
from runtime import play


def make_enemy(name, hp):
    enemy = Enemy(name, hp)
    return enemy.name, enemy.hp


def make_player(name, hp, attack):
    player = Player(name, hp, attack)
    return player.name, player.hp, player.attack


def make_item(name, recovery):
    item = Item(name, recovery)
    return item.name, item.recovery


def make_spell(name, power, cost):
    spell = Spell(name, power, cost)
    return spell.name, spell.power, spell.cost


def make_npc(name, line):
    npc = NPC(name, line)
    return npc.name, npc.line


def make_quest(title, target):
    quest = Quest(title, target)
    return quest.title, quest.target


if __name__ == "__main__":
    play(title, damage, battle_result, experience, item_count, heal, level_for,
         make_enemy, make_player, make_item, make_spell, make_npc, make_quest,
         spell_damage=spell_damage, pack_save=pack_save, encode_save=encode_save, load_saved=load_saved)
"""


@dataclass
class Module:
    draft: str
    accepted: str | None = None
    history: list[str] = field(default_factory=list)


@dataclass
class Project:
    modules: list[Module] = field(default_factory=lambda: [Module(mission.starter) for mission in MISSIONS])
    revision: int = 0

    def update(self, index: int, source: str, *, passed: bool = False) -> None:
        module = self.modules[index]
        if source != module.draft:
            module.history = [module.draft, *module.history][:HISTORY_LIMIT]
            module.draft = source
        if passed:
            module.accepted = source


class Projects:
    def __init__(self, user_dir: Path, *, revision: str | None = None) -> None:
        self.user_dir = user_dir
        self.directory = user_dir / "projects"
        self.path = (self.directory / "versions" / revision if revision else self.directory) / "project.json"
        self.exports = self.directory / "exports"

    def check_paths(self, path: Path) -> None:
        for parent in (path, *path.parents):
            if parent == self.user_dir:
                break
            if parent.is_symlink() or parent.is_junction():
                raise StorageError("制作フォルダーに外部を指すリンクが含まれています。")

    def load(self) -> Project:
        self.check_paths(self.path)
        try:
            data, _ = _read(self.path, 512 * 1024)
        except FileNotFoundError:
            return Project()
        revision, modules = data.get("revision"), data.get("modules")
        if (data.get("project_id") != "starter-rpg" or data.get("template_version") != 1
                or type(revision) is not int or not 0 <= revision < 10**9
                or not isinstance(modules, list) or not 3 <= len(modules) <= len(MISSIONS)):
            raise StorageError("制作プロジェクトの形式を確認できません。")
        restored = []
        for row in modules:
            if not isinstance(row, dict):
                raise StorageError("制作ファイルの形式を確認できません。")
            draft, accepted, history = (row.get(key) for key in ("draft", "accepted", "history"))
            if not isinstance(history, list) or len(history) > HISTORY_LIMIT:
                raise StorageError("編集履歴の形式を確認できません。")
            for source in (draft, *history, *(() if accepted is None else (accepted,))):
                if not isinstance(source, str):
                    raise StorageError("保存したコードの形式を確認できません。")
                try:
                    read_source(source)
                except Rejected as error:
                    raise StorageError("保存したコードの形式を確認できません。") from error
            restored.append(Module(draft, accepted, history))
        restored.extend(Module(mission.starter) for mission in MISSIONS[len(restored):])
        return Project(restored, revision)

    def save(self, project: Project) -> None:
        if project.revision != self.load().revision:
            raise StorageError("別の画面で保存されています。制作モードを入り直してください。")
        revision = project.revision + 1
        _atomic_write(self.path, _encode({"version": VERSION, "project_id": "starter-rpg", "template_version": 1,
                                         "revision": revision, "modules": [asdict(module) for module in project.modules]}))
        project.revision = revision

    def export(self, sources: tuple[str, ...]) -> Path:
        path = self.exports / f"my-rpg-{uuid4().hex[:10]}.zip"
        self.check_paths(path)
        archive_bytes = BytesIO()
        with ZipFile(archive_bytes, "w", ZIP_DEFLATED) as archive:
            for mission, source in zip(MISSIONS, sources, strict=True):
                archive.writestr(mission.filename, source)
            archive.writestr("main.py", ENTRY_POINT)
            for name in ("runtime.py", "kingdom_view.py"):
                if PACKAGED:
                    from play_materials import TEMPLATES

                    archive.writestr(name, TEMPLATES[name])
                else:
                    archive.write(Path(__file__).with_name(name), name)
            archive.writestr("test_game.py", export_tests())
            archive.writestr("README.md", "# 自作テキストRPG\n\nPython 3.12以上で動きます。\n"
                             "\n展開したフォルダーで `python main.py` を実行します。\n"
                             "\n戦闘中に 5 でセーブ、6 でロード、7 で案内表示を切り替えます。"
                             "セーブは実行したフォルダーの `save.json` に保存します。\n"
                             "\n`python -m unittest` でテストを実行できます。\n"
                             "\n`python build.py` で配布用のPythonアプリを作れます。"
                             "起動は `python my-rpg.pyz` です。\n"
                             "\nPygame が入っている環境では `python kingdom_view.py` でグラフィック版の見本を開けます。"
                             "入力、画面の切り替え、描画の順に処理します。矢印で歩き、目印の上で Enter を押します。\n")
            archive.writestr("requirements.txt", "# Python標準ライブラリのみ\n")
            archive.writestr("LICENSE_NOTICE.md", "# 配布時のライセンス\n\n外部の素材やPygame本体は含まれません。"
                             "公開する場合は制作者がコードの配布条件を明記してください。\n")
            archive.writestr("build.py", build_script())
        _atomic_write(path, archive_bytes.getvalue())
        return path


def build_script() -> str:
    files = ("runtime.py", *(mission.filename for mission in MISSIONS))
    return f"""from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile


if __name__ == "__main__":
    root = Path(__file__).resolve().parent
    with ZipFile(root / "my-rpg.pyz", "w", ZIP_DEFLATED) as archive:
        archive.write(root / "main.py", "__main__.py")
        for name in {files!r}:
            archive.write(root / name, name)
"""


def export_tests() -> str:
    return f"""import json
import unittest

from combat import damage
from enemy import Enemy
from experience import experience
from growth import level_for
from inventory import item_count
from outcome import battle_result
from presentation import title
from recovery import heal
from spell_damage import spell_damage
from savegame import pack_save
from main import make_enemy, make_item, make_npc, make_player, make_quest, make_spell
from runtime import (
    ENEMY_HP, ENEMY_NAME, FIRE_SPELL, FOREST_QUEST, GUIDE, HERO_HP, HERO_NAME, HERO_ATTACK,
    HERO_MP, advance, cast_spell, decode_save, quest_intro, use_herb, victory_lines,
)


class GameTests(unittest.TestCase):
    def test_title(self):
        self.assertTrue(title().strip())
        self.assertLessEqual(len(title()), 24)

    def test_save(self):
        state = (16, 4, 1, 2, 0)
        text = json.dumps(pack_save(*state))
        self.assertEqual(decode_save(text, HERO_HP, ENEMY_HP, 2), state)
        with self.assertRaises(ValueError):
            decode_save('{{"hero": -1}}', HERO_HP, ENEMY_HP, 2)

    def test_rules(self):
        for function, cases in ((damage, {MISSIONS[1].cases!r}), (battle_result, {MISSIONS[2].cases!r}),
                                (experience, {MISSIONS[3].cases!r}), (item_count, {MISSIONS[4].cases!r}),
                                (heal, {MISSIONS[5].cases!r}), (level_for, {MISSIONS[6].cases!r}),
                                (spell_damage, {MISSIONS[SPELL_DAMAGE_INDEX].cases!r})):
            for inputs, expected in cases:
                with self.subTest(function=function.__name__, inputs=inputs):
                    self.assertEqual(function(*inputs), expected)

    def test_enemy(self):
        for inputs, expected in {MISSIONS[7].cases!r}:
            with self.subTest(inputs=inputs):
                self.assertEqual(make_enemy(*inputs), expected)
        self.assertIsInstance(Enemy("森の鳥", 7).hp, int)

    def test_player(self):
        for inputs, expected in {MISSIONS[8].cases!r}:
            with self.subTest(inputs=inputs):
                self.assertEqual(make_player(*inputs), expected)

    def test_item(self):
        for inputs, expected in {MISSIONS[9].cases!r}:
            with self.subTest(inputs=inputs):
                self.assertEqual(make_item(*inputs), expected)
        _, amount = make_item("上薬草", 12)
        self.assertEqual(use_herb(3, 1, heal, amount=amount), (15, 0))

    def test_spell(self):
        for inputs, expected in {MISSIONS[10].cases!r}:
            with self.subTest(inputs=inputs):
                self.assertEqual(make_spell(*inputs), expected)
        spell = make_spell("水の矢", 9, 4)
        self.assertIsNone(cast_spell(20, 12, 3, spell, damage, battle_result, spell_damage=spell_damage))
        self.assertEqual(cast_spell(20, 12, 4, spell, damage, battle_result, spell_damage=spell_damage), (16, 3, "ongoing", 0))
        self.assertEqual(cast_spell(20, 12, 4, spell, damage, battle_result, spell_damage=lambda hp, power: 0),
                         (20, 0, "victory", 0))

    def test_guide_and_quest(self):
        for make, cases in ((make_npc, {MISSIONS[11].cases!r}), (make_quest, {MISSIONS[12].cases!r})):
            for inputs, expected in cases:
                with self.subTest(inputs=inputs):
                    self.assertEqual(make(*inputs), expected)
        quest = make_quest(*FOREST_QUEST)
        greeting, request = quest_intro(make_npc(*GUIDE), quest)
        self.assertEqual(greeting, "案内役リネ「森の魔物を倒してね。」")
        self.assertIn("スライム", request)
        self.assertFalse(any("依頼達成" in line for line in victory_lines(experience, level_for, "別の敵", quest)))

    def test_battle(self):
        enemy_name, initial_hp = make_enemy(ENEMY_NAME, ENEMY_HP)
        player_name, hero, attack = make_player(HERO_NAME, HERO_HP, HERO_ATTACK)
        self.assertEqual(player_name, "あなた")
        maximum_hp = hero
        hero, enemy, result = advance(hero, initial_hp, True, damage, battle_result, attack=attack)
        self.assertEqual((hero, enemy, result), (18, 12, "ongoing"))
        hero, herbs = use_herb(hero, item_count("herb"), heal, maximum_hp=maximum_hp)
        self.assertEqual((hero, herbs), (20, 1))
        self.assertEqual(use_herb(8, 1, heal), (16, 0))
        self.assertEqual(use_herb(8, 0, heal), (8, 0))
        spell = make_spell(*FIRE_SPELL)
        hero, enemy, result, mp = cast_spell(hero, enemy, HERO_MP, spell, damage, battle_result, spell_damage=spell_damage)
        self.assertEqual((hero, enemy, result, mp), (16, 4, "ongoing", 2))
        hero, enemy, result = advance(hero, enemy, False, damage, battle_result, attack=attack)
        self.assertEqual((hero, enemy, result), (16, 0, "victory"))
        reward, growth, completion, ending = victory_lines(experience, level_for, enemy_name, make_quest(*FOREST_QUEST))
        self.assertEqual(completion, "依頼達成「森の見回り」")
        self.assertEqual(reward, "経験値 +5")
        self.assertEqual(growth, "レベルアップ！ Lv.1 → Lv.2")
        self.assertIn("冒険クリア", ending)
"""
