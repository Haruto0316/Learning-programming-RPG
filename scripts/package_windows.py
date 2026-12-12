"""既存のWindowsビルドをローカル検証用のZIPにまとめる。"""

import argparse
from pathlib import Path, PurePosixPath
from shutil import copyfileobj
from tempfile import NamedTemporaryFile
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
PREFIX = "CodeGrimoire"


def check_distribution_file(path: PurePosixPath) -> None:
    if (path.suffix.lower() in {".py", ".pyw", ".pyc", ".pyo", ".pyi", ".spec", ".pdb", ".key", ".pem"}
            or any(part.lower() in {".git", ".venv", "__pycache__"} for part in path.parts)
            or path.name.lower().startswith(".env")
            or path.name.lower() in {"save.json", "save.backup.json", "autosave.json", "autosave.backup.json",
                                     "settings.json", "spells.json", "project.json", "developer_answers.md"}):
        raise ValueError(f"配布対象外のファイルがあります。{path}")


def package(build: Path, output: Path) -> None:
    build = build.resolve()
    output = output.resolve()
    if output.is_relative_to(build):
        raise ValueError("ZIPの保存先はビルドフォルダーの外を指定してください。")
    if not (build / "CodeGrimoire.exe").is_file() or not (
        (build / "_internal").is_dir() or (build / "python312.dll").is_file()
    ):
        raise ValueError("CodeGrimoire.exe と実行に必要なファイルが入ったフォルダーを指定してください。")

    files = {}
    for source in build.rglob("*"):
        if source.is_symlink() or source.is_junction():
            raise ValueError(f"リンクはZIPに含められません。{source}")
        if source.is_file():
            name = source.relative_to(build).as_posix()
            check_distribution_file(PurePosixPath(name))
            files[name] = source

    files.update({
        "PLAYTEST.md": ROOT / "docs" / "PLAYTEST.md",
        "THIRD_PARTY_LICENSES.md": ROOT / "THIRD_PARTY_LICENSES.md",
    })
    files.pop("BUNDLED_FILES.txt", None)
    inventory = "\n".join(sorted(files)) + "\n"
    output.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with NamedTemporaryFile(dir=output.parent, delete=False) as stream:
            temporary = Path(stream.name)
        with ZipFile(temporary, "w") as archive:
            for name, source in sorted(files.items()):
                member = zip_member(name)
                with source.open("rb") as incoming, archive.open(member, "w") as outgoing:
                    copyfileobj(incoming, outgoing)
            archive.writestr(zip_member("BUNDLED_FILES.txt"), inventory)
        temporary.replace(output)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def zip_member(name: str) -> ZipInfo:
    member = ZipInfo(f"{PREFIX}/{name}")
    member.create_system = 3
    member.external_attr = 0o100644 << 16
    member.compress_type = ZIP_DEFLATED
    return member


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("build", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    package(args.build, args.output)
    print(args.output.resolve())


if __name__ == "__main__":
    main()
