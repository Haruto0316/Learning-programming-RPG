# 開発環境とWindows開発ビルド

Python 3.12を用意し、PowerShellでリポジトリのルートを開きます。仮想環境が既にあれば1行目は省略できます。

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest
.\scripts\build.ps1 -Python .\.venv\Scripts\python.exe
```

ビルドの出力先は `dist\CodeGrimoire\` です。フォルダー全体を保持し、`CodeGrimoire.exe` を起動します。PyInstallerの開発ビルドはWindows上で生成します。ビルドスクリプトは起動とタイトル画面の描画も確認します。

OneDriveなどで前回のビルド出力を置き換えられない場合は、`-DistPath .\dist\windows-dev` のように新しい出力先を指定できます。

ローカルで体験版のZIPを確認するときは、ビルド後に次を実行します。同じビルドからは同じ内容のZIPを作れます。

```powershell
.\.venv\Scripts\python.exe .\scripts\package_windows.py .\dist\CodeGrimoire .\dist\CodeGrimoire-Windows-playtest.zip
```

起動と動作確認の手順は [プレイテスト手順](docs/PLAYTEST.md) を参照してください。

日本語表示にはWindowsのBIZ UDゴシック、MSゴシック、游ゴシックの順に使用します。Windows以外では対応フォントを別途用意してください。

## 友人向けのWindowsテスト版

ゲーム本体を機械語に変換して配る場合は、64ビット版のPython 3.12と上の仮想環境を使い、新しいPowerShellで次の手順を実行します。初回はNuitkaがコンパイラなどのダウンロードを案内します。作業フォルダーにはソースから生成したファイルも置かれるので、共有するのは最後に検証したZIPだけです。

```powershell
$python = ".\.venv\Scripts\python.exe"
& $python -m pip install nuitka==4.4.3 ordered-set==4.1.0 zstandard==0.26.0
& $python -m scripts.prepare_windows
if ($LASTEXITCODE -ne 0) { throw "教材を準備できませんでした。" }
$work = Join-Path $env:TEMP "CodeGrimoire-native"
$runtime = & $python -c "import sys; print(sys.base_prefix)"
New-Item -ItemType Directory -Path $work -Force | Out-Null
Copy-Item -LiteralPath "$runtime\libs\python312.lib" -Destination "$work\libpython312.a"
$env:LDFLAGS = '-L' + $work.Replace('\','/')
$env:PYTHONPATH = (Resolve-Path -LiteralPath build/generated).Path
& $python -m nuitka --mode=standalone --mingw64 --windows-console-mode=disable --include-data-dir=data=data --include-data-dir=assets/music=assets/music --output-dir=$work --output-filename=CodeGrimoire.exe main.py
if ($LASTEXITCODE -ne 0) { throw "ビルドに失敗しました。" }
Copy-Item -Path "$runtime\vcruntime140*.dll" -Destination "$work\main.dist"
Copy-Item -LiteralPath "$runtime\DLLs\libffi-8.dll","$runtime\DLLs\libcrypto-3-x64.dll","$runtime\DLLs\libssl-3-x64.dll" -Destination "$work\main.dist" -ErrorAction Stop
& $python scripts/package_windows.py "$work\main.dist" dist/CodeGrimoire-Playtest.zip
if ($LASTEXITCODE -ne 0) { throw "ZIPの作成に失敗しました。" }
& $python scripts/verify_windows.py dist/CodeGrimoire-Playtest.zip
```

プレイヤーは図鑑の「実装を見る」で教材用の抜粋を読めます。王国の復旧で書き出す自作RPGには、プレイヤーが書いたコードと自作RPG用のひな形が入ります。配布先のPCで動くプログラムは解析される可能性があります。
