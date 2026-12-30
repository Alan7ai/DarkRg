$ErrorActionPreference = 'Stop'
$manifest = Get-Content -Raw -LiteralPath (Join-Path $PSScriptRoot 'lower-floor-3744/native/manifest.json') | ConvertFrom-Json
if ($manifest.version -ne 3744 -or
    $manifest.client.path -cne 'runtime/lower-floor-3744/native/DungeonCrawler.exe' -or
    $manifest.client.parentSHA256 -cne '3f0a3811e84c0f0d7bcb0aac8f1387df9905dda94c7354b4fe1498bdb1e9ef29') {
    throw 'Unexpected 3744 native courier manifest'
}
$manifest
