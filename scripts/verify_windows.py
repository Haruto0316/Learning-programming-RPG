"""配布用ZIPを確認し、別フォルダーに展開して起動テストを行う。"""

import argparse
import hashlib
import os
from pathlib import Path, PurePosixPath
import subprocess
from tempfile import TemporaryDirectory
from zipfile import ZipFile

if __package__:
    from .package_windows import check_distribution_file
else:
    from package_windows import check_distribution_file


FOLDER = "CodeGrimoire"
INVENTORY = f"{FOLDER}/BUNDLED_FILES.txt"
EXECUTABLE = f"{FOLDER}/CodeGrimoire.exe"


def inspect_package(archive: ZipFile) -> None:
    names = archive.namelist()
    for name in names:
        path = PurePosixPath(name)
        check_distribution_file(path)
        if (path.as_posix() != name or len(path.parts) < 2 or path.parts[0] != FOLDER
                or ".." in path.parts or "\\" in name or ":" in name
                or any(part.endswith((" ", ".")) for part in path.parts)):
            raise ValueError(f"配布ZIPのファイル名が不正です。{name}")
    if len(names) != len({name.casefold() for name in names}):
        raise ValueError("配布ZIPに同じ名前のファイルがあります。")
    required = (EXECUTABLE, INVENTORY, f"{FOLDER}/PLAYTEST.md", f"{FOLDER}/THIRD_PARTY_LICENSES.md")
    runtime = f"{FOLDER}/python312.dll" in names or any(name.startswith(f"{FOLDER}/_internal/") for name in names)
    if not all(name in names for name in required) or not runtime:
        raise ValueError("配布ZIPに起動ファイルか同梱資料が足りません。")
    listed = archive.read(INVENTORY).decode("utf-8").splitlines()
    bundled = sorted(name.removeprefix(f"{FOLDER}/") for name in names if name != INVENTORY)
    if listed != bundled:
        raise ValueError("配布ZIPの同梱ファイル一覧が実際の内容と一致しません。")
    if corrupt := archive.testzip():
        raise ValueError(f"配布ZIPに壊れたファイルがあります。{corrupt}")


def verify_package(path: Path) -> None:
    with TemporaryDirectory(prefix="code-grimoire-qa-") as directory:
        root = Path(directory)
        with ZipFile(path) as archive:
            inspect_package(archive)
            archive.extractall(root)

        windows = Path(os.environ["SystemRoot"])
        env = dict(os.environ, PATH=os.pathsep.join((str(windows / "System32"), str(windows))),
                   SDL_VIDEODRIVER="dummy", SDL_AUDIODRIVER="dummy", LOCALAPPDATA=str(root / "player-data"))
        for name in ("PYTHONHOME", "PYTHONPATH"):
            env.pop(name, None)
        # 実行ファイルと違う作業フォルダーから起動しても、同梱素材を見つけられるか確認する。
        subprocess.run([str(root / EXECUTABLE), "--smoke-test"], cwd=root, env=env,
                       check=True, timeout=90, creationflags=subprocess.CREATE_NO_WINDOW)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("zip", type=Path)
    path = parser.parse_args().zip
    verify_package(path)
    with path.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    print(f"配布ZIPの展開と起動を確認しました。SHA-256 {digest}")


if __name__ == "__main__":
    main()
