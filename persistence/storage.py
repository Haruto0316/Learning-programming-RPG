"""ユーザーデータのサイズ・形式検証と安全なファイル置換。"""

import json
import os
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from tempfile import NamedTemporaryFile

from core.adventure import Adventure
from core.game import CHAPTER_AREAS, LEGACY_PROLOGUE_TRIALS, MAX_MP, STARTING_SPELL_SLOTS, Game, Player, Scene
from learning.side_quests import QUEST_TOWNS
from interpreter.evaluator import Rejected, read_source
from learning.progress import LearningProgress
from magic.spells import ELEMENTS, FIRE_NAME, MAX_COMBAT_POWER, SPELL_LABELS, Spell

RESOLUTIONS = ((960, 540), (1280, 720), (1600, 900))
DEFAULT_BGM_VOLUME = 60
MAX_BYTES = 16 * 1024
CAMPAIGN_BYTES = 8 * 1024 * 1024
VERSION = 1
SPELL_SLOTS = STARTING_SPELL_SLOTS + len(CHAPTER_AREAS)
SPELL_HISTORY = 4
SPELL_LIBRARY_BYTES = 2 * 1024 * 1024


class StorageError(Exception):
    """プレイヤーに表示できる保存・読み込みエラー。"""


class NewerVersion(StorageError):
    """別バージョンのデータを上書きから保護する。"""


@dataclass(frozen=True)
class Settings:
    fullscreen: bool = False
    resolution: int = 1
    bgm_volume: int = DEFAULT_BGM_VOLUME
    detailed_explanations: bool = False


@dataclass(frozen=True)
class SavedSpell:
    source: str
    damage: int | None
    mp: int | None
    element: str | None = FIRE_NAME

    @property
    def name(self) -> str:
        if self.element is None:
            return "保存したコード"
        return f"{SPELL_LABELS[self.element]}（威力 {self.damage} / MP {self.mp}）"


def user_data_path() -> Path:
    local = os.environ.get("LOCALAPPDATA")
    if local:
        return Path(local) / "CodeGrimoire"
    return Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share")) / "CodeGrimoire"


def _read(path: Path, limit: int = MAX_BYTES) -> tuple[dict, bytes]:
    with path.open("rb") as stream:
        raw = stream.read(limit + 1)
    if len(raw) > limit:
        raise StorageError("データのサイズが上限を超えています。")
    try:
        data = json.loads(raw)
    except (ValueError, RecursionError) as error:
        raise StorageError("JSONデータを読み取れません。") from error
    if not isinstance(data, dict) or type(data.get("version")) is not int:
        raise StorageError("データ形式を確認できません。")
    if data["version"] != VERSION:
        raise NewerVersion("このバージョンで扱えないデータです。")
    return data, raw


def _atomic_write(path: Path, raw: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary: Path | None = None
    try:
        with NamedTemporaryFile(dir=path.parent, delete=False) as stream:
            temporary = Path(stream.name)
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        temporary.replace(path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def _encode(data: dict) -> bytes:
    return (json.dumps(data, ensure_ascii=False, indent=2) + "\n").encode("utf-8")


def _validate_save(data: dict, game: Game) -> tuple[Player, bool, bool, LearningProgress, str, Adventure]:
    try:
        player = data["player"]
        x, y, hp, mp = (player[key] for key in ("x", "y", "hp", "mp"))
        met_npc, won_battle = data["met_npc"], data["won_battle"]
        timestamp = datetime.fromisoformat(data["saved_at"])
        world_id = data["map_id"]
    except (KeyError, ValueError, TypeError) as error:
        raise StorageError("旅の記録に欠けている項目や不正な値があります。") from error

    world = game.worlds.get(world_id) if isinstance(world_id, str) else None
    if (
        world is None or timestamp.tzinfo is None
        or any(type(value) is not int for value in (x, y, hp, mp))
        or type(met_npc) is not bool or type(won_battle) is not bool
    ):
        raise StorageError("旅の記録に不正な値があります。")
    if not world.walkable((x, y)):
        # 旧版で歩けた空き地に建物などが加わった場合だけ、同じ街の入口へ戻す。
        if ("map_layout" not in data and 0 <= y < len(world.tiles) and 0 <= x < len(world.tiles[y])
                and world.tiles[y][x] in "BCSFADWLPR"):
            x, y = world.start
        else:
            raise StorageError("旅の記録に不正な値があります。")
    try:
        learning = LearningProgress.from_json(data.get("learning", {}), met_npc)
        guardians = {f"{area.id}:{guardian.trial}" for area in game.worlds.values() for guardian in area.guardians}
        guardians.update(f"{game.home.id}:{trial}" for trial in LEGACY_PROLOGUE_TRIALS)
        guardians.update(f"memory-vault:{trial}" for trial in ("record_json", "record_slot", "record_corrupt", "record_missing"))
        battle_areas = {area.id for area in game.worlds.values() if area.encounter is not None and area != game.home}
        adventure = Adventure.from_json(data.get("adventure", {}), battle_areas, won_battle, guardians)
    except ValueError as error:
        raise StorageError(str(error)) from error
    if not (1 <= hp <= adventure.max_hp and 0 <= mp <= adventure.max_mp):
        raise StorageError("旅の記録のHPまたはMPが不正です。")
    cleared = won_battle if world_id == game.home.id else world_id in adventure.defeated
    town_gate = QUEST_TOWNS.get(world_id)
    if town_gate:
        chapter, level = town_gate
        if (chapter != "prologue" and chapter not in adventure.defeated) or learning.level < level:
            raise StorageError("街の解放条件を満たしていません。")
    if ((x, y) == world.encounter and not cleared or
        world_id != game.home.id and (not won_battle or learning.level < 1) or
        world_id == "frost" and ("archive" not in adventure.defeated or learning.level < 2) or
        world_id == "loop-grove" and ("frost" not in adventure.defeated or learning.level < 3) or
        world_id == "wind-tower" and ("spell-vault" not in adventure.defeated or learning.level < 5) or
        world_id == "familiar-garden" and ("wind-tower" not in adventure.defeated or learning.level < 6) or
        world_id == "echo-library" and ("familiar-garden" not in adventure.defeated or learning.level < 7) or
        world_id == "memory-vault" and ("echo-library" not in adventure.defeated or learning.level < 8) or
        world_id == "citadel-road" and ("memory-vault" not in adventure.defeated or learning.level < 9) or
        world_id == "demon-castle" and ("citadel-road" not in adventure.defeated or learning.level < 10) or
        world_id == "spell-vault" and ("loop-grove" not in adventure.defeated or learning.level < 4)):
        raise StorageError("章や現在地の記録が不正です。")
    return Player((x, y), hp, mp), met_npc, won_battle, learning, world_id, adventure


class Storage:
    def __init__(self, directory: Path, *, revision: str | None = None) -> None:
        self.content_revision = revision
        self.save_path = directory / "save.json"
        self.backup_path = directory / "save.backup.json"
        self.autosave_path = directory / "autosave.json"
        self.autosave_backup = directory / "autosave.backup.json"
        self.settings_path = directory / "settings.json"
        self.spells_path = (directory / "versions" / revision if revision else directory) / "spells.json"

    def has_save(self, *, automatic: bool = False) -> bool:
        primary, backup = self.save_files(automatic)
        return primary.is_file() or backup.is_file()

    def save_files(self, automatic: bool) -> tuple[Path, Path]:
        return (self.autosave_path, self.autosave_backup) if automatic else (self.save_path, self.backup_path)

    def save(self, game: Game, *, automatic: bool = False) -> None:
        if game.scene not in (Scene.FIELD, Scene.PAUSE, Scene.CODE_QUEST):
            raise StorageError("フィールドまたはメニューから保存してください。")
        x, y = game.player.position
        data = {
            "version": VERSION, "map_id": game.world.id, "map_layout": 2,
            "saved_at": datetime.now(timezone.utc).isoformat(),
            "player": {"x": x, "y": y, "hp": game.player.hp, "mp": game.player.mp},
            "met_npc": game.met_npc, "won_battle": game.won_battle,
            "learning": game.learning.to_json(),
            "adventure": game.adventure.to_json(),
        }
        _validate_save(data, game)
        primary, backup = self.save_files(automatic)
        try:
            _read(backup, CAMPAIGN_BYTES)
        except NewerVersion:
            raise
        except (FileNotFoundError, StorageError):
            pass
        try:
            previous, raw = _read(primary, CAMPAIGN_BYTES)
            _validate_save(previous, game)
        except NewerVersion:
            raise
        except (FileNotFoundError, StorageError):
            # 破損した本体で正常なバックアップを上書きしない。
            pass
        else:
            _atomic_write(backup, raw)
        _atomic_write(primary, _encode(data))

    def load(self, game: Game, *, automatic: bool = False) -> bool:
        """保存を復元し、バックアップから復元した場合は True を返す。"""
        primary, backup = self.save_files(automatic)
        try:
            data, _ = _read(primary, CAMPAIGN_BYTES)
            state = _validate_save(data, game)
        except NewerVersion:
            raise
        except (OSError, StorageError):
            try:
                data, _ = _read(backup, CAMPAIGN_BYTES)
                state = _validate_save(data, game)
            except NewerVersion:
                raise
            except (OSError, StorageError) as error:
                raise StorageError("復元できる旅の記録がありません。") from error
            game.resume(*state)
            return True
        game.resume(*state)
        return False

    def load_settings(self) -> Settings:
        try:
            data, _ = _read(self.settings_path)
        except FileNotFoundError:
            return Settings()
        fullscreen, resolution = data.get("fullscreen"), data.get("resolution")
        if type(fullscreen) is not bool or type(resolution) is not int or not 0 <= resolution < len(RESOLUTIONS):
            raise StorageError("設定に不正な値があります。")
        volume = data.get("bgm_volume", DEFAULT_BGM_VOLUME)
        if type(volume) is not int or not 0 <= volume <= 100:
            raise StorageError("BGM音量に不正な値があります。")
        detailed = data.get("detailed_explanations", False)
        if type(detailed) is not bool:
            raise StorageError("説明の詳しさの設定が正しくありません。")
        return Settings(fullscreen, resolution, volume, detailed)

    def save_settings(self, settings: Settings) -> None:
        # 将来バージョンの設定は既定値で上書きしない。
        try:
            _read(self.settings_path)
        except NewerVersion:
            raise
        except (FileNotFoundError, StorageError):
            pass
        _atomic_write(self.settings_path, _encode({"version": VERSION, **asdict(settings)}))

    def load_spells(self) -> list[list[SavedSpell]]:
        try:
            data, _ = _read(self.spells_path, SPELL_LIBRARY_BYTES)
        except FileNotFoundError:
            return [[] for _ in range(SPELL_SLOTS)]
        slots = data.get("slots")
        if not isinstance(slots, list) or not STARTING_SPELL_SLOTS <= len(slots) <= SPELL_SLOTS:
            raise StorageError("魔法の保存枠を読み込めません。")
        result: list[list[SavedSpell]] = []
        for history in slots:
            if not isinstance(history, list) or len(history) > SPELL_HISTORY:
                raise StorageError("魔法の履歴を読み込めません。")
            records = []
            for item in history:
                if not isinstance(item, dict):
                    raise StorageError("保存した魔法の内容に不正な値があります。")
                source, damage, mp = item.get("source"), item.get("damage"), item.get("mp")
                element = item.get("element", FIRE_NAME)
                legacy_element = element in ("ice", "lightning", "rock", "light", "dark")
                has_spell = (type(damage) is int and 1 <= damage <= MAX_COMBAT_POWER
                             and type(mp) is int and 1 <= mp <= MAX_MP and (element in ELEMENTS or legacy_element))
                is_draft = damage is None and mp is None and element is None
                if not isinstance(source, str) or not (has_spell or is_draft):
                    raise StorageError("保存した魔法の内容に不正な値があります。")
                try:
                    read_source(source)
                except Rejected as error:
                    raise StorageError("保存したコードの形式を確認できません。") from error
                records.append(SavedSpell(source, None, None, None) if legacy_element
                               else SavedSpell(source, damage, mp, element))
            result.append(records)
        return result + [[] for _ in range(SPELL_SLOTS - len(result))]

    def save_spell(self, slot: int, source: str, spell: Spell | None = None) -> None:
        try:
            read_source(source)
        except Rejected as error:
            raise StorageError("コードの形式を確認できません。") from error
        if not 0 <= slot < SPELL_SLOTS:
            raise StorageError("保存枠の番号が不正です。")
        slots = self.load_spells()
        record = (SavedSpell(source, spell.damage, spell.mp, spell.element) if spell
                  else SavedSpell(source, None, None, None))
        if not slots[slot] or slots[slot][0] != record:
            slots[slot] = [record, *slots[slot][:SPELL_HISTORY - 1]]
            _atomic_write(self.spells_path, _encode({
                "version": VERSION,
                "slots": [[asdict(item) for item in history] for history in slots],
            }))
