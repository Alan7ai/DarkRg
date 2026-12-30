using System.Security.Cryptography;
using CUE4Parse.FileProvider;
using CUE4Parse.UE4.Assets;
using CUE4Parse.UE4.Readers;
using CUE4Parse.UE4.Versions;
using Newtonsoft.Json;

if (args.Length != 1)
    throw new ArgumentException("Pass the local DungeonCrawler asset directory.");



using var provider = new DefaultFileProvider(args[0], SearchOption.AllDirectories,
    new VersionContainer(EGame.GAME_UE5_8), StringComparer.OrdinalIgnoreCase)
{
    ReadScriptData = true,
    ReadShaderMaps = false,
    SkipReferencedTextures = true,
    UseLazyPackageSerialization = true,
    MappingsContainer = new MetadataOnlyMappings()
};
provider.Initialize();
await provider.MountAsync();
foreach(var kind in new[]{"DemonArmor","Slayer","WeaponMastery","SpearProficiency"}){
 var path=$"DungeonCrawler/Content/DungeonCrawler/Data/Generated/V2/IdTagGroup/IdTagGroup/Id_IdTagGroup_{kind}.uasset";
 var entry=provider.Files[path];
 var bytes=entry.Read();
 var package=(IoPackage)provider.LoadPackage(entry);
 var export=package.ExportMap.Single();
 var offset=checked((int)((ulong)package.Summary.TotalHeaderSize+export.CookedSerialOffset));
 var data=bytes.AsSpan(offset,(int)export.CookedSerialSize).ToArray();
 using var archive=new FByteArchive(path,data);
 var fields=FighterDefaultsStudy.H(archive);
 var names=package.NameMap.Select(value=>value.Name??"").ToArray();
 if(!fields.SequenceEqual(new[]{(0,true),(1,true)})) throw new InvalidDataException("Unexpected group layout");
 var count=archive.Read<int>();
 if(count<1 || count>256) throw new InvalidDataException("Unexpected group size");
 var tags=new List<string>();
 for(var i=0;i<count;i++){
   if(!FighterDefaultsStudy.H(archive).SequenceEqual(new[]{(0,true)})) throw new InvalidDataException("Unexpected member");
   tags.Add(FighterDefaultsStudy.Tag(archive,names));
 }
 if(tags.Any(t=>!t.StartsWith("Id.Item.")) || archive.Length-archive.Position!=24) throw new InvalidDataException("Invalid item tags");
 Console.WriteLine(JsonConvert.SerializeObject(new{kind,path,sha256=Convert.ToHexString(SHA256.HashData(bytes)).ToLowerInvariant(),tags}));
}
