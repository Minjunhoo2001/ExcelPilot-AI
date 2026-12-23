$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
Write-Host 'ExcelPilot AI v1.0.0 | Setup' -ForegroundColor Green
if (-not (Test-Path '.venv\Scripts\python.exe')) {
    if (Get-Command py -ErrorAction SilentlyContinue) {
        py -3.12 -m venv .venv
        if ($LASTEXITCODE -ne 0) { py -3.11 -m venv .venv }
        if ($LASTEXITCODE -ne 0) { py -3 -m venv .venv }
    } elseif (Get-Command python -ErrorAction SilentlyContinue) {
        python -m venv .venv
    } else { throw 'Python 3.11 or 3.12 is required.' }
    if ($LASTEXITCODE -ne 0) { throw 'Could not create Python virtual environment.' }
}
& '.venv\Scripts\python.exe' -m pip install -r backend/requirements.txt
if ($LASTEXITCODE -ne 0) { throw 'Python dependency installation failed.' }
if (-not (Test-Path 'frontend\dist\index.html')) {
    & "$PSScriptRoot\Build.ps1"
}
& '.venv\Scripts\python.exe' -m unittest discover -s backend/tests -v
if ($LASTEXITCODE -ne 0) { throw 'Backend tests failed.' }
Write-Host 'Setup complete. Run Start.ps1.' -ForegroundColor Green
