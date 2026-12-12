from zipfile import ZipFile

import pytest

from scripts.package_windows import package
from scripts.verify_windows import inspect_package


@pytest.mark.parametrize("name", ["interpreter/evaluator.py", "spells.PY", "project.json", ".git/config", ".env.local"])
def test_excludes_sources_and_local_files(tmp_path, name):
    build = tmp_path / "build"
    runtime = build / "_internal"
    runtime.mkdir(parents=True)
    (build / "CodeGrimoire.exe").write_bytes(b"test")
    source = runtime / name
    source.parent.mkdir(parents=True, exist_ok=True)
    source.write_bytes(b"private")
    output = tmp_path / "playtest.zip"
    with pytest.raises(ValueError, match="配布対象外"):
        package(build, output)
    assert not output.exists()
    with ZipFile(output, "w") as archive:
        archive.writestr(f"CodeGrimoire/{name}", "private")
    with ZipFile(output) as archive, pytest.raises(ValueError, match="配布対象外"):
        inspect_package(archive)


def test_package_includes_runtime_and_instructions_with_stable_bytes(tmp_path):
    build = tmp_path / "build"
    runtime = build / "_internal"
    runtime.mkdir(parents=True)
    (build / "CodeGrimoire.exe").write_bytes(b"test")
    (runtime / "sample.dll").write_bytes(b"runtime")
    first = tmp_path / "first.zip"
    second = tmp_path / "second.zip"
    package(build, first)
    package(build, second)
    assert first.read_bytes() == second.read_bytes()
    with ZipFile(first) as archive:
        inspect_package(archive)
        assert archive.testzip() is None
        assert archive.read("CodeGrimoire/CodeGrimoire.exe") == b"test"
        assert archive.read("CodeGrimoire/_internal/sample.dll") == b"runtime"
        assert "すべて展開" in archive.read("CodeGrimoire/PLAYTEST.md").decode()
        assert "CodeGrimoire/THIRD_PARTY_LICENSES.md" in archive.namelist()
        assert "_internal/sample.dll" in archive.read("CodeGrimoire/BUNDLED_FILES.txt").decode()

    with pytest.raises(ValueError, match="ビルドフォルダーの外"):
        package(build, build / "invalid.zip")

    with ZipFile(second, "a") as archive:
        archive.writestr("CodeGrimoire/missing-from-inventory.txt", "extra")
    with ZipFile(second) as archive, pytest.raises(ValueError, match="ファイル一覧"):
        inspect_package(archive)
