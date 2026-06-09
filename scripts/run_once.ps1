$ErrorActionPreference = "Stop"

$ProjectRoot = Split-Path -Parent $PSScriptRoot
$Env:PYTHONPATH = Join-Path $ProjectRoot "src"
$ConfigPath = Join-Path $ProjectRoot "config.json"

if (-not (Test-Path $ConfigPath)) {
  $ConfigPath = Join-Path $ProjectRoot "config.example.json"
}

python -m no_lose.runner $ConfigPath