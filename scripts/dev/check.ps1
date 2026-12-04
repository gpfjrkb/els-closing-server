#requires -Version 7.0
$ErrorActionPreference = 'Stop'

$root = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
Set-Location $root

Write-Host '==> ruff check'
uv run ruff check .

Write-Host '==> ruff format --check'
uv run ruff format --check .

Write-Host '==> pytest'
uv run pytest
