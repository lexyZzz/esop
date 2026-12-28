$ErrorActionPreference = "Stop"
Set-Location -LiteralPath $PSScriptRoot
if (-not (Test-Path -LiteralPath ".venv\Scripts\python.exe")) {
    python -m venv .venv
    if ($LASTEXITCODE) {throw "Python environment creation failed"}
    .\.venv\Scripts\python.exe -m pip install -r requirements.txt
    if ($LASTEXITCODE) {throw "Dependency installation failed"}
}
if (-not (Test-Path -LiteralPath "lattice_v2.dll")) {
    .\.venv\Scripts\python.exe build.py
    if ($LASTEXITCODE) {throw "C++ build failed"}
}
if (-not (Test-Path -LiteralPath "public\app.js")) {
    npm.cmd ci
    if ($LASTEXITCODE) {throw "npm installation failed"}
    npm.cmd run build
    if ($LASTEXITCODE) {throw "Web build failed"}
}
.\.venv\Scripts\python.exe -m uvicorn main:app --host 127.0.0.1 --port 8043

