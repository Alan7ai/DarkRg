using System;
using System.IO;
using System.Linq;
using CUE4Parse.FileProvider;
using CUE4Parse.UE4.Versions;
using CUE4Parse.UE4.Assets;
using CUE4Parse.UE4.Readers;
using CUE4Parse.UE4.Assets.Objects.Unversioned;
using Newtonsoft.Json;
using var provider = new DefaultFileProvider(@".\runtime\client\DungeonCrawler",SearchOption.AllDirectories,new VersionContainer(EGame.GAME_UE5_8),StringComparer.OrdinalIgnoreCase){UseLazyPackageSerialization=true};
provider.Initialize();
provider.MappingsContainer=new MetadataOnlyMappings();
await provider.MountAsync();
var folder="DungeonCrawler/Content/DungeonCrawler/Props/Common/Statue/";
foreach(var file in new[]{"BP_StatueCursedLuck.uasset","Meshes/SM_Cursed_Shrine_Fortune_01.uasset","Meshes/SM_Cursed_Shrine_Fortune_01.ubulk","Materials/MI_Cursed_Shrine_Fortune_01.uasset"}) {
var name=Path.GetFileName(file);
var f=provider.Files[folder+file]; var bytes=f.Read();
var path=name+".bin";
if(File.Exists(path)){
 if (!File.ReadAllBytes(path).SequenceEqual(bytes)) throw new InvalidDataException("Source changed. Use separate reference directory: "+name);
}else{
 using var dst = new FileStream(path,FileMode.CreateNew,FileAccess.Write);
 dst.Write(bytes);
}
Console.WriteLine($"{name} size {bytes.Length}");
if (!file.EndsWith("uasset"))continue;
var p=(IoPackage)provider.LoadPackage(f);
for(int i=0;i<p.ImportMap.Length;i++)Console.WriteLine($"Import {-i-1} {p.ResolveObjectIndex(p.ImportMap[i])?.Name}");
int k=0;
foreach(var e in p.ExportMap){
var offset=checked((int)e.CookedSerialOffset+p.Summary.TotalHeaderSize);
var n=checked((int)e.CookedSerialSize);
using var ar=new FByteArchive(name,bytes.AsSpan(offset,n).ToArray());
var h=new FUnversionedHeader(ar);
var fields=new System.Collections.Generic.List<object>();
if(h.HasValues){var it=new FIterator(h);do {fields.Add(it.Current);} while(it.MoveNext());}
Console.WriteLine($"Export {++k} {p.NameMap[e.ObjectName.NameIndex].Name} {p.ResolveObjectIndex(e.ClassIndex)?.Name} {offset} {n} {ar.Position} {JsonConvert.SerializeObject(fields)}");
}
}
var paths=new[]{"BP_StatueCursedLuck","Meshes/SM_Cursed_Shrine_Fortune_01","Materials/MI_Cursed_Shrine_Fortune_01","Materials/Outline/MI_Outline2"};
var lookup=paths.ToDictionary(s=>CUE4Parse.UE4.IO.Objects.FPackageId.FromName("/Game/DungeonCrawler/Props/Common/Statue/"+s).id,s=>s);
int seen=0,containers=0,optional=0;
foreach(var reader in provider.MountedVfs.OfType<CUE4Parse.UE4.IO.IoStoreReader>().OrderBy(r=>r.Name)){
 var h=reader.ContainerHeader;
 if(h==null){Console.WriteLine($"NO_HEADER {reader.Name}");continue;}
 containers++;
 optional+=h.OptionalSegmentStoreEntries?.Length??0;
 if(h.PackageIds.Length!=h.StoreEntries.Length)throw new InvalidDataException(reader.Name);
 for(int i=0;i<h.StoreEntries.Length;i++){
  seen++;
  var e=h.StoreEntries[i];
  foreach(var p in e.ImportedPackages??[]){
   if(lookup.TryGetValue(p.id,out var target)){
    var parent=h.PackageIds[i];
    var src=provider.FilesById.TryGetValue(parent,out var file)?file.Path:parent.id.ToString();
    Console.WriteLine($"REVERSE {target} {reader.Name} {src}");
   }
  }
 }
}
Console.WriteLine($"SCAN {containers} {seen} {optional}");

