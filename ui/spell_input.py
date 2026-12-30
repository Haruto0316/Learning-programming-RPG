"""SDL の文字入力と戦闘中の魔法エディタを接続する。"""

from concurrent.futures import Future, ThreadPoolExecutor
from functools import lru_cache

import pygame

from core.game import Action, Game, Scene
from editor.buffer import CodeBuffer
from interpreter.evaluator import Diagnostic, Outcome
from interpreter.worker import execute
from magic.spells import FIRE_NAME, Spell
from persistence.storage import SPELL_SLOTS, SavedSpell, Storage, StorageError

BUTTONS = (
    (478, 625, 119, 44, pygame.K_F5, "F5 実行"),
    (606, 625, 119, 44, pygame.K_F6, "F6 保存"),
    (734, 625, 119, 44, pygame.K_F7, "F7 枠を選ぶ"),
    (862, 625, 119, 44, pygame.K_F8, "F8 呼び出す"),
    (990, 625, 155, 44, pygame.K_F9, "F9 リセット"),
)
PREVIEW_AREA = pygame.Rect(478, 418, 667, 189)
PREVIEW_LINES = 6
OUTPUT_AREA = pygame.Rect(842, 418, 303, 189)
OUTPUT_LINES = 6
REPEAT_DELAY = 350
REPEAT_INTERVAL = 45
REPEAT_KEYS = (pygame.K_LEFT, pygame.K_RIGHT, pygame.K_UP, pygame.K_DOWN, pygame.K_BACKSPACE)
ESTIMATE_DELAY = 220
type SpellContext = tuple[str, int, str, tuple[str, ...], bool | None]


@lru_cache(maxsize=8)
def saved_code_rows(source: str) -> tuple[tuple[str, str], ...]:
    rows = []
    for number, line in enumerate(source.split("\n"), 1):
        rows.append((str(number), line[:32]))
        rows.extend(("", line[start:start + 32]) for start in range(32, len(line), 32))
    return tuple(rows)


@lru_cache(maxsize=8)
def result_rows(output: str) -> tuple[str, ...]:
    if not output:
        return ()
    rows = []
    for line in printable_output(output).removesuffix("\n").split("\n"):
        rows.extend(line[start:start + 17] for start in range(0, len(line), 17))
        if not line:
            rows.append("")
    return tuple(rows)


def printable_output(output: str) -> str:
    return "".join(char if char == "\n" or char.isprintable() else char.encode("unicode_escape").decode("ascii")
                   for char in output)


class SpellInput:
    def __init__(self, storage: Storage) -> None:
        self.storage = storage
        self.code = CodeBuffer()
        self.attack_code: CodeBuffer | None = None
        self.active = False
        self.slot = 0
        self.slots: list[list[SavedSpell]] = [[] for _ in range(SPELL_SLOTS)]
        self.message = ""
        self.error: Diagnostic | None = None
        self.output = ""
        self.output_offset = 0
        self.last_run_source: str | None = None
        self.composition = ""
        self.preview = False
        self.preview_offset = 0
        self.dragging = False
        self.repeat_key: int | None = None
        self.repeat_ms = 0
        self.modifiers = 0
        self.estimate_context: SpellContext | None = None
        self.estimate_ms = 0
        self.estimate_result: tuple[SpellContext, Outcome] | None = None
        self.estimate_task: tuple[SpellContext, Future[Outcome]] | None = None
        self.estimate_worker: ThreadPoolExecutor | None = None

    @property
    def saved(self) -> SavedSpell | None:
        return self.slots[self.slot][0] if self.slots[self.slot] else None

    def start(self, *, load_saved: bool = True) -> None:
        self.active = True
        pygame.key.start_text_input()
        self.composition = ""
        if load_saved:
            self.refresh_spells()

    def close(self) -> None:
        self.active = False
        self.composition = ""
        self.preview = False
        self.release_input()
        pygame.key.stop_text_input()

    def release_input(self) -> None:
        self.repeat_key = None
        self.modifiers = 0
        self.dragging = False

    def key_up(self, key: int, modifiers: int) -> None:
        self.modifiers = modifiers
        if key == self.repeat_key:
            self.repeat_key = None

    def update(self, elapsed_ms: int) -> None:
        key = self.repeat_key
        if key is None or self.modifiers & (pygame.KMOD_CTRL | pygame.KMOD_GUI):
            return
        self.repeat_ms -= min(elapsed_ms, REPEAT_DELAY)
        selecting = bool(self.modifiers & pygame.KMOD_SHIFT)
        while self.repeat_ms <= 0:
            self.edit_key(key, selecting)
            self.repeat_ms += REPEAT_INTERVAL

    def scroll_preview(self, offset: int) -> None:
        last = max(0, len(self.preview_rows()) - PREVIEW_LINES)
        self.preview_offset = max(0, min(last, self.preview_offset + offset))

    def preview_rows(self) -> tuple[tuple[str, str], ...]:
        saved = self.saved
        return saved_code_rows(saved.source) if saved is not None else ()

    def reset(self) -> None:
        self.close()
        self.attack_code = None
        self.code = CodeBuffer()
        self.clear_result()

    def clear_result(self) -> None:
        self.message = ""
        self.output = ""
        self.error = None
        self.output_offset = 0
        self.last_run_source = None

    def show_result(self, outcome: Outcome) -> None:
        self.clear_result()
        self.error = outcome.error
        self.output = outcome.output
        self.last_run_source = self.code.text

    def scroll_output(self, offset: int) -> None:
        last = max(0, len(result_rows(self.output)) - OUTPUT_LINES)
        self.output_offset = max(0, min(last, self.output_offset + offset))

    def refresh_spells(self) -> None:
        try:
            self.slots = self.storage.load_spells()
        except (OSError, StorageError):
            self.slots = [[] for _ in range(SPELL_SLOTS)]
            self.message = "保存した魔法を読み込めませんでした。"

    def context(self, game: Game) -> SpellContext:
        battle = game.battle
        return (self.code.text, game.learning.level, battle.element if battle else FIRE_NAME,
                game.unlocked_elements, battle.analyzed if battle else None)

    def update_estimate(self, game: Game, elapsed_ms: int) -> None:
        context = self.context(game)
        if context != self.estimate_context:
            self.estimate_context = context
            self.estimate_ms = ESTIMATE_DELAY
        if self.estimate_task is not None:
            previous, future = self.estimate_task
            if not future.done():
                return
            self.estimate_task = None
            if previous == context and self.estimated(game) is None:
                self.estimate_result = (previous, future.result())
        if not context[0].strip() or (self.estimate_result is not None and self.estimate_result[0] == context):
            return
        self.estimate_ms -= elapsed_ms
        if self.estimate_ms <= 0:
            if self.estimate_worker is None:
                self.estimate_worker = ThreadPoolExecutor(max_workers=1)
            self.estimate_task = (context, self.estimate_worker.submit(execute, *context))

    def estimated(self, game: Game) -> Outcome | None:
        if self.estimate_result is not None and self.estimate_result[0] == self.context(game):
            return self.estimate_result[1]
        return None

    def castable_spells(self, game: Game, outcome: Outcome) -> tuple[Spell, ...]:
        battle = game.battle
        if battle is not None and battle.trial is not None:
            if battle.at_gate or battle.trial_index != len(battle.trials) - 1 or not battle.trial.accepts(outcome, battle.element):
                return ()
        return outcome.spells

    def cast_cost(self, game: Game, outcome: Outcome, spells: tuple[Spell, ...]) -> int:
        if game.battle and game.battle.at_gate:
            return 0
        return game.payable_mp(game.spell_cost(spells, outcome.function_count, efficient=outcome.efficient_cast)
                               + outcome.analysis_cost)

    def mp_advice(self, game: Game) -> str:
        outcome = self.estimated(game)
        if game.debug_infinite_mp or outcome is None or outcome.error is not None:
            return ""
        spells = self.castable_spells(game, outcome)
        if game.spell_cost(spells, outcome.function_count) <= len(spells):
            return ""
        if outcome.repeated_calculation_line is not None:
            return f"{outcome.repeated_calculation_line}行目に同じ計算や変換。結果を変数に入れて使い回すと MP −1。"
        return "同じ計算や変換を繰り返していないので MP −1。"

    def estimate_label(self, game: Game) -> str:
        if game.battle and game.battle.at_gate:
            return '消費MP 0  ／  試練の解答のみ'
        outcome = self.estimated(game)
        spells = self.castable_spells(game, outcome) if outcome is not None else ()
        if spells:
            if game.battle and (target_error := game.battle.target_error(spells)):
                return f"消費MP 0  ／  {target_error}"
            cost = self.cast_cost(game, outcome, spells)
            warning = "  MP不足" if cost > game.player.mp else ""
            power = sum(game.spell_power(spell, outcome.function_count) for spell in spells)
            return f"消費MP {cost}  ／  威力 {power}{warning}"
        if outcome is not None and outcome.error is None:
            if outcome.analyzes_enemy:
                cost = game.payable_mp(outcome.analysis_cost)
                return f"消費MP {cost}  ／  敵を分析" + ("  MP不足" if cost > game.player.mp else "")
            return "消費MP 0  ／  コード問題の判定" if outcome.spells else "消費MP 0  ／  詠唱なし"
        status = ("未入力" if not self.code.text.strip() else "計算中" if outcome is None else "コードを確認")
        return f"消費MP —  ／  {status}"

    def run_spell(self, game: Game) -> Outcome:
        context = self.context(game)
        outcome = self.estimated(game)
        if outcome is None or (outcome.error is not None and outcome.error.kind == "実行環境エラー"):
            if self.estimate_task is not None and self.estimate_task[0] == context:
                _, future = self.estimate_task
                self.estimate_task = None
                outcome = future.result()
            else:
                outcome = execute(*context)
            self.estimate_result = (context, outcome)
        return outcome

    def evaluate(self, game: Game) -> Outcome:
        outcome = self.run_spell(game)
        self.show_result(outcome)
        if not outcome.error and outcome.spell is None:
            self.message = 'print() は表示します。魔法は cast("fire", 14) で使えます。'
        return outcome

    def begin_trial(self) -> None:
        self.release_input()
        self.attack_code, self.code = self.code, CodeBuffer()
        self.preview = False
        self.clear_result()

    def submit_boss_trial(self, game: Game, outcome: Outcome) -> None:
        battle = game.battle
        assert battle and battle.at_gate
        if not self.code.text.strip() or (outcome.error and outcome.error.kind == "実行環境エラー"):
            return
        if not outcome.error and outcome.analyzes_enemy:
            battle.analyzed = True
            if not outcome.output and not outcome.spells and not outcome.features:
                self.message = "敵を調べました。解答の回数は減りません。"
                return
        correct = game.answer_trial(outcome, self.code.text)
        if battle.at_gate:
            self.message = "もう一度、問題の書き方と期待する結果を確認しよう。"
            return
        if correct and outcome.spells:
            game.learning.apply_spell(outcome.spell_level)
        self.release_input()
        self.code = self.attack_code or CodeBuffer()
        self.attack_code = None
        self.message = battle.messages[0]
        if not correct:
            self.error = None
        if game.scene == Scene.RESULT:
            self.close()

    def shortcut(self, key: int, game: Game, *, modifiers: int = 0) -> None:
        self.slot %= game.spell_slot_count
        if key == pygame.K_F7:
            self.release_input()
            direction = -1 if modifiers & pygame.KMOD_SHIFT else 1
            self.slot = (self.slot + direction) % game.spell_slot_count
            self.preview = True
            self.preview_offset = 0
        elif key == pygame.K_F8:
            self.preview = False
            self.clear_result()
            if self.saved is None:
                self.message = "この枠には魔法がありません。"
                return
            self.code.anchor, self.code.caret = 0, len(self.code.text)
            self.insert(self.saved.source)
            self.message = "保存したコードを呼び出しました。"
        elif key == pygame.K_F9:
            self.release_input()
            self.preview = False
            self.clear_result()
            self.code.anchor, self.code.caret = 0, len(self.code.text)
            self.insert("")
            self.message = "編集中のコードをリセットしました。Ctrl+Z で戻せます。"
        elif key == pygame.K_F6:
            self.save_code(game)
        elif key == pygame.K_F5 and game.scene == Scene.BATTLE:
            self.preview = False
            outcome = self.evaluate(game)
            if game.battle and game.battle.at_gate:
                self.submit_boss_trial(game, outcome)
                return
            if outcome.error:
                return
            battle = game.battle
            analysis_cost = outcome.analysis_cost
            if battle and (target_error := battle.target_error(outcome.spells)):
                self.message = target_error
                return
            cost = self.cast_cost(game, outcome, self.castable_spells(game, outcome))
            if cost > game.player.mp:
                self.message = f"MP不足です。必要なMPは {cost} です。"
                return
            if battle is not None and outcome.analyzes_enemy:
                battle.analyzed = True
                if not outcome.output and outcome.spell is None and not outcome.features:
                    game.act(Action.ANALYZE, analysis_cost=analysis_cost)
                    self.message = "敵の情報を表示しました。敵も行動しました。"
                    return
            opened_shield = False
            if battle is not None and battle.trial is not None:
                if not game.answer_trial(outcome, self.code.text):
                    self.message = "まだ盾が外れません。問題にある出力や魔法の結果を確認しましょう。"
                    if battle.trial.skill == "str" and battle.trial.output_matches(outcome.output, battle.element):
                        self.message = "表示は合っています。数の8を str(8) で文字に変えましょう。"
                    elif not {battle.trial.skill, *battle.trial.also}.issubset(outcome.features):
                        self.message = "この問題で練習する書き方がまだ使われていません。左の例を確認しましょう。"
                    elif battle.trial.spell_power is None and outcome.spells:
                        self.message = "この問題では表示だけを行います。cast() の行を外しましょう。"
                    elif battle.trial.spell_targets:
                        self.message = "敵1に火、敵2に水を威力10で使いましょう。cast() の3つ目は敵の番号です。"
                    elif battle.trial.output is not None or battle.trial.show_enemy_element:
                        if not battle.trial.output_matches(outcome.output, battle.element):
                            self.message = "右の出力結果を、画面上の問題に書かれた文字・数・行数と見比べましょう。"
                    if outcome.analyzes_enemy:
                        game.act(Action.ANALYZE, analysis_cost=analysis_cost)
                    return
                self.release_input()
                self.code.seek(0)
                self.code.seek(len(self.code.text), selecting=True)
                self.code.replace("")
                if outcome.analyzes_enemy and not outcome.spells:
                    game.act(Action.ANALYZE, analysis_cost=analysis_cost)
                if battle.trial is not None:
                    self.message = "正解！ 次のコード問題に進みます。"
                    return
                opened_shield = True
                if outcome.spell is None:
                    self.message = ("正解！ 盾が外れ、分析したターンの反撃を防ぎました。" if outcome.analyzes_enemy
                                    else "正解！ 盾が外れました。次の反撃を1回防げます。")
                    return
            if not outcome.spells:
                if outcome.analyzes_enemy:
                    game.act(Action.ANALYZE, analysis_cost=analysis_cost)
                    self.message = "敵の情報を表示しました。敵も行動しました。"
                return
            summoned = outcome.spell_level == 7
            if game.act(outcome.spells, summoned=summoned, analysis_cost=analysis_cost,
                        function_count=outcome.function_count, efficient=outcome.efficient_cast, spell_output=outcome.output):
                game.learning.apply_spell(outcome.spell_level)
                name = outcome.spells[0].name if len(outcome.spells) == 1 else f"連続魔法 {len(outcome.spells)}回"
                if battle.at_gate:
                    self.begin_trial()
                    self.message = f"{battle.last_spell_damage} ダメージ！ 試練中は攻撃されません。"
                    return
                prefix = "召喚獣が援護！\n" if summoned else ""
                self.message = f"{prefix}{name}が発動。\n最終ダメージ {battle.last_spell_damage} / 消費MP {cost}"
            else:
                if outcome.analyzes_enemy:
                    game.act(Action.ANALYZE, analysis_cost=analysis_cost)
                self.message = battle.target_error(outcome.spells) or f"MP不足です。必要なMPは {cost} です。"
            if opened_shield:
                self.message = "正解！ 盾が外れました。\n" + self.message

    def save_code(self, game: Game) -> None:
        self.preview = False
        self.clear_result()
        source = self.code.text
        if not source.strip():
            self.message = "保存するコードを入力してください。"
            return
        spell = None
        if game.scene == Scene.BATTLE and game.battle is not None:
            spells = self.run_spell(game).spells
            if len(spells) == 1:
                spell = spells[0]
        try:
            self.storage.save_spell(self.slot, source, spell)
        except (OSError, StorageError):
            self.message = "コードを保存できませんでした。"
        else:
            self.refresh_spells()
            self.message = f"コードを保存枠 {self.slot + 1} に保存しました。"

    def insert(self, value: str) -> None:
        if not self.code.replace(value):
            self.message = "コードは UTF-8 で 8 KiB まで入力できます。"

    def key(self, key: int, modifiers: int, game: Game) -> None:
        self.modifiers = modifiers
        if self.preview and not self.composition and key in (pygame.K_LEFT, pygame.K_RIGHT):
            self.shortcut(pygame.K_F7, game, modifiers=pygame.KMOD_SHIFT if key == pygame.K_LEFT else 0)
            return
        if key == pygame.K_ESCAPE:
            self.close()
        elif key in (pygame.K_F5, pygame.K_F6, pygame.K_F7, pygame.K_F8, pygame.K_F9):
            if not self.composition:
                self.shortcut(key, game, modifiers=modifiers)
        elif key in (pygame.K_PAGEUP, pygame.K_PAGEDOWN) and not self.composition:
            direction = -1 if key == pygame.K_PAGEUP else 1
            if self.preview:
                self.scroll_preview(direction * PREVIEW_LINES)
            else:
                self.scroll_output(direction * OUTPUT_LINES)
        elif modifiers & (pygame.KMOD_CTRL | pygame.KMOD_GUI):
            self.clipboard_key(key, modifiers)
        elif not self.composition:
            if key in REPEAT_KEYS:
                if key == self.repeat_key:
                    return
                self.repeat_key = key
                self.repeat_ms = REPEAT_DELAY
            self.edit_key(key, bool(modifiers & pygame.KMOD_SHIFT))

    def clipboard_key(self, key: int, modifiers: int) -> None:
        code = self.code
        start, end = code.selection
        if key == pygame.K_a:
            code.anchor, code.caret = 0, len(code.text)
        elif key in (pygame.K_c, pygame.K_x) and start != end:
            try:
                pygame.scrap.put_text(code.text[start:end])
            except pygame.error:
                self.message = "クリップボードに書き込めませんでした。"
            else:
                if key == pygame.K_x:
                    self.insert("")
        elif key == pygame.K_v:
            try:
                self.insert(pygame.scrap.get_text())
            except pygame.error:
                self.message = "クリップボードから読み込めませんでした。"
        elif key in (pygame.K_z, pygame.K_y):
            code.history(redo=key == pygame.K_y or bool(modifiers & pygame.KMOD_SHIFT))

    def edit_key(self, key: int, selecting: bool) -> None:
        code = self.code
        if key in (pygame.K_LEFT, pygame.K_RIGHT):
            left = key == pygame.K_LEFT
            start, end = code.selection
            if not selecting and start != end:
                code.seek(start if left else end)
            else:
                code.seek(code.caret + (-1 if left else 1), selecting)
        elif key in (pygame.K_UP, pygame.K_DOWN):
            code.step_row(-1 if key == pygame.K_UP else 1, selecting)
        elif key in (pygame.K_HOME, pygame.K_END):
            start, end = code.current_line()
            code.seek(start if key == pygame.K_HOME else end, selecting)
        elif key in (pygame.K_BACKSPACE, pygame.K_DELETE):
            code.delete(key == pygame.K_BACKSPACE)
        elif key in (pygame.K_RETURN, pygame.K_KP_ENTER):
            if not code.newline():
                self.message = "コードは UTF-8 で 8 KiB まで入力できます。"
        elif key == pygame.K_TAB:
            if selecting:
                code.unindent()
            else:
                self.insert("    ")
