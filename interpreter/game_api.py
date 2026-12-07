"""ゲーム専用モジュールの小さな実装。"""


def boost(base: int, bonus: int) -> int:
    return base + bonus


def double(number: int) -> int:
    return number * 2


class VirtualRecord:
    def __init__(self) -> None:
        self.text: str | None = None

    def write(self, text: str) -> None:
        self.text = text

    def read(self) -> str:
        if self.text is None:
            raise FileNotFoundError("まだ記録がありません。")
        return self.text
