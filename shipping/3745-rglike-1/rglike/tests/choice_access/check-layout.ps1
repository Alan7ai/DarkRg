param(
    [string]$EngineRoot = $env:DND_ENGINE_ROOT,
    [switch]$TraitTotals
)

$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName PresentationCore
$root = (Resolve-Path -LiteralPath "$PSScriptRoot/../..").Path
$fonts = Join-Path $EngineRoot 'Content/Slate/Fonts'
$latin = [Windows.Media.GlyphTypeface]::new([uri](Join-Path $fonts 'Roboto-Bold.ttf'))
$chinese = [Windows.Media.GlyphTypeface]::new([uri](Join-Path $fonts 'DroidSansFallback.ttf'))
$python = Join-Path $EngineRoot 'Binaries/ThirdParty/Python3/Win64/python.exe'
$authored = & $python -B "$PSScriptRoot/layout.py" --scenarios
if ($LASTEXITCODE -ne 0) { throw 'Unable to inspect the authored layout' }
$scenarios = $authored | ConvertFrom-Json -AsHashtable
$layout = $scenarios.map
$samples = node "$PSScriptRoot/samples.cjs" | ConvertFrom-Json -AsHashtable
if ($LASTEXITCODE -ne 0) { throw 'Unable to generate the display samples' }

function Test-TraitAtlas {
    $path = [uri](Join-Path $root 'ui_art/TraitAtlas.png')
    $source = [Windows.Media.Imaging.PngBitmapDecoder]::new($path,
        [Windows.Media.Imaging.BitmapCreateOptions]::PreservePixelFormat,
        [Windows.Media.Imaging.BitmapCacheOption]::OnLoad).Frames[0]
    if ($source.PixelWidth -lt 5 * 56 -or $source.PixelHeight -lt 2 * 56 -or
        [Math]::Abs($source.PixelWidth / 5 - $source.PixelHeight / 2) -gt 1) {
        throw 'Expected five columns and two rows of square trait tiles'
    }
    $atlas = [Windows.Media.Imaging.FormatConvertedBitmap]::new($source, [Windows.Media.PixelFormats]::Bgra32, $null, 0)
    for ($row = 0; $row -lt 2; $row++) {
        $top = [int][Math]::Floor($atlas.PixelHeight * $row / 2)
        $height = [int][Math]::Floor($atlas.PixelHeight * ($row + 1) / 2) - $top
        for ($column = 0; $column -lt 5; $column++) {
            $left = [int][Math]::Floor($atlas.PixelWidth * $column / 5)
            $width = [int][Math]::Floor($atlas.PixelWidth * ($column + 1) / 5) - $left
            $pixels = [byte[]]::new($width * $height * 4)
            $atlas.CopyPixels([Windows.Int32Rect]::new($left, $top, $width, $height), $pixels, $width * 4, 0)
            $painted = $false
            for ($y = 0; $y -lt $height; $y++) {
                for ($x = 0; $x -lt $width; $x++) {
                    $alpha = $pixels[($y * $width + $x) * 4 + 3]
                    if ($alpha -ge 220) { $painted = $true }
                    if ($alpha -ge 16 -and ($x -eq 0 -or $x -eq $width - 1 -or $y -eq 0 -or $y -eq $height - 1)) {
                        throw "Trait atlas tile ($column, $row) needs a transparent edge"
                    }
                }
            }
            if (!$painted) { throw "Trait atlas tile ($column, $row) has no visible art" }
        }
    }
    'Trait atlas has ten visible tiles with transparent edges.'
}

Test-TraitAtlas

function Read-CaptionBox([string]$Name, [string]$Widget = $Name, $Records = $layout) {
    if (!$Records.ContainsKey($Widget) -or $Records[$Widget].type -ne 'TextBlock') {
        throw "Missing caption $Widget"
    }
    $item = $Records[$Widget]
    [pscustomobject]@{
        Name = $Name
        Width = $item.size[0]
        Height = $item.size[1]
        Font = $item.font
        Text = $item.text
    }
}

function Read-Panel([string]$Name, [string]$Widget, $Records = $layout) {
    $dimensions = $Records[$Widget + 'Size']
    $anchors = $Records[$Widget + 'Scale'].anchors
    [pscustomobject]@{
        Name = $Name
        Width = $dimensions.width
        Height = $dimensions.height
        X = $anchors[0][0]
        Top = $anchors[0][1]
        Right = $anchors[1][0]
        Bottom = $anchors[1][1]
    }
}

$glyphs = @{}
function Read-Glyph([char]$Character) {
    if (!$glyphs.ContainsKey($Character)) {
        $code = [int]$Character
        $face = @($latin, $chinese).Where({$_.CharacterToGlyphMap.ContainsKey($code)}, 'First')[0]
        if (!$face) { throw ('No reference glyph for U+{0:X4}' -f $code) }
        $id = $face.CharacterToGlyphMap[$code]
        $ink = $face.GetGlyphOutline($id, 1, 1).Bounds
        $glyphs[$Character] = [pscustomobject]@{
            Advance = $face.AdvanceWidths[$id]
            InkBottom = if ($ink.IsEmpty) { 0 } else { $ink.Bottom }
        }
    }
    $glyphs[$Character]
}

function New-LineMeasure([string]$Text, [double]$AvailableWidth, [bool]$Wrap) {
    $widest = 0.0
    $current = 0.0
    $inkBottom = 0.0
    $lineCount = 1
    $fragment = [Text.StringBuilder]::new()
    $widestLine = ''
    $plain = $Text.Replace("`r", '')
    foreach ($character in $plain.ToCharArray()) {
        if ($character -eq "`n") {
            $lineCount += 1
            if ($current -gt $widest) { $widest = $current; $widestLine = $fragment.ToString() }
            $null = $fragment.Clear()
            $current = 0.0
            continue
        }
        $glyph = Read-Glyph $character
        if ($Wrap -and $current + $glyph.Advance -gt $AvailableWidth) {
            $lineCount += 1
            if ($current -gt $widest) { $widest = $current; $widestLine = $fragment.ToString() }
            $null = $fragment.Clear()
            $current = 0.0
        }
        $current += $glyph.Advance
        $null = $fragment.Append($character)
        $inkBottom = [Math]::Max($inkBottom, $glyph.InkBottom)
    }
    [pscustomobject]@{
        MaximumWidth = [Math]::Max($current, $widest)
        WidestLine = if ($current -gt $widest) { $fragment.ToString() } else { $widestLine }
        InkBottom = $inkBottom
        Lines = $lineCount
    }
}

$checks = @(
    foreach ($name in @('Title', 'Subtitle', 'Detail')) {
        foreach ($panel in @('Expanded', 'Map')) {
            $isMap = $panel -eq 'Map'
            $boxName = if ($name -eq 'Detail') {
                if ($isMap) { 'MapDetail' } else { 'RewardFullDetail' }
            } else { $name }
            $records = if ($isMap) { $layout } else { $scenarios.reward }
            $box = Read-CaptionBox $boxName ($boxName + '1') $records
            $values = $samples.cards.Where({ ($_.Kind -in @('room', 'bossRoom')) -eq $isMap }).$name | Where-Object { $_ }
            [pscustomobject]@{
                Box = $box; Wrap = ($name -eq 'Detail'); Panels = @($panel)
                Values = $values | Sort-Object -Unique
            }
        }
    }
    foreach ($name in 'RewardBase', 'RewardAffixes') {
        $box = Read-CaptionBox $name ($name + '1') $scenarios.reward
        $visibleCards = @($samples.cards) + @($samples.scenes.stress.rewards) + @($samples.scenes.allAffixes.rerolls)
        [pscustomobject]@{
            Box = $box; Wrap = $false; Panels = @('Expanded')
            Values = ($visibleCards.$name + $samples.widthCases[$name]) | Where-Object { $_ } | Sort-Object -Unique
        }
    }
    if ($TraitTotals) {
        $detail = Read-CaptionBox 'MapDetail' 'MapDetail1'
        foreach ($variant in @('AfterPick', 'BossAfterPick')) {
            $box = [pscustomobject]@{
                Name = "TraitTotal$variant"; Width = $detail.Width; Height = $detail.Height; Font = $detail.Font
            }
            [pscustomobject]@{
                Box = $box; Wrap = $true; Panels = @('Map')
                Values = $samples.traitTotals.$variant | Where-Object { $_ } | Sort-Object -Unique
            }
        }
    }
    $labels = @{
        Expanded = @('RewardHeading', 'RecoveryHeading', 'ChoiceExtractCaption', 'ChoiceExtractShortcutKey',
            'RewardFooter', 'CompactToggleCaption', 'CompactToggleKey')
        Map = @('RoomHeading', 'RoomClickHint')
        Compact = @('CompactHeading', 'CompactRecoveryHeading', 'ExpandCaption',
            'ExpandRecoveryCaption', 'CompactExitCaption', 'ExpandShortcutKey', 'CompactExitShortcutKey')
        Confirm = @('ConfirmTitle', 'ConfirmDetail', 'ConfirmExitCaption', 'CancelExitCaption',
            'ConfirmExitShortcutKey', 'CancelExitShortcutKey')
        Victory = @('VictoryCaption', 'FinishCaption', 'FinishShortcutKey')
    }
    foreach ($panel in $labels.Keys) {
        foreach ($name in $labels[$panel]) {
            $box = Read-CaptionBox $name
            [pscustomobject]@{ Box = $box; Wrap = $false; Values = @($box.Text); Panels = @($panel) }
        }
    }
    foreach ($name in @('RerollCaption', 'RerollUsed', 'RerollCount')) {
        $box = Read-CaptionBox $name ($name + '1')
        $values = if ($name -eq 'RerollCount') { $samples.refreshCounts } else { @($box.Text) }
        [pscustomobject]@{ Box = $box; Wrap = $false; Values = $values; Panels = @('Expanded') }
    }
    $stage = Read-CaptionBox 'StageText'
    [pscustomobject]@{ Box = $stage; Wrap = $false; Values = $samples.stages; Panels = @('Progress') }
    $objective = Read-CaptionBox 'ObjectiveText'
    [pscustomobject]@{ Box = $objective; Wrap = $false; Values = $samples.objectives; Panels = @('Progress') }
)

$roomHint = $layout.RoomClickHint.text
$rewardHint = $layout.RewardFooter.text
if ($roomHint -notmatch '点击.*地图.*强化' -or $rewardHint -notmatch '点击.*领取.*每格.*刷新.*独立') {
    throw 'Choice hints must describe the actual map and reward controls'
}
if ($layout.Keys -match 'ChoiceShortcut|RerollShortcut') {
    throw 'Legacy card or refresh key hints remain in the layout'
}

$panels = @(
    Read-Panel 'Expanded' 'ChoicesPanel' $scenarios.reward
    Read-Panel 'Map' 'ChoicesPanel'
    Read-Panel 'Confirm' 'ConfirmPanel'
    Read-Panel 'Progress' 'ProgressPanel'
)
$additionalViewports = @(
    @{ label = '1600x1200 (4:3)'; width = 1600; height = 1200; dpi = 1 }
    @{ label = '1920x1200 (16:10)'; width = 1920; height = 1200; dpi = 1 }
    @{ label = '3440x1440 (21:9)'; width = 3440; height = 1440; dpi = 4 / 3 }
)
$overflows = [System.Collections.Generic.List[object]]::new()
$largestWidth = @{}
$largestHeight = @{}
foreach ($view in ($samples.viewports + $additionalViewports)) {
    $dpi = [double]$view.dpi
    $viewport = $view.label
    $panelScales = @{}
    $panelBounds = @{}
    foreach ($panel in $panels) {
        $bandTop = $panel.Top * $view.height
        $bandHeight = $view.height * ($panel.Bottom - $panel.Top)
        $widthScale = $view.width * ($panel.Right - $panel.X) / $panel.Width
        $heightScale = $bandHeight / $panel.Height
        $scale = [Math]::Min($dpi, [Math]::Min($widthScale, $heightScale))
        if ($scale -le 0) { throw "$($panel.Name) has no room at $viewport" }
        $top = $bandTop + ($bandHeight - $panel.Height * $scale) / 2
        $bottom = $top + $panel.Height * $scale
        if ($bottom -gt $view.height * $panel.Bottom + .01) {
            throw "$($panel.Name) exceeds its viewport bounds at $viewport"
        }
        $panelScales[$panel.Name] = $scale
        $panelBounds[$panel.Name] = @{ Top = $top; Bottom = $bottom }
        [pscustomobject]@{
            Viewport = $viewport
            Panel = $panel.Name
            Width = [Math]::Round($panel.Width * $scale, 1)
            Top = [Math]::Round($top, 1)
            Bottom = [Math]::Round($bottom, 1)
        }
    }
    foreach ($panelName in 'Expanded', 'Map', 'Confirm') {
        if ($panelBounds.Progress.Bottom -gt $panelBounds[$panelName].Top) {
            throw "Progress overlaps $panelName at $viewport"
        }
    }
    foreach ($panelName in 'Compact', 'Victory') {
        $panelScales[$panelName] = $panelScales.Progress
        $panel = $layout[$panelName + 'Panel']
        $top = $panelBounds.Progress.Top + $panel.position[1] * $panelScales.Progress
        $bottom = $top + $panel.size[1] * $panelScales.Progress
        if ($top -lt $panelBounds.Progress.Top -or $bottom -gt $panelBounds.Progress.Bottom + .01) {
            throw "$panelName exceeds the shared progress bar at $viewport"
        }
        [pscustomobject]@{
            Viewport = $viewport; Panel = $panelName
            Width = [Math]::Round($panel.size[0] * $panelScales.Progress, 1)
            Top = [Math]::Round($top, 1); Bottom = [Math]::Round($bottom, 1)
        }
    }
    if ($scenarios.reward.Roll1.size[1] * $panelScales.Expanded -lt 24 -or
        $scenarios.reward.Pick1.size[0] * $panelScales.Expanded -lt 200 -or
        $layout.Pick1.size[0] * $panelScales.Map -lt 200 -or
        $layout.PreviewPick1.size[1] * $panelScales.Map -lt 120) {
        throw "Card, map or refresh mouse target is too small at $viewport"
    }
    foreach ($sample in $checks) {
        $box = $sample.Box
        foreach ($panelName in $sample.Panels) {
            $scale = $panelScales[$panelName]
            $nominal = $box.Font * 96 / 72 * $scale
            $pixelSize = [Math]::Max($nominal, [Math]::Round($nominal))
            foreach ($value in $sample.Values) {
                $line = New-LineMeasure $value ($box.Width * $scale / $pixelSize) $sample.Wrap
                $width = $line.MaximumWidth * $pixelSize / ($box.Width * $scale)
                $faceHeight = if ($box.Name -in 'RewardBase', 'RewardAffixes') {
                    [Math]::Max($latin.Height, $chinese.Height)
                } else { $latin.Height }
                $lineHeight = $pixelSize * $faceHeight
                # Single-line labels paint their ink. MultilineEllipsis requires every
                # displayed line to fit its complete line box, not only the glyphs.
                $neededHeight = if ($line.Lines -gt 1) {
                    $lineHeight * $line.Lines
                } else {
                    $pixelSize * ($latin.Baseline + $line.InkBottom)
                }
                $height = $neededHeight / ($box.Height * $scale)
                if (!$largestWidth.ContainsKey($box.Name) -or $largestWidth[$box.Name].Ratio -lt $width) {
                    $largestWidth[$box.Name] = [pscustomobject]@{ Text = $line.WidestLine; Ratio = $width }
                }
                if (!$largestHeight.ContainsKey($box.Name) -or $largestHeight[$box.Name].Ratio -lt $height) {
                    $largestHeight[$box.Name] = [pscustomobject]@{ Text = $value; Ratio = $height }
                }
                if ($width -gt 1 -or $height -gt 1) {
                    $overflows.Add([pscustomobject]@{
                        Viewport = $viewport; Panel = $panelName; Label = $box.Name; Text = $value
                        Width = '{0:P1}' -f $width; Height = '{0:P1}' -f $height
                    })
                }
            }
        }
    }
}

$reportNames = @('Title', 'Subtitle', 'RewardFullDetail', 'RewardBase', 'RewardAffixes', 'MapDetail', 'StageText', 'ObjectiveText',
    'RoomClickHint', 'RewardFooter', 'RerollCaption', 'RerollUsed', 'RerollCount')
$captionGroups = $checks.Where({ $_.Box.Name -notin @('Title', 'Subtitle', 'RewardFullDetail', 'RewardBase', 'RewardAffixes', 'MapDetail') }).Count
if ($TraitTotals) {
    $traitCount = @($samples.traitTotals.Id | Sort-Object -Unique).Count
    "$($samples.traitTotals.Count) projected totals for $traitCount attributes, including the additional line on a boss choice."
    $captionGroups -= 2
    $reportNames += @('TraitTotalAfterPick', 'TraitTotalBossAfterPick')
}
"$($samples.cards.Count) card samples and $captionGroups additional caption groups per resolution."
"$($samples.widthCases.RewardBase.Count) distinct innate and $($samples.widthCases.RewardAffixes.Count) distinct extra-affix lines checked for width."
foreach ($name in $reportNames) {
    '{0} max width {1:P1} ({2}), max height {3:P1} ({4})' -f $name,
        $largestWidth[$name].Ratio, $largestWidth[$name].Text.Replace("`n", ' / '),
        $largestHeight[$name].Ratio, $largestHeight[$name].Text.Replace("`n", ' / ')
}
if ($overflows.Count) {
    $overflows | Sort-Object Viewport, Label, Text | Format-Table -AutoSize | Out-Host
    throw "$($overflows.Count) reference bounds exceed their layout."
}
