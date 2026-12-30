$ErrorActionPreference='Stop'
$root=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot '../..'))
$source=Get-Content -LiteralPath (Join-Path $root 'runtime/TwoModuleSelectedRole3744.cs') -Raw
$native=Join-Path $root 'runtime/lower-floor-3744/native/DungeonCrawler.exe'
$start=$source.IndexOf('bool repeat=snapshot&&actualFile==')
$end=$source.IndexOf('if(monsterTableBinding!=null)', $start)
if($start -lt 0 -or $end -le $start){throw 'Offline observer extraction anchors missing'}
$checks=$source.Substring($start,$end-$start)
$liveBase='using(var process=Process.GetProcessById(pid))image=process.MainModule.BaseAddress;'
if(-not $checks.Contains($liveBase)){throw 'Live-process base-address statement missing'}
$checks=$checks.Replace($liveBase,'')
$constants=([regex]::Matches($source,'(?m)^ const (?:int TutorialCodeRva|string Tutorial(?:Client|Code)Hash).*;$')|ForEach-Object Value)-join [Environment]::NewLine
if(-not $constants.Contains('TutorialCodeRva') -or -not $constants.Contains('TutorialCodeHash')){throw 'Observer constants missing'}
$offline=@"
using System;
using System.IO;
using System.Linq;
using System.Security.Cryptography;
public static class OfflineObserver3745 {
$constants
 static byte[] file;
 static int sections,sectionTable,optionalHeader;
 static int reads;
 static string Hash(byte[] b){return Convert.ToHexString(SHA256.HashData(b)).ToLowerInvariant();}
 static byte[] Read(IntPtr h,IntPtr image,int rva,int length){
  reads++;
  if(rva==0)return file.Take(length).ToArray();
  for(int n=0;n<sections;n++){
   int at=sectionTable+n*40,va=BitConverter.ToInt32(file,at+12),raw=BitConverter.ToInt32(file,at+16);
   if(rva<va||rva+length>va+raw)continue;
   int offset=BitConverter.ToInt32(file,at+20)+rva-va;
   if(offset<0||offset+length>file.Length)throw new IOException("PE offset outside image");
   return file.Skip(offset).Take(length).ToArray();
  }
  throw new IOException("PE RVA not file-backed "+rva.ToString("x"));
 }
 public static int Verify(string path){
  file=File.ReadAllBytes(path);
  int fileHeader=BitConverter.ToInt32(file,60);
  sections=BitConverter.ToUInt16(file,fileHeader+6);
  optionalHeader=BitConverter.ToUInt16(file,fileHeader+20);
  sectionTable=fileHeader+24+optionalHeader;reads=0;
  string actualFile=Hash(file),expectedFile=TutorialClientHash;
  bool snapshot=true;
  IntPtr h=IntPtr.Zero,image=IntPtr.Zero;
  $checks
  return reads;
 }
}
"@
Add-Type -TypeDefinition $offline
$reads=[OfflineObserver3745]::Verify($native)
[ordered]@{Passed=$true;CheckedPEReads=$reads;GameLaunched=$false;LiveGameProcessRead=$false}|ConvertTo-Json
