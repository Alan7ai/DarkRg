# Produce only the UI import buffers. Originals stay untouched in ui_art.
[CmdletBinding()]
param([Parameter(Mandatory)][string]$OutputDirectory)
$ErrorActionPreference = 'Stop'
$source = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '../ui_art')).Path
$destination = [IO.Directory]::CreateDirectory($OutputDirectory).FullName
Add-Type -AssemblyName System.Drawing
function Write-ModeTexture([string]$Name, [int]$Width, [int]$Height, [switch]$Card) {
    $sourceFile = Join-Path $source ($Name+'.png')
    $out = Join-Path $destination ($Name+'.png')
    if ([IO.Path]::GetFullPath($sourceFile) -eq [IO.Path]::GetFullPath($out)) { throw 'Use a separate intermediate folder' }
    $image = [Drawing.Image]::FromFile($sourceFile)
    $pixels = [Drawing.Imaging.PixelFormat]::Format32bppArgb
    $texture = [Drawing.Bitmap]::new($Width, $Height, $pixels)
    try {
        if ([Math]::Abs(($image.Width/$image.Height)/($Width/$Height)-1) -gt 0.01) {
            throw "Check composition for $Name before importing a different aspect ratio"
        }
        $graphics = [Drawing.Graphics]::FromImage($texture)
        $properties = [Drawing.Imaging.ImageAttributes]::new()
        $rect = [Drawing.Rectangle]::new(0,0,$Width,$Height)
        try {
            $graphics.CompositingMode = [Drawing.Drawing2D.CompositingMode]::SourceCopy
            $graphics.InterpolationMode = [Drawing.Drawing2D.InterpolationMode]::HighQualityBicubic
            $graphics.PixelOffsetMode = [Drawing.Drawing2D.PixelOffsetMode]::Half
            $properties.SetWrapMode([Drawing.Drawing2D.WrapMode]::TileFlipXY)
            $graphics.DrawImage($image,$rect,0,0,$image.Width,$image.Height,[Drawing.GraphicsUnit]::Pixel,$properties)
        } finally {
            $properties.Dispose()
            $graphics.Dispose()
        }
        if ($Card) {
            # Soft coverage where the native portrait sits behind its bevel.
            # Do not reuse pixels from the game's image. The horizontal button
            # has a separate, opaque brush and gets no edge mask.
            $bits = $texture.LockBits($rect,[Drawing.Imaging.ImageLockMode]::ReadWrite,$pixels)
            try {
                $bytes = [byte[]]::new($bits.Stride*$Height)
                [Runtime.InteropServices.Marshal]::Copy($bits.Scan0,$bytes,0,$bytes.Length)
                for ($y=0; $y -lt $Height; $y++) {
                    $v = [Math]::Min(1.0,[Math]::Min($y/12.0,($Height-1-$y)/16.0))
                    $v = $v*$v*(3-2*$v)
                    for ($x=0; $x -lt $Width; $x++) {
                        if ($v -eq 1 -and $x -eq 8) { $x=$Width-28 }
                        $u = [Math]::Min(1.0,[Math]::Min($x/8.0,($Width-1-$x)/28.0))
                        $bytes[$y*$bits.Stride+4*$x+3] = [byte](255*$v*$u*$u*(3-2*$u))
                    }
                }
                [Runtime.InteropServices.Marshal]::Copy($bytes,0,$bits.Scan0,$bytes.Length)
            } finally {
                $texture.UnlockBits($bits)
            }
        }
        $texture.Save($out,[Drawing.Imaging.ImageFormat]::Png)
    } finally {
        $texture.Dispose()
        $image.Dispose()
    }
}
Write-ModeTexture ThreePaths 608 700 -Card
Write-ModeTexture ThreePathsWide 604 232
