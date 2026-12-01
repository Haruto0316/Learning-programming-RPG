"""実行するゲーム内容の識別子を開発版と配布版で共有する。"""

from functools import lru_cache
from hashlib import sha256
from pathlib import Path
import sys


@lru_cache(maxsize=1)
def content_revision() -> str:
    root = Path(__file__).resolve().parent
    if getattr(sys, "frozen", False):
        return (root / "content-revision.txt").read_text(encoding="ascii").strip()
    files = [root / "main.py", root / "content_revision.py"]
    for folder in ("audio", "builder", "core", "editor", "interpreter", "learning", "magic", "persistence", "ui", "world"):
        files.extend((root / folder).rglob("*.py"))
    files.extend((root / "data").rglob("*.json"))
    files.extend((root / "assets" / "music").glob("*.wav"))
    digest = sha256()
    for path in sorted(files):
        digest.update(path.relative_to(root).as_posix().encode("utf-8") + b"\0")
        body = path.read_bytes()
        if path.suffix in (".py", ".json"):
            body = body.replace(b"\r\n", b"\n")
        digest.update(sha256(body).digest())
    return digest.hexdigest()[:16]
