using System.Security.Cryptography;
using CUE4Parse.FileProvider;
using CUE4Parse.UE4.Assets;
using CUE4Parse.UE4.Readers;
using CUE4Parse.UE4.Versions;
using Newtonsoft.Json;

if (args.Length != 2)
    throw new ArgumentException("Pass the local DungeonCrawler asset directory and an unused report path.");

var kinds = new[] { "Spell", "Music", "ShapeShift" };
var rows = new List<object>();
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
foreach (var kind in kinds)
{
    var prefix = $"DungeonCrawler/Content/DungeonCrawler/Data/Generated/V2/{kind}/{kind}/";
    var paths = provider.Files.Keys.Where(path => path.StartsWith(prefix, StringComparison.OrdinalIgnoreCase)
        && path.EndsWith(".uasset", StringComparison.OrdinalIgnoreCase))
        .Distinct(StringComparer.Ordinal).Order(StringComparer.Ordinal).ToArray();
    if (paths.Length is < 1 or > 150)
        throw new InvalidDataException($"Unexpected {kind} asset count {paths.Length}.");
    foreach (var path in paths)
    {
        var id = $"DesignData{kind}:{Path.GetFileNameWithoutExtension(path)}";
        var entry = provider.Files[path];
        var bytes = entry.Read();
        var sha256 = Convert.ToHexString(SHA256.HashData(bytes)).ToLowerInvariant();
        try
        {
            if (provider.LoadPackage(entry) is not IoPackage package || package.ExportMap.Length != 1)
                throw new InvalidDataException("Expected a single-export package.");
            var export = package.ExportMap.Single();
            if (package.ResolveObjectIndex(export.ClassIndex)?.Name.ToString() != $"DC{kind}DataAsset")
                throw new InvalidDataException("Unexpected asset type.");
            var offset = checked((int)((ulong)package.Summary.TotalHeaderSize + export.CookedSerialOffset));
            var size = checked((int)export.CookedSerialSize);
            if (size is < 4 or > 16384 || offset > bytes.Length - size)
                throw new InvalidDataException("Unexpected export bounds.");
            using var archive = new FByteArchive(path, bytes.AsSpan(offset, size).ToArray());
            var fields = FighterDefaultsStudy.H(archive);
            if (!fields.Take(3).SequenceEqual(new[] { (0, true), (1, true), (2, true) }))
                throw new InvalidDataException("No matching populated Name/DescData/Classes prefix.");
            var names = package.NameMap.Select(value => value.Name ?? "").ToArray();
            FighterDefaultsStudy.Text(archive);
            FighterDefaultsStudy.N(archive, names);
            FighterDefaultsStudy.N(archive, names);
            archive.ReadFString();
            var count = archive.Read<int>();
            if (count is < 1 or > 32)
                throw new InvalidDataException("No bounded Classes array.");
            var classes = Enumerable.Range(0, count).Select(_ => FighterDefaultsStudy.Id(archive, names)).ToArray();
            if (classes.Any(value => !value.StartsWith("DesignDataPlayerCharacter:Id_PlayerCharacter_", StringComparison.Ordinal)))
                throw new InvalidDataException("Unexpected Classes entry type.");
            rows.Add(new { kind, id, path, sha256, status = "decoded", classes, classPrefixEnd = archive.Position });
        }
        catch (Exception error)
        {
            rows.Add(new { kind, id, path, sha256, status = "unknown", error = error.Message });
        }
    }
}
using var report = new StreamWriter(new FileStream(args[1], FileMode.CreateNew, FileAccess.Write));
report.Write(JsonConvert.SerializeObject(rows, Formatting.Indented));
