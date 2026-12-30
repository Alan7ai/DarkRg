param([string]$EngineRoot = $env:DND_ENGINE_ROOT)

$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName PresentationCore
$root = (Resolve-Path -LiteralPath "$PSScriptRoot/../..").Path
$fonts = Join-Path $EngineRoot 'Content/Slate/Fonts'
$latin = [Windows.Media.GlyphTypeface]::new([uri](Join-Path $fonts 'Roboto-Bold.ttf'))
$fallback = [Windows.Media.GlyphTypeface]::new([uri](Join-Path $fonts 'DroidSansFallback.ttf'))
$python = Join-Path $EngineRoot 'Binaries/ThirdParty/Python3/Win64/python.exe'
$layout = & $python -B "$root/tests/choice_access/layout.py" | ConvertFrom-Json -AsHashtable
if ($LASTEXITCODE -ne 0) { throw 'Unable to inspect the authored layout' }
$director = Get-Content -LiteralPath "$root/ue/director.py" -Raw -Encoding UTF8
$samples = node "$root/tests/choice_access/samples.cjs" | ConvertFrom-Json
if ($LASTEXITCODE -ne 0) { throw 'Unable to read local card samples' }

function Read-Box([string]$Name) {
    if (!$layout.ContainsKey($Name) -or $layout[$Name].type -ne 'TextBlock') {
        throw "Missing caption $Name"
    }
    $item = $layout[$Name]
    [pscustomobject]@{ Width = $item.size[0]; Height = $item.size[1]; Font = $item.font }
}

function Read-PanelScale([string]$Name, $View) {
    $size = $layout[$Name + 'Size']
    $anchors = $layout[$Name + 'Scale'].anchors
    $availableWidth = $View.Width * ($anchors[1][0] - $anchors[0][0])
    $availableHeight = $View.Height * ($anchors[1][1] - $anchors[0][1])
    [Math]::Min([double]$View.Dpi, [Math]::Min($availableWidth / $size.width, $availableHeight / $size.height))
}

$advance = @{}
function Measure-Advance([string]$Text) {
    $width = 0.0
    foreach ($character in $Text.ToCharArray()) {
        if (!$advance.ContainsKey($character)) {
            $code = [int]$character
            $face = @($latin, $fallback).Where({$_.CharacterToGlyphMap.ContainsKey($code)}, 'First')[0]
            if (!$face) { throw ('No font reference glyph U+{0:X4}' -f $code) }
            $advance[$character] = $face.AdvanceWidths[$face.CharacterToGlyphMap[$code]]
        }
        $width += $advance[$character]
    }
    $width
}

function Split-LegalLines([string]$Text, [double]$Width) {
    $line = $Text.Trim()
    while ((Measure-Advance $line) -gt $Width) {
        $cut = 0
        for ($i = 1; $i -lt $line.Length; $i++) {
            $left = [string]$line[$i - 1]
            $right = [string]$line[$i]
            if ($right -match '[，。%、）！？；：…]' -or $left -match '[（(+−-]') { continue }
            if ($left -match '\S' -and $right -match '\S' -and $left -match '[\x21-\x7e]' -and $right -match '[\x21-\x7e]') { continue }
            if ((Measure-Advance $line.Substring(0, $i).TrimEnd()) -le $Width) { $cut = $i }
        }
        if (!$cut) { throw "Unable to wrap '$line' without splitting punctuation or a Latin token" }
        $line.Substring(0, $cut).TrimEnd()
        $line = $line.Substring($cut).TrimStart()
    }
    $line
}

$roomCount = @($samples.cards.Where({$_.Kind -eq 'room'}).Title | Sort-Object -Unique).Count
$bossRoomCount = @($samples.cards.Where({$_.Kind -eq 'bossRoom'}).Title | Sort-Object -Unique).Count
$consumableCount = $samples.cards.Where({$_.Kind -eq 'consumable'}).Count
$traitIds = @($samples.traitTotals.Id | Sort-Object -Unique)
$cumulative = $samples.traitTotals.Where({$_.PreviousPicks -gt 0})
if ($roomCount -ne 36 -or $bossRoomCount -ne 3 -or $traitIds.Count -ne 10 -or $consumableCount -ne 35) {
    throw 'Expected the current 36 regular-room, 3 boss-room, 10-boon, 35-consumable coverage'
}

$rewardDetail = Read-Box 'Detail1'
$mapDetail = Read-Box 'MapDetail1'
$objective = Read-Box 'ObjectiveText'
$mapCards = $samples.cards.Where({$_.Kind -in @('room', 'bossRoom')})
$rewardDetails = $samples.cards.Where({$_.Kind -notin @('room', 'bossRoom')}).Detail | Where-Object { $_ } | Sort-Object -Unique
$mapDetails = @($mapCards.Detail) + @($samples.traitTotals.AfterPick) + @($samples.traitTotals.BossAfterPick) |
    Where-Object { $_ } | Sort-Object -Unique
$bossTotals = @($samples.traitTotals.BossAfterPick | Where-Object { $_ })
if (!($mapDetails -match '选后累计') -or !$bossTotals.Count -or
    @($bossTotals | Where-Object { ($_ -split '\r?\n').Count -ne 3 -or $_ -notmatch '\n击败后每格刷新 \+2$' }).Count) {
    throw 'Expected three-line boss samples with the projected total and extra refresh caption'
}
$objectives = @($samples.objectives) + @(
    [regex]::Matches($director, "'[\p{IsCJKUnifiedIdeographs}][\p{IsCJKUnifiedIdeographs} A-Za-z·]+[\p{IsCJKUnifiedIdeographs}]'") |
        ForEach-Object { $_.Value.Trim("'") } |
        Where-Object { $_ -match '确认|返回|撤离|恢复|入包|搜刮|目标|进入' }
) | Sort-Object -Unique

$scales = foreach ($view in $samples.viewports) {
    @{
        View = $view.Label
        Card = Read-PanelScale 'ChoicesPanel' $view
        Status = Read-PanelScale 'ProgressPanel' $view
    }
}
function Measure-Details($Box, [string[]]$Details, $Case, [string]$Kind) {
    $cardPixels = $Box.Font * 96 / 72 * $Case.Card
    $cardPixels = [Math]::Max($cardPixels, [Math]::Round($cardPixels))
    $lineWidth = $Box.Width * $Case.Card / $cardPixels
    $maxLines = 0
    foreach ($text in $Details) {
        $lines = @($text -split '\r?\n' | ForEach-Object { Split-LegalLines $_ $lineWidth })
        if ($lines.Count -gt $maxLines) { $maxLines = $lines.Count }
        if ($lines.Count * $cardPixels * $latin.Height -gt $Box.Height * $Case.Card) {
            throw "$Kind detail clips at $($Case.View): $text"
        }
    }
    $maxLines
}

foreach ($case in $scales) {
    $rewardLines = Measure-Details $rewardDetail $rewardDetails $case 'Reward'
    $mapLines = Measure-Details $mapDetail $mapDetails $case 'Map'
    $statusPixels = $objective.Font * 96 / 72 * $case.Status
    $statusPixels = [Math]::Max($statusPixels, [Math]::Round($statusPixels))
    $widest = $objectives | ForEach-Object {
        [pscustomobject]@{ Text = $_; Width = (Measure-Advance $_) * $statusPixels }
    } | Sort-Object Width -Descending | Select-Object -First 1
    $ratio = $widest.Width / ($objective.Width * $case.Status)
    if ($ratio -gt 1) { throw "Status clips at $($case.View): $($widest.Text)" }
    '{0}: max {1} reward and {2} map detail lines, widest status {3:P1} ({4})' -f $case.View, $rewardLines, $mapLines, $ratio, $widest.Text
}
"$roomCount regular rooms and $bossRoomCount selectable boss rooms, $($traitIds.Count) boons, $consumableCount consumable templates, $($cumulative.Count) reachable accumulated-text samples, $($mapDetails.Count) distinct map details, $($rewardDetails.Count) distinct reward details and $($objectives.Count) status samples."
