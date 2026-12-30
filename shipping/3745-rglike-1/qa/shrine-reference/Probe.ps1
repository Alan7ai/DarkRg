$ErrorActionPreference="Stop"
$root=Resolve-Path "$PSScriptRoot/../../../.."
$probe="$root/tools/DndAssetProbe"
$bin="$probe/bin/Release/net10.0"
$dotnet="$root/tools/dotnet10"
$refs=Get-ChildItem "$dotnet/packs/Microsoft.NETCore.App.Ref/10.0.14/ref/net10.0/*.dll","$bin/OffiUtils.dll","$bin/CUE4Parse.dll","$bin/Newtonsoft.Json.dll" | ForEach-Object { "/reference:" + $_.FullName }
Push-Location $PSScriptRoot
try{
New-Item -ItemType Directory -Force -Path .probe | Out-Null
$refs | Set-Content .probe/refs.rsp -Encoding utf8
if (!(Test-Path .probe/CUE4Parse.dll)) {Copy-Item "$bin/*.dll" .probe -Exclude DndAssetProbe.dll}
& "$dotnet/dotnet.exe" "$dotnet/sdk/10.0.403/Roslyn/bincore/csc.dll" /nullable:enable /nologo /target:exe /out:.probe/Native.dll "@.probe/refs.rsp" Native.cs "$probe/MetadataOnlyMappings.cs" Global.cs
if ($LASTEXITCODE) {throw "csc failed"}
& "$dotnet/dotnet.exe" exec --runtimeconfig "$bin/DndAssetProbe.runtimeconfig.json" .probe/Native.dll > .probe/exports.txt
if ($LASTEXITCODE -or !(Select-String -Path .probe/exports.txt -Pattern "^SCAN 92 230053 0$" -Quiet)) {throw "3745 package survey incomplete or build has changed"}
Copy-Item .probe/exports.txt -Destination exports.txt -Force
}finally{Pop-Location}
