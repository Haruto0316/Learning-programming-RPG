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
