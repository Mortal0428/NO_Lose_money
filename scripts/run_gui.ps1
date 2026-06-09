$ErrorActionPreference = "Stop"

$ProjectRoot = Split-Path -Parent $PSScriptRoot
$Env:PYTHONPATH = Join-Path $ProjectRoot "src"

python -m no_lose.gui