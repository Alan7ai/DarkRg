$ErrorActionPreference='Stop'
Set-StrictMode -Version Latest
$source=Get-Content -LiteralPath "$PSScriptRoot/../../../runtime/TutorialSnapshotReader3035.cs" -Raw -Encoding UTF8
$start=$source.IndexOf(' static int FrameLength3745(')
$end=$source.IndexOf(' public static Dictionary<string,object> ReadSnapshot(')
if($start -lt 0 -or $end -le $start){throw 'Missing private collector capacity check'}
$method=$source.Substring($start,$end-$start)
Add-Type -TypeDefinition ("using System; public static class CheckFrame3745 {" + $method + @'
 public static bool Accept(bool final,uint bag,uint equip,uint flags,ulong status,ulong sequence,uint count) {
  var bytes=new byte[32856];
  BitConverter.GetBytes(sequence).CopyTo(bytes,0);
  BitConverter.GetBytes(status).CopyTo(bytes,8);
  BitConverter.GetBytes(count).CopyTo(bytes,72);
  BitConverter.GetBytes(bag).CopyTo(bytes,76);
  BitConverter.GetBytes(equip).CopyTo(bytes,80);
  BitConverter.GetBytes(flags).CopyTo(bytes,84);
  try {
   int length=FrameLength3745(bytes,final);
   return length==(count<=64 ? 32856 : 88+(int)count*512) && length<=35928;
  } catch(InvalidOperationException) {return false;}
 }
}
'@)
$count=0
foreach ($bag in 0..51) {
    foreach ($equip in 0..21) {
        $rows=$bag+$equip
        foreach ($final in @($false,$true)) {
            foreach ($flags in @(1,3,7)) {
                $expected=$rows -le 64 -or ($final -and $flags -eq 7 -and $bag -le 50 -and $equip -le 20)
                if([CheckFrame3745]::Accept($final,$bag,$equip,$flags,100,2,$rows) -ne $expected) {throw "Unexpected capacity $final $flags $bag $equip"}
                $count++
            }
        }
    }
}
if ([CheckFrame3745]::Accept($true,50,20,7,100,1,70) -or
    [CheckFrame3745]::Accept($true,50,20,7,100,0,70) -or
    [CheckFrame3745]::Accept($true,50,20,7,11,2,70) -or
    [CheckFrame3745]::Accept($true,50,20,7,100,2,69) -or
    [CheckFrame3745]::Accept($true,[uint32]::MaxValue,3,7,100,2,2)) {throw 'Incomplete terminal frame admitted'}
Write-Output ("Checked {0} final/entry variants and five damaged frames, using the staged C# reader." -f $count)
