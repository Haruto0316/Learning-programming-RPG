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
    & $Python -m scripts.prepare_windows
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    & $Python -m PyInstaller --noconfirm --onedir --windowed --name CodeGrimoire --distpath $DistPath --paths build/generated --add-data "data:data" --add-data "assets/music:assets/music" main.py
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
