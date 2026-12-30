function Assert-DndTutorialInventory3032 {
    $floor = & (Join-Path $PSScriptRoot 'Get-LootClientManifest3744.ps1')
    $client = Join-Path (Join-Path $env:DND_SOURCE_ROOT 'runtime') 'client/DungeonCrawler/Binaries/Win64/DungeonCrawler.exe'
    $actual = (Get-FileHash -LiteralPath $client -Algorithm SHA256).Hash.ToLowerInvariant()
    if ($actual -cne $floor.client.sha256) { throw 'Staged client differs from frozen 3744 candidate' }
    [pscustomobject]@{
        version = 3661
        coreVersion = 3652
        jewelerFeatureVersion = 3714
        parentSHA256 = 'f9fa01bbaa68d487b5c7d67b70d48677241927dfda39b27c33f92c280efed356'
        patchedSHA256 = $actual
    }
}
