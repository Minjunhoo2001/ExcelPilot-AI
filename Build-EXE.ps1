$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
$python = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
if (-not (Test-Path $python)) { throw 'Run Install.ps1 first.' }
if (-not (Test-Path 'frontend\dist\index.html')) { throw 'Run Build.ps1 first.' }
# Packaging dependencies are separate from normal runtime.
& $python -m pip install 'pyinstaller>=6.11,<7'
if ($LASTEXITCODE -ne 0) { throw 'PyInstaller installation failed.' }
$assets = (Join-Path $PSScriptRoot 'frontend\dist') + ';frontend/dist'
$entry = Join-Path $PSScriptRoot 'desktop.py'
& $python -m PyInstaller --noconfirm --onedir --console --name ExcelPilotAI --distpath release --workpath build-exe --specpath build-exe --paths $PSScriptRoot --add-data $assets --collect-submodules uvicorn --collect-submodules scipy.special --collect-submodules scipy.stats --exclude-module scipy.stats.tests --exclude-module scipy.special.tests $entry
if ($LASTEXITCODE -ne 0) { throw 'EXE build failed.' }
$exe = Join-Path $PSScriptRoot 'release\ExcelPilotAI\ExcelPilotAI.exe'
if (-not (Test-Path $exe)) { throw 'EXE output missing.' }
Write-Host "Built: $exe" -ForegroundColor Green
Write-Host 'Distribute the ENTIRE release\ExcelPilotAI directory, not just the EXE. Run the EXE to verify before sharing.'
