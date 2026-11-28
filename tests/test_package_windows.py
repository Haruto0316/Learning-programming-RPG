from zipfile import ZipFile

import pytest

from scripts.package_windows import package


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
        assert archive.testzip() is None
        assert archive.read("CodeGrimoire/CodeGrimoire.exe") == b"test"
        assert archive.read("CodeGrimoire/_internal/sample.dll") == b"runtime"
        assert "すべて展開" in archive.read("CodeGrimoire/PLAYTEST.md").decode()
        assert "CodeGrimoire/THIRD_PARTY_LICENSES.md" in archive.namelist()
        assert "_internal/sample.dll" in archive.read("CodeGrimoire/BUNDLED_FILES.txt").decode()

    with pytest.raises(ValueError, match="ビルドフォルダーの外"):
        package(build, build / "invalid.zip")
