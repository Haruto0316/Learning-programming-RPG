"""コードの編集、選択、行内のカーソル位置を管理する。"""

from dataclasses import dataclass, field

from interpreter.evaluator import SOURCE_LIMIT

type Snapshot = tuple[str, int, int]


@dataclass
class CodeBuffer:
    text: str = ""
    caret: int = 0
    anchor: int = 0
    undo_stack: list[Snapshot] = field(default_factory=list)
    redo_stack: list[Snapshot] = field(default_factory=list)

    @property
    def selection(self) -> tuple[int, int]:
        return min(self.caret, self.anchor), max(self.caret, self.anchor)

    def replace(self, value: str) -> bool:
        if len(value) > SOURCE_LIMIT:
            return False
        value = value.replace("\r\n", "\n").replace("\r", "\n").replace("\t", "    ")
        value = "".join(char for char in value if char == "\n" or char.isprintable())
        start, end = self.selection
        new = self.text[:start] + value + self.text[end:]
        try:
            if len(new.encode("utf-8")) > SOURCE_LIMIT:
                return False
        except UnicodeError:
            return False
        if new != self.text:
            self.undo_stack.append((self.text, self.caret, self.anchor))
            del self.undo_stack[:-64]
            self.redo_stack.clear()
        self.text = new
        self.caret = self.anchor = start + len(value)
        return True

    def seek(self, position: int, selecting: bool = False) -> None:
        self.caret = max(0, min(position, len(self.text)))
        if not selecting:
            self.anchor = self.caret

    def current_line(self) -> tuple[int, int]:
        start = self.text.rfind("\n", 0, self.caret) + 1
        end = self.text.find("\n", self.caret)
        return start, len(self.text) if end == -1 else end

    def step_row(self, offset: int, selecting: bool) -> None:
        start, end = self.current_line()
        if offset < 0 and start:
            target_end = start - 1
            target_start = self.text.rfind("\n", 0, target_end) + 1
        elif offset > 0 and end < len(self.text):
            target_start = end + 1
            target_end = self.text.find("\n", target_start)
            if target_end == -1:
                target_end = len(self.text)
        else:
            return
        self.seek(min(target_start + self.caret - start, target_end), selecting)

    def newline(self) -> bool:
        start, end = self.current_line()
        row = self.text[start:end]
        indent = min(len(row) - len(row.lstrip(" ")), self.caret - start)
        statement = self.text[start:self.caret].strip()
        if statement.endswith(":") and statement.startswith(("def ", "if ", "elif ", "else:", "try:", "except ")):
            indent += 4
        return self.replace("\n" + " " * indent)

    def unindent(self) -> None:
        start, end = self.current_line()
        row = self.text[start:end]
        amount = min(4, len(row) - len(row.lstrip(" ")))
        if amount:
            position = max(start, self.caret - amount)
            self.anchor, self.caret = start, start + amount
            self.replace("")
            self.seek(position)

    def delete(self, backwards: bool) -> None:
        if self.caret == self.anchor:
            self.anchor = self.caret - 1 if backwards and self.caret else self.caret
            if not backwards and self.caret < len(self.text):
                self.anchor = self.caret + 1
        self.replace("")

    def history(self, redo: bool = False) -> None:
        source = self.redo_stack if redo else self.undo_stack
        target = self.undo_stack if redo else self.redo_stack
        if source:
            target.append((self.text, self.caret, self.anchor))
            self.text, self.caret, self.anchor = source.pop()
