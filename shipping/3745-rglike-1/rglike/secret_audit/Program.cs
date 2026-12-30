using System.Security.Cryptography;
using System.Text.Json;
using System.Text.RegularExpressions;
using CUE4Parse.FileProvider;
using CUE4Parse.UE4.Assets;
using CUE4Parse.UE4.Assets.Objects.Unversioned;
using CUE4Parse.UE4.IO.Objects;
using CUE4Parse.UE4.Readers;
using CUE4Parse.UE4.Versions;

if (args.Length != 3)
{
    Console.Error.WriteLine("Arguments: client-root input-package-paths.json output.json");
    return 2;
}

var paths = JsonSerializer.Deserialize<string[]>(File.ReadAllText(args[1]))!;
using var provider = new DefaultFileProvider(args[0], SearchOption.AllDirectories,
    new VersionContainer(EGame.GAME_UE5_8), StringComparer.OrdinalIgnoreCase)
{
    ReadScriptData = false,
    ReadShaderMaps = false,
    SkipReferencedTextures = true,
    UseLazyPackageSerialization = true,
    MappingsContainer = new MetadataOnlyMappings(),
};
provider.Initialize();
Console.Error.WriteLine($"Mounted {await provider.MountAsync()} containers.");

var results = new List<object>();
var failures = 0;
foreach (var path in paths)
{
    try
    {
        if (!provider.TryGetGameFile(path, out var file) || provider.LoadPackage(file) is not IoPackage package)
            throw new InvalidDataException("Package not found or not in IoStore.");
        var raw = file.Read();
        string? NameOf(FPackageObjectIndex index) =>
            package.ResolveObjectIndex(index)?.Name.ToString();
        var imports = package.ImportMap.Select((index, i) => new
        {
            index = -i - 1,
            name = NameOf(index),
        }).ToArray();
        var exports = new List<object>();
        for (int i = 0; i < package.ExportMap.Length; i++)
        {
            var entry = package.ExportMap[i];
            string? name = package.NameMap[entry.ObjectName.NameIndex].Name;
            if (entry.ObjectName.ExtraIndex != 0)
                name += "_" + (entry.ObjectName.ExtraIndex - 1);
            var cls = NameOf(entry.ClassIndex);
            var outer = NameOf(entry.OuterIndex);
            var offset = checked((int)((ulong)package.Summary.TotalHeaderSize + entry.CookedSerialOffset));
            var size = checked((int)entry.CookedSerialSize);
            object? body = null;
            if (Regex.IsMatch($"{name} {cls} {outer}", "Link|Hidden|Secret|Lever|Switch|Button|Sequence|Trigger|Door|Portcullis|MovieScene|SceneComponent|GameSpawner|MeshComponent|PlayerStart|Blockout|BlockingVolume|ActivateState", RegexOptions.IgnoreCase)
                && size >= 2 && size <= 8192 && offset >= 0 && size <= raw.Length - offset)
            {
                var bytes = raw.AsSpan(offset, size).ToArray();
                try
                {
                    using var archive = new FByteArchive(path, bytes);
                    var header = new FUnversionedHeader(archive);
                    var fields = new List<object>();
                    if (header.HasValues)
                    {
                        var iterator = new FIterator(header);
                        do
                        {
                            var (index, nonzero) = iterator.Current;
                            fields.Add(new { index, nonzero });
                        } while (iterator.MoveNext() && fields.Count < 2048);
                    }
                    body = new { fields, hex = Convert.ToHexString(bytes.AsSpan((int)archive.Position)) };
                }
                catch (Exception error)
                {
                    body = new { error = error.Message, hex = Convert.ToHexString(bytes) };
                }
            }
            exports.Add(new { index = i, name, cls, outer, offset, size, body });
        }
        var names = package.NameMap.Select(name => name.Name).ToArray();
        var importedPackages = package.ImportedPackages.Value.Select(item => item?.Name).ToArray();
        results.Add(new { path, sha256 = Convert.ToHexString(SHA256.HashData(raw)), names, importedPackages, imports, exports });
        Console.Error.WriteLine($"Read {path} with {exports.Count} exports.");
    }
    catch (Exception error)
    {
        failures++;
        results.Add(new { path, error = error.Message });
        Console.Error.WriteLine($"Failed {path}: {error}");
    }
}
File.WriteAllText(args[2], JsonSerializer.Serialize(results));
return failures == 0 ? 0 : 1;
