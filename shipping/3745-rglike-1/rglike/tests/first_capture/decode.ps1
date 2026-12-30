$ErrorActionPreference = 'Stop'
Add-Type -Path (Join-Path $PSScriptRoot '../../../runtime/TutorialItemDecoder3033.cs')

$identity = [uint64]9007199254741001
$row = [byte[]]::new(512)
$properties = [byte[]]::new(72)

function Set-UInt64($bytes, $index, [uint64]$value) {
    [BitConverter]::GetBytes($value).CopyTo($bytes, $index)
}
function Set-Int32($bytes, $index, [int]$value) {
    [BitConverter]::GetBytes($value).CopyTo($bytes, $index)
}

Set-UInt64 $row 0 $identity
Set-Int32 $row 8 3
Set-Int32 $row 12 10
Set-UInt64 $row 16 $identity
Set-UInt64 $row 24 1
Set-UInt64 $row 32 2
Set-Int32 $row 48 1
Set-UInt64 $row (16 + 0x118) 0x20000
Set-Int32 $row (16 + 0x120) 2
Set-Int32 $row (16 + 0x124) 2

Set-UInt64 $properties 0 3
Set-UInt64 $properties 8 4
Set-Int32 $properties 16 35
Set-UInt64 $properties 36 3
Set-UInt64 $properties 44 5
Set-Int32 $properties 52 -45

$names = @('None', 'ItemData', 'Id_Item_BattleAxe_1001', 'DesignDataItemPropertyType',
    'Id_ItemPropertyType_Effect_PhysicalWeaponDamage', 'Id_ItemPropertyType_Effect_MoveSpeed')
$read = [Func[uint64, int, byte[]]] {
    param([uint64]$address, [int]$length)
    if ($address -ne 0x20000 -or $length -ne $properties.Length) { throw 'Unexpected fixture read' }
    return ,$properties
}
$name = [Func[uint64, string]] { param([uint64]$index) return $names[[int]$index] }
[TutorialItemDecoder3033]::Item($row, $read, $name) | ConvertTo-Json -Compress -Depth 10
