param(
    [string]$Python = "python",
    [string]$DistPath = "dist"
)

$ErrorActionPreference = "Stop"
$previousVideoDriver = $env:SDL_VIDEODRIVER
$previousAudioDriver = $env:SDL_AUDIODRIVER
Push-Location (Split-Path -Parent $PSScriptRoot)
try {
    New-Item -ItemType Directory -Force -Path build | Out-Null
    & $Python -c "from content_revision import content_revision; from pathlib import Path; Path('build/content-revision.txt').write_text(content_revision(), encoding='ascii')"
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    & $Python -m PyInstaller --noconfirm --onedir --windowed --name CodeGrimoire --distpath $DistPath --add-data "data:data" --add-data "assets/music:assets/music" --add-data "builder/runtime.py:builder" --add-data "builder/kingdom_view.py:builder" --add-data "interpreter/game_api.py:interpreter" --add-data "interpreter/evaluator.py:interpreter" --add-data "magic/spells.py:magic" --add-data "build/content-revision.txt:." main.py
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    $env:SDL_VIDEODRIVER = "dummy"
    $env:SDL_AUDIODRIVER = "dummy"
    $executable = Join-Path $DistPath 'CodeGrimoire\CodeGrimoire.exe'
    $smokeTest = Start-Process -FilePath $executable -ArgumentList '--smoke-test' -PassThru -Wait -WindowStyle Hidden
    if ($smokeTest.ExitCode -ne 0) { exit $smokeTest.ExitCode }
} finally {
    $env:SDL_VIDEODRIVER = $previousVideoDriver
    $env:SDL_AUDIODRIVER = $previousAudioDriver
    Pop-Location
}
