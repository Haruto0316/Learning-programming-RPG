"""Code Grimoire の起動入口。"""

import argparse
import multiprocessing
import os
from pathlib import Path
from tempfile import TemporaryDirectory

if __name__ == "__main__":
    multiprocessing.freeze_support()
    parser = argparse.ArgumentParser(description="Code Grimoire")
    parser.add_argument("--smoke-test", action="store_true", help="タイトル画面を1フレーム描画して終了")
    parser.add_argument("--dev-mode", action="store_true", help="開発者用のセーブデータで起動")
    args = parser.parse_args()
    os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

    import pygame

    from audio.music import Track
    from builder.engine import verify
    from builder.missions import FALLBACKS
    from builder.project import Projects
    from core.game import Scene
    from interpreter.quest_worker import execute_quest
    from interpreter.worker import execute
    from learning.api_source import API_SOURCES
    from learning.side_quests import QUESTS
    from ui.app import App

    app = App(dev_mode=args.dev_mode)
    if args.smoke_test:
        try:
            app.frame(0)
            for track in Track:
                app.music.update(track, 200)
                if app.music.track != track:
                    raise RuntimeError(f"BGM could not be played: {track.value}")
            outcome = execute('cast("fire", 14)')
            if outcome.spell is None:
                raise RuntimeError(outcome.error)
            analysis = execute("print(enemy)", enemy_analyzed=False)
            if not analysis.analyzes_enemy:
                raise RuntimeError(analysis.error)
            repeat = execute('for i in range(3):\n    cast("fire", 10)', 4)
            if len(repeat.spells) != 3:
                raise RuntimeError(repeat.error)
            targeted = execute('for target in [1, 2]:\n    cast("fire", 10, target)', 5)
            if tuple(spell.target for spell in targeted.spells) != (1, 2):
                raise RuntimeError(targeted.error or targeted.spells)
            custom = execute('def power(base, bonus=5):\n    return base + bonus\ncast("fire", power(15))', 6)
            if custom.spell is None or custom.spell.damage != 20:
                raise RuntimeError(custom.error or custom.spell)
            familiar = execute('class Fox:\n    def strike(self):\n        return 22\ncast("wind", Fox().strike())', 7)
            if familiar.spell is None or familiar.spell.damage != 22 or familiar.spell_level != 7:
                raise RuntimeError(familiar.error or familiar.spell)
            combined = execute('import math\nimport spell_math\ncast("water", math.isqrt(81) + spell_math.double(4))', 8)
            if combined.spell is None or combined.spell.damage != 17 or combined.spell_level != 8:
                raise RuntimeError(combined.error or combined.spell)
            side_task = QUESTS["canal-town"][2]
            side_result = execute_quest(side_task.answer, side_task, 3)
            if not side_result.passed:
                raise RuntimeError(side_result)
            if not all(page.lines() for page in set(API_SOURCES.values())):
                raise RuntimeError("ゲーム専用APIの実装を図鑑で読み込めませんでした。")
            reports = verify(tuple(enumerate(FALLBACKS)), preview=True)
            if len(reports) != len(FALLBACKS) + 1 or not reports[-1].passed:
                raise RuntimeError(reports)
            with TemporaryDirectory() as directory:
                Projects(Path(directory)).export(FALLBACKS)
            app.key(pygame.K_RETURN)
            app.frame(0)
            if app.game.scene != Scene.INTRO:
                raise RuntimeError("The illustrated opening did not start.")
            app.key(pygame.K_ESCAPE)
            app.frame(0)
            app.editor_key(pygame.K_F5, 0)
            if app.game.scene != Scene.TUTORIAL or app.tutorial_editor.output != "おはよう\n5\n旅に出よう\n":
                raise RuntimeError(app.tutorial_editor.error)
        finally:
            pygame.quit()
    else:
        app.run()
