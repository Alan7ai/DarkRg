# 零窗口离线预览。Windows PowerShell -NoProfile -STA -File .\Render-RglikePreview.ps1
param(
    [string]$Destination,
    [string]$EngineRoot = $env:DND_ENGINE_ROOT
)
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName PresentationCore, PresentationFramework, WindowsBase
[Console]::OutputEncoding = [Text.UTF8Encoding]::new($false)

$branch = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..\..'))
$art = Join-Path $branch 'ui_art'
if (!$Destination) { $Destination = Join-Path $branch 'logs\r5-preview' }
New-Item -ItemType Directory -Path $destination -Force | Out-Null
$destination = (Resolve-Path -LiteralPath $destination).Path
$python = Join-Path $EngineRoot 'Binaries/ThirdParty/Python3/Win64/python.exe'
$authored = & $python -B (Join-Path $branch 'tests/choice_access/layout.py') --scenarios
if ($LASTEXITCODE -ne 0) { throw 'Unable to inspect the authored layout' }
$scenarios = $authored | ConvertFrom-Json -AsHashtable
$layout = $scenarios.map

# The sample command constructs offline offers in memory and never creates a SaveGame.
$samples = & node (Join-Path $branch 'tests/choice_access/samples.cjs') |
    Out-String | ConvertFrom-Json -AsHashtable
if ($LASTEXITCODE -ne 0) { throw 'Could not read offline sample deck.' }

$script:atlas = @{}
foreach ($name in 'WarRoom', 'RelicCard', 'HeraldPlate', 'Astrolabe', 'TraitAtlas') {
    $bitmap = [Windows.Media.Imaging.BitmapImage]::new()
    $bitmap.BeginInit()
    $bitmap.CacheOption = [Windows.Media.Imaging.BitmapCacheOption]::OnLoad
    $bitmap.UriSource = [Uri]::new((Join-Path $art "$name.png"))
    $bitmap.EndInit()
    $bitmap.Freeze()
    $atlas[$name] = $bitmap
}

$traits = (Get-Content -LiteralPath (Join-Path $branch 'traits\barbarian.json') -Raw -Encoding UTF8 |
    ConvertFrom-Json).traits
$traitIcons = @{}
$traitAtlas = $atlas.TraitAtlas
if ($traits.Count -ne 10 -or $traitAtlas.PixelWidth -ne 1983 -or $traitAtlas.PixelHeight -ne 793) {
    throw 'The trait atlas must have ten cells in the 1983 x 793 source image.'
}
for ($index=0; $index -lt $traits.Count; $index++) {
    $col = $index % 5
    $row = [math]::Floor($index / 5)
    $x0 = [int][math]::Floor($col * $traitAtlas.PixelWidth / 5)
    $x1 = [int][math]::Floor(($col + 1) * $traitAtlas.PixelWidth / 5)
    $y0 = [int][math]::Floor($row * $traitAtlas.PixelHeight / 2)
    $y1 = [int][math]::Floor(($row + 1) * $traitAtlas.PixelHeight / 2)
    $cell = [Windows.Int32Rect]::new($x0, $y0, ($x1-$x0), ($y1-$y0))
    $icon = [Windows.Media.Imaging.CroppedBitmap]::new($traitAtlas, $cell)
    $icon.Freeze()
    $traitIcons.Add($traits[$index].id, $icon)
}

function Brush([string]$Color) {
    return [Windows.Media.SolidColorBrush]::new([Windows.Media.ColorConverter]::ConvertFromString($Color))
}

$ink = Brush '#F71F1410'
$bronze = Brush '#BC803D'
$gold = Brush '#FEDB98'
$paper = Brush '#FCEDCF'
$ash = Brush '#E4D3B3'
$shadow = Brush '#ED090604'
$outline = Brush '#A16F48'
$shade = [Windows.Media.SolidColorBrush]::new([Windows.Media.Color]::FromScRgb(.53, .005, .003, .002))
$unrenderedWorld = Brush '#20252B'
$quality = @{
    Poor = @(.51, .50, .47); Common = @(.94, .93, .88); Uncommon = @(.32, .86, .325)
    Rare = @(.24, .57, 1); Epic = @(.69, .34, 1); Legend = @(1, .41, .095); Unique = @(.96, .687, .185)
}
$iconIndex = Get-Content -LiteralPath (Join-Path $branch 'ue_ui\gear_icons.json') -Raw -Encoding UTF8 |
    ConvertFrom-Json
$script:metrics = [Collections.Generic.List[object]]::new()
$script:font = [Windows.Media.Typeface]::new('Microsoft YaHei UI')
$script:culture = [Globalization.CultureInfo]::GetCultureInfo('zh-CN')

function BoxRect($x,$y,$w,$h) { return [Windows.Rect]::new($x,$y,$w,$h) }
function PointAt($x,$y) { return [Windows.Point]::new($x,$y) }
function Fill($dc,$brush,$x,$y,$w,$h) { $dc.DrawRectangle($brush, $null, (BoxRect $x $y $w $h)) }

function Label($dc,$text,$x,$y,$w,$h,$size,$color,[switch]$Wrap,[string]$Check,[string]$Align='Center') {
    if ([string]::IsNullOrEmpty($text)) { return }
    $dip = $size * 96 / 72
    $formatted = [Windows.Media.FormattedText]::new(
        $text, $culture, [Windows.FlowDirection]::LeftToRight, $font, $dip, $color, 1.0
    )
    if ($Check) {
        $metrics.Add([ordered]@{
            scene = $script:scene; viewport = $script:viewport; control = $Check; text = $text
            width = [math]::Round($formatted.WidthIncludingTrailingWhitespace, 1); available = $w
            height = [math]::Round($formatted.Height, 1); availableHeight = $h
            fitsWidth = ($formatted.WidthIncludingTrailingWhitespace -le $w)
            fitsMultilineHeight = (!$text.Contains("`n") -or $formatted.Height -le $h)
        })
    }
    $formatted.MaxTextWidth = $w
    $formatted.TextAlignment = [Windows.TextAlignment]$Align
    $formatted.Trimming = [Windows.TextTrimming]::CharacterEllipsis
    if ($Wrap) { $formatted.MaxTextHeight = $h } else { $formatted.MaxLineCount = 1 }
    $dc.PushClip([Windows.Media.RectangleGeometry]::new((BoxRect $x $y $w $h)))
    $formatted.SetForegroundBrush($shadow)
    $dc.DrawText($formatted, (PointAt ($x+1.15) ($y+1.5)))
    $formatted.SetForegroundBrush($color)
    $dc.DrawText($formatted, (PointAt $x $y))
    $dc.Pop()
}

function Art($dc,$name,$x,$y,$w,$h,[double]$opacity=1) {
    $dc.PushOpacity($opacity)
    $dc.DrawImage($atlas[$name], (BoxRect $x $y $w $h))
    $dc.Pop()
}

function TraitIcon($dc,$id,$x,$y,$side) {
    if (!$traitIcons.ContainsKey($id)) { throw "Missing trait icon: $id" }
    $dc.DrawImage($traitIcons[$id], (BoxRect $x $y $side $side))
}

function Plate($dc,$x,$y,$w,$h,[double]$opacity=1) {
    # Same relative 9-slice margins as the Slate brush.
    $src = $atlas.HeraldPlate
    $sx = [int]($src.PixelWidth * .105)
    $sy = [int]($src.PixelHeight * .25)
    $dx = [math]::Min($w/2, 3*[math]::Min(96,$h)*.105)
    $dy = $h*.25
    $xs = @(0, $sx, ($src.PixelWidth-$sx), $src.PixelWidth)
    $ys = @(0, $sy, ($src.PixelHeight-$sy), $src.PixelHeight)
    $tx = @($x, ($x+$dx), ($x+$w-$dx), ($x+$w))
    $ty = @($y, ($y+$dy), ($y+$h-$dy), ($y+$h))
    $dc.PushOpacity($opacity)
    for ($row=0; $row -lt 3; $row++) {
        for ($col=0; $col -lt 3; $col++) {
            $rect = [Windows.Int32Rect]::new($xs[$col], $ys[$row], ($xs[$col+1]-$xs[$col]), ($ys[$row+1]-$ys[$row]))
            $piece = [Windows.Media.Imaging.CroppedBitmap]::new($src, $rect)
            $dc.DrawImage($piece, (BoxRect $tx[$col] $ty[$row] ($tx[$col+1]-$tx[$col]) ($ty[$row+1]-$ty[$row])))
        }
    }
    $dc.Pop()
}

function Divider($dc,$x,$y,$w) {
    Fill $dc $bronze $x $y ($w/2-11) 1
    Fill $dc $bronze ($x+$w/2+11) $y ($w/2-11) 1
    $dc.PushTransform([Windows.Media.RotateTransform]::new(45, ($x+$w/2), $y))
    Fill $dc $gold ($x+$w/2-3) ($y-3) 6 6
    $dc.Pop()
}

function Fit($vw,$vh,$panel,$dpi) {
    $size = $layout[$panel + 'Size']
    $w, $h = $size.width, $size.height
    $anchors = $layout[$panel + 'Scale'].anchors
    $start, $top, $end, $bottom = $anchors[0][0], $anchors[0][1], $anchors[1][0], $anchors[1][1]
    $k = [math]::Min($dpi, [math]::Min(($vw*($end-$start)/$w), ($vh*($bottom-$top)/$h)))
    $left = ($vw*($start+$end)-$w*$k)/2
    $topPixel = ($vh*($top+$bottom)-$h*$k)/2
    if ($left -lt ($vw*$start-.001) -or ($left+$w*$k) -gt ($vw*$end+.001) -or
        $topPixel -lt ($vh*$top-.001) -or
        ($topPixel+$h*$k) -gt ($vh*$bottom+.001)) {
        throw "Scaled canvas exceeds the specified viewport anchors: $w x $h."
    }
    [Windows.Media.MatrixTransform]::new($k, 0, 0, $k, $left, $topPixel)
}

function SlateBrush($channels) {
    return [Windows.Media.SolidColorBrush]::new([Windows.Media.Color]::FromScRgb(
        $channels[3], $channels[0], $channels[1], $channels[2]))
}

function LayoutCaption($dc, $name, $color = $null, $text = $layout[$name].text, [switch]$Wrap) {
    $box = $layout[$name]
    if (!$color) { $color = SlateBrush $box.color }
    $alignment = if ($box.align -eq 'LEFT') { 'Left' } else { 'Center' }
    Label $dc $text $box.position[0] $box.position[1] $box.size[0] $box.size[1] $box.font $color -Check $name -Wrap:$Wrap -Align $alignment
}

function LayoutShortcut($dc, $name) {
    LayoutFill $dc ($name + 'Frame')
    LayoutFill $dc ($name + 'Backing')
    LayoutCaption $dc ($name + 'Key')
}

function LayoutPlate($dc, $name) {
    $box = $layout[$name]
    Plate $dc $box.position[0] $box.position[1] $box.size[0] $box.size[1] $box.opacity
}

function LayoutArt($dc, $name) {
    $box = $layout[$name]
    Art $dc $box.texture $box.position[0] $box.position[1] $box.size[0] $box.size[1] $box.opacity
}

function LayoutFill($dc, $name) {
    $box = $layout[$name]
    Fill $dc (SlateBrush $box.brush_color) $box.position[0] $box.position[1] $box.size[0] $box.size[1]
}

function LayoutDivider($dc, $name) {
    $west = $layout[$name + 'West']
    Divider $dc $west.position[0] $west.position[1] (2 * ($west.size[0] + 11))
}

function Push-PanelLocation($dc, $name) {
    $box = $layout[$name]
    $dc.PushTransform([Windows.Media.TranslateTransform]::new($box.position[0], $box.position[1]))
}

function Placeholder($dc,$x,$y,$side,$text,$map) {
    if ($map) {
        Fill $dc $bronze $x $y $side $side
        Fill $dc $ink ($x+2) ($y+2) ($side-4) ($side-4)
        $dc.DrawRectangle((Brush '#CB2C231A'), [Windows.Media.Pen]::new($outline,1),
            (BoxRect ($x+5) ($y+5) ($side-10) ($side-10)))
        $dc.DrawRectangle($null, [Windows.Media.Pen]::new($outline,1),
            (BoxRect ($x+35) ($y+35) ($side-70) ($side-70)))
    } else {
        $dc.DrawEllipse((Brush '#4C120905'), [Windows.Media.Pen]::new($outline,1),
            (PointAt ($x+$side/2) ($y+$side/2)), ($side/2-7), ($side/2-7))
    }
    Label $dc $text $x ($y+$side/2-12) $side 30 16 $ash
}

function Save($name,$w,$h,$stage,$mode,[int[]]$used=@(0,0,0),[double]$dpi=1) {
    $layout = if ($mode -eq 'gear') { $scenarios.reward } else { $scenarios.map }
    $script:scene = $name
    $script:viewport = "$w x $h"
    $drawing = [Windows.Media.DrawingVisual]::new()
    $dc = $drawing.RenderOpen()
    $dc.PushClip([Windows.Media.RectangleGeometry]::new((BoxRect 0 0 $w $h)))
    if ($mode -eq 'map') {
        Art $dc 'WarRoom' 0 0 $w $h
    } else {
        Fill $dc $unrenderedWorld 0 0 $w $h
    }
    if ($mode -in 'map','gear') { Fill $dc $shade 0 0 $w $h }

    $dc.PushTransform((Fit $w $h 'ProgressPanel' $dpi))
    LayoutPlate $dc 'ProgressBanner'
    LayoutCaption $dc 'StageText' $gold $stage.title
    LayoutFill $dc 'ProgressDivider'
    if ($mode -eq 'compact') {
        Push-PanelLocation $dc 'CompactPanel'
        LayoutCaption $dc 'CompactHeading' $gold
        LayoutShortcut $dc 'ExpandShortcut'
        LayoutCaption $dc 'ExpandCaption' $paper
        Push-PanelLocation $dc 'CompactExtract'
        LayoutShortcut $dc 'CompactExitShortcut'
        LayoutCaption $dc 'CompactExitCaption' $paper
        $dc.Pop()
        $dc.Pop()
    } elseif ($mode -eq 'victory') {
        Push-PanelLocation $dc 'VictoryPanel'
        LayoutCaption $dc 'VictoryCaption' $gold
        LayoutShortcut $dc 'FinishShortcut'
        LayoutCaption $dc 'FinishCaption' $paper
        $dc.Pop()
    } else {
        $status = if ($mode -eq 'map') { '选择区块 · 强化持续到本局结束' } else { '已达成目标 · 可继续清怪和搜刮' }
        LayoutCaption $dc 'ObjectiveText' $paper $status
    }
    $dc.Pop()

    if ($mode -in 'map','gear') {
        $dc.PushTransform((Fit $w $h 'ChoicesPanel' $dpi))
        if ($mode -eq 'gear') {
            Push-PanelLocation $dc 'RewardBannerRules'
            LayoutDivider $dc 'RewardBannerRule307'
            LayoutDivider $dc 'RewardBannerRule926'
            $dc.Pop()
            LayoutCaption $dc 'RewardHeading'
            Push-PanelLocation $dc 'RewardHelp'
            LayoutPlate $dc 'FoldPlate'
            LayoutShortcut $dc 'CompactToggle'
            LayoutCaption $dc 'CompactToggleCaption'
            $dc.Pop()
        } else {
            LayoutDivider $dc 'BannerRule207'
            LayoutDivider $dc 'BannerRule826'
            LayoutCaption $dc 'RoomHeading'
        }

        for ($i=0; $i -lt 3; $i++) {
            $slot = $i + 1
            Push-PanelLocation $dc "OptionCard$slot"
            if ($mode -eq 'map') {
                LayoutFill $dc "CardShadow$slot"
                LayoutArt $dc "Folio$slot"
                LayoutArt $dc "Compass$slot"
                $card = $stage.rooms[$i]
                $title = $card.label
                $detail = $card.boonText
                if ($stage.kind -eq 'choice' -and $i -eq 2) {
                    $title = "首领 · $title"
                    $detail += [Environment]::NewLine + '击败后每格刷新 +2'
                }
                LayoutCaption $dc "Title$slot" -Text $title
                LayoutCaption $dc "Subtitle$slot" -Text $card.boonLabel
                LayoutDivider $dc "OptionDivider$slot"
                $badge = $layout["BoonArt$slot"]
                TraitIcon $dc $card.boon $badge.position[0] $badge.position[1] $badge.size[0]
                LayoutCaption $dc "MapDetail$slot" -Text $detail -Wrap
                $dc.Pop()
                Push-PanelLocation $dc "PreviewPanel$slot"
                $preview = $layout["PreviewPanel$slot"]
                Placeholder $dc 0 0 $preview.size[0] '区块缩略图' $true
                $dc.Pop()
                continue
            }

            $count = $used[$i]
            $card = if ($count) { $stage.rerolls[3*($count-1)+$i] } else { $stage.rewards[$i] }
            Push-PanelLocation $dc "RewardFace$slot"
            LayoutFill $dc "RewardCardShadow$slot"
            LayoutArt $dc "RewardFolio$slot"
            LayoutArt $dc "RewardCompass$slot"
            LayoutDivider $dc "RewardDivider$slot"
            $icon = $layout["GearFit$slot"]
            Placeholder $dc $icon.position[0] $icon.position[1] $icon.size[0] '装备图标' $false
            $dc.Pop()

            $row = $iconIndex.PSObject.Properties[$card.id]
            if (!$row) { throw "Missing native gear icon reference for $($card.id)" }
            $rgb = $quality[$row.Value.rarity]
            $rarityInk = SlateBrush ($rgb + 1)
            LayoutCaption $dc "Title$slot" -Text $card.Title
            LayoutCaption $dc "Subtitle$slot" $rarityInk $card.Subtitle
            if ($card.Detail) { LayoutCaption $dc "Detail$slot" -Text $card.Detail -Wrap }
            LayoutCaption $dc "RewardBase$slot" -Text $card.RewardBase -Wrap
            LayoutCaption $dc "RewardAffixes$slot" -Text $card.RewardAffixes -Wrap
            $dc.Pop()

            Push-PanelLocation $dc "RerollPanel$slot"
            if ($count -lt $stage.refreshLimit) {
                Push-PanelLocation $dc "RerollReady$slot"
                LayoutPlate $dc "RerollPlate$slot"
                LayoutCaption $dc "RerollCaption$slot"
                LayoutFill $dc "RollDivider$slot"
                LayoutCaption $dc "RerollCount$slot" -Text ('剩 {0} 次' -f ($stage.refreshLimit-$count))
                $dc.Pop()
            } else {
                LayoutCaption $dc "RerollUsed$slot"
            }
            $dc.Pop()
        }
        if ($mode -eq 'map') {
            LayoutCaption $dc 'RoomClickHint'
        } else {
            Push-PanelLocation $dc 'ChoiceExtract'
            LayoutPlate $dc 'ExtractPlate'
            LayoutShortcut $dc 'ChoiceExtractShortcut'
            LayoutCaption $dc 'ChoiceExtractCaption'
            $dc.Pop()
            LayoutCaption $dc 'RewardFooter'
        }
        $dc.Pop()
    }
    $dc.Pop()
    $dc.Close()
    Write-Png $name $drawing $w $h
}

function Save-TraitGallery {
    $script:scene = 'trait-atlas-overview'
    $script:viewport = '1184 x 500'
    $drawing = [Windows.Media.DrawingVisual]::new()
    $dc = $drawing.RenderOpen()
    Fill $dc (Brush '#16100D') 0 0 1184 500
    Label $dc '词缀图标联览' 64 29 1056 42 27 $gold -Check 'OverviewHeading'
    Divider $dc 76 75 1032
    for ($index=0; $index -lt $traits.Count; $index++) {
        $trait = $traits[$index]
        $x = 40 + ($index % 5) * 224
        $y = 96 + [math]::Floor($index / 5) * 186
        Fill $dc $outline $x $y 208 173
        Fill $dc (Brush '#251A15') ($x+1) ($y+1) 206 171
        TraitIcon $dc $trait.id ($x+56) ($y+7) 96
        Label $dc $trait.label ($x+8) ($y+106) 192 32 20 $gold -Check ($trait.id + '-name')
        Label $dc $trait.description ($x+8) ($y+138) 192 28 14 $paper -Check ($trait.id + '-detail')
    }
    $dc.Close()
    Write-Png 'trait-atlas-overview' $drawing 1184 500
}

function Write-Png($name,$drawing,$w,$h) {
    $bitmap = [Windows.Media.Imaging.RenderTargetBitmap]::new($w, $h, 96, 96, [Windows.Media.PixelFormats]::Pbgra32)
    $bitmap.Render($drawing)
    $encoder = [Windows.Media.Imaging.PngBitmapEncoder]::new()
    $encoder.Frames.Add([Windows.Media.Imaging.BitmapFrame]::Create($bitmap))
    $target = Join-Path $destination "$name.png"
    $stream = [IO.File]::Create($target)
    try { $encoder.Save($stream) } finally { $stream.Dispose() }
    Write-Output $target
}

$map = $samples.scenes.map
$full = $samples.scenes.allAffixes
$one = $samples.scenes.one
$stress = $samples.scenes.stress
$victory = $samples.scenes.victory
Save 'boss-choice-1920' 1920 1080 $map 'map'
Save 'boss-choice-1280' 1280 720 $map 'map' -dpi (2/3)
Save 'boss-choice-2560' 2560 1440 $map 'map' -dpi (4/3)
Save 'boss-choice-1600-4x3' 1600 1200 $map 'map'
Save 'boss-choice-3440-ultrawide' 3440 1440 $map 'map' -dpi (4/3)
Save-TraitGallery
Save 'rewards-5-5-5' 2560 1440 $full 'gear' -dpi (4/3)
Save 'rewards-5-2-5' 2560 1440 $full 'gear' @(0,3,0) -dpi (4/3)
Save 'rewards-5-0-5' 2560 1440 $full 'gear' @(0,5,0) -dpi (4/3)
Save 'rewards-no-affixes-1920' 1920 1080 $one 'gear'
Save 'rewards-max-lines-1280' 1280 720 $stress 'gear' -dpi (2/3)
Save 'rewards-max-lines-1920' 1920 1080 $stress 'gear'
Save 'rewards-longest-affix-1920' 1920 1080 $samples.scenes.wide 'gear'
Save 'rewards-compact-2560' 2560 1440 $full 'compact' -dpi (4/3)
Save 'victory-toast-1280' 1280 720 $victory 'victory' -dpi (2/3)
Save 'victory-toast-2560' 2560 1440 $victory 'victory' -dpi (4/3)
$metrics | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath (Join-Path $destination 'text-fit.json') -Encoding utf8
$problems = @($metrics | Where-Object { !$_.fitsWidth -or !$_.fitsMultilineHeight })
if ($problems.Count) {
    throw ("The preview found text beyond its bounds in: " + (($problems | ForEach-Object { "$($_.scene)/$($_.control)" }) -join ', '))
}


function CardHash($path, [Windows.Int32Rect]$rect) {
    $frame = [Windows.Media.Imaging.BitmapFrame]::Create([Uri]::new($path))
    $stride = [int][math]::Ceiling($rect.Width * $frame.Format.BitsPerPixel / 8.0)
    $pixels = [byte[]]::new($stride * $rect.Height)
    $frame.CopyPixels($rect, $pixels, $stride, 0)
    $digest = [Security.Cryptography.SHA256]::Create()
    try { return [Convert]::ToBase64String($digest.ComputeHash($pixels)) }
    finally { $digest.Dispose() }
}

# Crop each scaled card and refresh control for a pixel comparison of the
# three reward frames. The crop uses the same projection as the renderer.
$layout = $scenarios.reward
$rewardProjection = (Fit 2560 1440 'ChoicesPanel' (4/3)).Matrix
$refreshViews = @(
    foreach ($suffix in '5-5-5', '5-2-5', '5-0-5') {
        $name = "rewards-$suffix.png"
        $file = Join-Path $destination $name
        $hashes = @(
            for ($slot = 1; $slot -le 3; $slot++) {
                $card = $layout["OptionCard$slot"]
                $shadowBox = $layout["RewardCardShadow$slot"]
                $refresh = $layout["RerollPanel$slot"]
                $p = $rewardProjection.Transform((PointAt $card.position[0] $card.position[1]))
                $right = $card.position[0] + $shadowBox.position[0] + $shadowBox.size[0]
                $bottom = $refresh.position[1] + $refresh.size[1]
                $q = $rewardProjection.Transform((PointAt $right $bottom))
                $x, $y = [int][math]::Floor($p.X), [int][math]::Floor($p.Y)
                $rect = [Windows.Int32Rect]::new(
                    $x, $y, ([int][math]::Ceiling($q.X) - $x), ([int][math]::Ceiling($q.Y) - $y))
                CardHash $file $rect
            }
        )
        [PSCustomObject]@{ name = $name; left = $hashes[0]; middle = $hashes[1]; right = $hashes[2] }
    }
)
$unchanged = (@($refreshViews.left | Select-Object -Unique).Count -eq 1 -and
              @($refreshViews.right | Select-Object -Unique).Count -eq 1)
$middleChanges = (@($refreshViews.middle | Select-Object -Unique).Count -eq 3)
[ordered]@{
    fiveExtraAffixes = $full.rewards
    noExtraAffixes = $one.rewards
    largestAttributeStacks = $stress.rewards
    longestExtraAffix = $samples.scenes.wide.rewards
} | ConvertTo-Json -Depth 7 | Set-Content -LiteralPath (Join-Path $destination 'reward-samples.json') -Encoding utf8
[PSCustomObject]@{
    atlasCells = $traitIcons.Count
    textWidthChecks = $metrics.Count
    allPreviewTextWidthsAndMultilineHeightsFit = ($problems.Count -eq 0)
    untouchedSlotsIdentical = $unchanged
    refreshedSlotChangesAcrossThreeFrames = $middleChanges
} | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $destination 'verification.json') -Encoding utf8
if (!$unchanged -or !$middleChanges) {
    throw 'The rendered reward cards failed the isolated refresh check.'
}
