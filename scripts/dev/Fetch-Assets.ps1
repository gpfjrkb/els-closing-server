#requires -Version 7.0
[CmdletBinding()]
param(
    [string]$Manifest = (Join-Path $PSScriptRoot '..\..\assets\manifest.json'),
    [Parameter(Mandatory = $true)]
    [string]$Source,
    [string]$Destination = (Join-Path $PSScriptRoot '..\..')
)

$ErrorActionPreference = 'Stop'

if (-not (Test-Path -LiteralPath $Manifest)) {
    throw "未找到资产清单：$Manifest"
}

$document = Get-Content -LiteralPath $Manifest -Raw | ConvertFrom-Json
if ($document.version -ne 1) {
    throw "不支持的资产清单版本：$($document.version)"
}

$sourceRoot = (Resolve-Path -LiteralPath $Source).Path
$destinationRoot = [IO.Path]::GetFullPath($Destination)
$entries = @($document.entries)
if ($entries.Count -eq 0) {
    throw '资产清单为空，拒绝继续'
}

# 先全部校验，再落盘；任何一项不符就中止。
$verified = foreach ($entry in $entries) {
    if ([string]::IsNullOrWhiteSpace($entry.path)) {
        throw '资产清单存在空路径'
    }
    $sourcePath = Join-Path $sourceRoot $entry.path
    if (-not (Test-Path -LiteralPath $sourcePath -PathType Leaf)) {
        throw "缺少资产：$($entry.path)"
    }
    $file = Get-Item -LiteralPath $sourcePath
    if ($file.Length -ne [long]$entry.size) {
        throw "大小不符：$($entry.path)（期望 $($entry.size)，实际 $($file.Length)）"
    }
    $hash = (Get-FileHash -LiteralPath $sourcePath -Algorithm SHA256).Hash.ToLowerInvariant()
    if ($hash -ne $entry.sha256.ToLowerInvariant()) {
        throw "sha256 不符：$($entry.path)"
    }
    [pscustomobject]@{
        Source = $sourcePath
        Target = Join-Path $destinationRoot $entry.path
        Path = $entry.path
    }
}

foreach ($item in $verified) {
    $parent = Split-Path -Parent $item.Target
    if (-not (Test-Path -LiteralPath $parent)) {
        New-Item -ItemType Directory -Path $parent -Force | Out-Null
    }
    Copy-Item -LiteralPath $item.Source -Destination $item.Target -Force
    Write-Host "已落盘：$($item.Path)"
}

Write-Host "完成：$($verified.Count) 个文件"
