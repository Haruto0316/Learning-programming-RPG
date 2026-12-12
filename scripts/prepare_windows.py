"""配布版で表示する教材と、自作RPG用のひな形だけをビルド時に収集する。"""

from pathlib import Path

from content_revision import content_revision
from learning.api_source import API_SOURCES


ROOT = Path(__file__).resolve().parents[1]


def prepare(destination: Path) -> None:
    pages = {page.title: page.lines() for page in API_SOURCES.values()}
    templates = {name: (ROOT / "builder" / name).read_bytes() for name in ("runtime.py", "kingdom_view.py")}
    destination.mkdir(parents=True, exist_ok=True)
    (destination / "play_materials.py").write_text(
        f"REVISION = {content_revision()!r}\nPAGES = {pages!r}\nTEMPLATES = {templates!r}\n", encoding="utf-8"
    )


if __name__ == "__main__":
    prepare(ROOT / "build" / "generated")
