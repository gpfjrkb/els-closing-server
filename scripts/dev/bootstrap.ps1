#requires -Version 7.0
$ErrorActionPreference = 'Stop'

$root = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
Set-Location $root

if (-not (Get-Command uv -ErrorAction SilentlyContinue)) {
    throw '未找到 uv，请先安装：https://docs.astral.sh/uv/'
}

Write-Host '==> 同步依赖'
uv sync --dev

Write-Host '==> 安装 pre-commit hooks'
uv run pre-commit install

Write-Host '==> 运行检查'
uv run ruff check .
uv run ruff format --check .
uv run pytest
