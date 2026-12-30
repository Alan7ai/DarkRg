$ErrorActionPreference = 'Stop'
Push-Location $PSScriptRoot
try {
    $blender = (Get-Command blender.exe -CommandType Application -ErrorAction Stop).Source
    if ($args -contains 'export' -or $args -contains 'preview' -or $args -contains 'study') {
        & $blender -t 6 -b --factory-startup --disable-autoexec '../../../../research/gpt-model-branch/Input/03_GPT_V2.blend' --python-exit-code 1 -P bake.py -- @args
        if ($LASTEXITCODE) { throw "Blender bake exit $LASTEXITCODE" }
    }
    & $blender -t 6 -b --factory-startup --disable-autoexec --python-exit-code 1 -P verify.py -- @args
    if ($LASTEXITCODE) { throw "Blender verify exit $LASTEXITCODE" }
} finally {
    Pop-Location
}
