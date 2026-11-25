"""Code Grimoire の起動入口。"""

import argparse
import multiprocessing
import os

if __name__ == "__main__":
    multiprocessing.freeze_support()
    parser = argparse.ArgumentParser(description="Code Grimoire")
    parser.add_argument("--smoke-test", action="store_true", help="タイトル画面を1フレーム描画して終了")
    args = parser.parse_args()
    os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

    import pygame

    from interpreter.worker import execute
    from ui.app import App

    app = App()
    if args.smoke_test:
        try:
            app.frame(0)
            outcome = execute('print("Fire")')
            if outcome.spell is None:
                raise RuntimeError(outcome.error)
        finally:
            pygame.quit()
    else:
        app.run()
