$ErrorActionPreference = 'Stop'
$root = (Get-Item -LiteralPath $PSScriptRoot).Parent.Parent.FullName
$source = Get-Content -LiteralPath (Join-Path $root 'framework/launch/GradeSample3744.cs.inc') -Raw
$runtime = Get-Content -LiteralPath (Join-Path $root 'runtime/TwoModuleSelectedRole3744.cs') -Raw
if (-not $runtime.Replace("`r`n","`n").Contains($source.TrimEnd().Replace("`r`n","`n"))) {
    throw 'Runtime and generated grade decoder sources differ'
}
Add-Type -TypeDefinition @"
using System;
using System.Linq;
public static class InfernoGradeDecoderFixture {
$source
 static byte[] Read(IntPtr h, IntPtr image, int offset, int length) { throw new NotImplementedException(); }
}
"@
$key = [byte[]]::new(32)
[BitConverter]::GetBytes([UInt64]3745).CopyTo($key,0)
[BitConverter]::GetBytes([UInt64]12).CopyTo($key,8)
for($i=16;$i -lt 32;$i++){$key[$i]=33}
$base = [byte[]]::new(1560)
[BitConverter]::GetBytes([UInt32]1).CopyTo($base,0)
[BitConverter]::GetBytes([UInt32]0x0685F483).CopyTo($base,4)
[BitConverter]::GetBytes([UInt32](65536+3021)).CopyTo($base,8)
[BitConverter]::GetBytes([UInt32](65536+3022)).CopyTo($base,784)
$third = [byte[]]::new(784)
[BitConverter]::GetBytes([UInt32](65536+3023)).CopyTo($third,0)
$legacy = [InfernoGradeDecoderFixture]::DecodeGradeSample3744($key,$base,$key)
if ($legacy.ContainsKey('infernoObservations')) {throw 'Legacy field unexpectedly extended'}
if ([Convert]::FromBase64String($legacy.observations).Length -ne 1552){throw 'Changed two-floor ABI'}
$pending = [InfernoGradeDecoderFixture]::DecodeGradeSample3744($key,$base,$key,$third)
if ($pending.ContainsKey('infernoObservations')) {throw 'Unpublished third-floor observation'}
[BitConverter]::GetBytes([UInt32]1).CopyTo($third,776)
[BitConverter]::GetBytes([UInt32]1).CopyTo($third,780)
$observed = [InfernoGradeDecoderFixture]::DecodeGradeSample3744($key,$base,$key,$third)
$decoded = [Convert]::FromBase64String($observed.infernoObservations)
if ($decoded.Length -ne 776 -or [BitConverter]::ToUInt32($decoded,0) -ne (65536+3023)) {
    throw 'Third-floor counter decoding differs'
}
if ($observed.observations -ne $legacy.observations) {throw 'Legacy counters changed'}
$bytes = [byte[]](2,0,0,1,1,0,1,0,5,0,0,0,0,33,24,0)
$withHoard = [InfernoGradeDecoderFixture]::DecodeGradeSample3744($key,$base,$key,$third,$bytes)
if ($withHoard.hoard3745 -cne [Convert]::ToBase64String($bytes) -or
    $withHoard.infernoObservations -cne $observed.infernoObservations -or $observed.ContainsKey('hoard3745')) {
    throw 'Hoard data affected another grade sample'
}
$short = [InfernoGradeDecoderFixture]::DecodeGradeSample3744($key,$base,$key,$third,[byte[]]::new(15))
if ($short.ContainsKey('hoard3745')) {throw 'Accepted partial hoard sample'}
$changed = [byte[]]$key.Clone()
$changed[8]++
if ($null -ne [InfernoGradeDecoderFixture]::DecodeGradeSample3744($key,$base,$changed,$third,$bytes)) {
    throw 'Hoard data crossed generations'
}
if ($null -ne [InfernoGradeDecoderFixture]::DecodeGradeSample3744($key,$base,$changed,$third)) {
    throw 'Mixed identity accepted'
}
Write-Output 'Three-floor grade decoder and two-floor legacy block passed.'
