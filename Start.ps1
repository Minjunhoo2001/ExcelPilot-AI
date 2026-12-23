$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
$python = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
if (-not (Test-Path $python)) { throw 'Run Install.ps1 first.' }
if (-not (Test-Path 'frontend\dist\index.html')) { throw 'Run Build.ps1 first.' }
# Same launcher as the packaged EXE; it binds an available loopback port
# before starting the server and never terminates another application's process.
& $python (Join-Path $PSScriptRoot 'desktop.py')
if ($LASTEXITCODE -ne 0) { throw 'ExcelPilot launcher stopped with an error.' }
