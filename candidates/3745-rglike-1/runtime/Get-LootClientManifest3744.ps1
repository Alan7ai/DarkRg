$ErrorActionPreference = 'Stop'
$manifest = Get-Content -Raw -LiteralPath (Join-Path $PSScriptRoot 'lower-floor-3744/native/manifest.json') | ConvertFrom-Json
if ($manifest.version -ne 3744 -or
    $manifest.client.path -cne 'runtime/lower-floor-3744/native/DungeonCrawler.exe' -or
    $manifest.client.parentSHA256 -cne '832842b2a160cb2ebeb5adbbee913545a30aec76ee0410b23fa8066114ea9a52') {
    throw 'Unexpected 3744 native courier manifest'
}
$manifest
