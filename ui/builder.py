"""制作画面のファイル切り替え、テスト、履歴、書き出し。"""

from copy import deepcopy
from pathlib import Path

from builder.engine import Report, verify
from builder.missions import FALLBACKS, LEARNING_STEPS, MISSIONS
from builder.project import Projects
from editor.buffer import CodeBuffer
from interpreter.evaluator import Outcome
from persistence.storage import Storage, StorageError
from ui.spell_input import SpellInput


class Builder:
    def __init__(self, storage: Storage) -> None:
        self.store = Projects(storage.save_path.parent, revision=storage.content_revision)
        self.editor = SpellInput(storage)
        self.project = None
        self.index = 0
        self.hint = 0
        self.history_index = -1

    @property
    def complete(self) -> bool:
        return self.project is not None and all(module.accepted is not None for module in self.project.modules)

    def open(self, level: int) -> None:
        self.project = None
        self.editor.clear_result()
        try:
            self.project = self.store.load()
        except (OSError, StorageError) as error:
            self.editor.message = f"制作データを開けません。{error}" if isinstance(error, StorageError) else "制作データを開けません。"
        else:
            self.select(0, level)

    def select(self, index: int, level: int) -> bool:
        if self.project is None or not self.finish_edit():
            return False
        self.index = index
        self.hint = 0
        self.history_index = -1
        source = self.project.modules[index].draft
        mission = MISSIONS[index]
        self.editor.code = CodeBuffer(source)
        if source == mission.starter and not source.startswith("\n"):
            first_blank = next((line for line in source.splitlines(keepends=True) if line.endswith(" \n")), None)
            if first_blank is not None:
                self.editor.code.seek(source.index(first_blank) + len(first_blank) - 1)
        self.editor.clear_result()
        if level >= mission.level:
            self.editor.start(load_saved=False)
        else:
            self.editor.message = "対応する章のマップで「練習」の問題に合格すると書けます。"
        return True

    def finish_edit(self) -> bool:
        if self.editor.active:
            if not self.persist():
                return False
            self.editor.close()
        return True

    def persist(self, *, passed: bool = False) -> bool:
        if self.project is None:
            return False
        candidate = deepcopy(self.project)
        candidate.update(self.index, self.editor.code.text, passed=passed)
        if candidate != self.project:
            try:
                self.store.save(candidate)
            except (OSError, StorageError) as error:
                self.editor.clear_result()
                self.editor.message = str(error) if isinstance(error, StorageError) else "制作コードを保存できませんでした。"
                return False
            self.project = candidate
        return True

    def show(self, report: Report) -> None:
        self.editor.show_result(Outcome(output=report.output, error=report.error))
        self.editor.message = report.summary

    def sources(self, level: int) -> tuple[str, ...]:
        assert self.project is not None
        return tuple(module.accepted if module.accepted is not None and level >= MISSIONS[index].level
                     else FALLBACKS[index] for index, module in enumerate(self.project.modules))

    def test(self, level: int) -> None:
        sources = list(self.sources(level))
        sources[self.index] = self.editor.code.text
        reports = verify(tuple(enumerate(sources)), preview=True, level=level, draft_index=self.index)
        failure = next((report for report in reports if not report.passed), None)
        if self.persist(passed=failure is None):
            self.show(failure if failure is not None else reports[self.index])

    def preview(self, level: int, *, export: bool = False) -> Path | None:
        if self.project is None:
            return None
        modules = self.project.modules
        if export and any(module.accepted is None or level < mission.level for module, mission in zip(modules, MISSIONS)):
            self.editor.clear_result()
            self.editor.message = f"{len(MISSIONS)}つの制作ミッションに合格すると書き出せます。"
            return None
        sources = self.sources(level)
        reports = verify(tuple(enumerate(sources)), preview=True, level=len(LEARNING_STEPS))
        if len(reports) != len(MISSIONS) + 1 or not reports[-1].passed:
            self.show(next(report for report in reports if not report.passed))
            return None
        self.show(reports[-1])
        if not export:
            return None
        try:
            path = self.store.export(sources)
        except (OSError, StorageError):
            self.editor.message = "ZIPを書き出せませんでした。"
            return None
        self.editor.message = "ZIPを書き出しました。展開したフォルダーで python main.py を実行すると遊べます。"
        self.editor.output = f"projects/exports\n{path.name}"
        return path

    def restore_history(self) -> None:
        assert self.project is not None
        history = self.project.modules[self.index].history
        self.editor.clear_result()
        if not history:
            self.editor.message = "このファイルには保存履歴がありません。"
            return
        self.history_index = (self.history_index + 1) % len(history)
        self.editor.code.anchor, self.editor.code.caret = 0, len(self.editor.code.text)
        self.editor.insert(history[self.history_index])
        self.editor.message = f"履歴 {self.history_index + 1} / {len(history)} を開きました。"
