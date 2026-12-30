using CUE4Parse.MappingsProvider;

// Allows package header construction only. This is intentionally NOT a schema
// for decoding properties; the metadata path never evaluates ExportsLazy.
sealed class MetadataOnlyMappings : ITypeMappingsProvider
{
    public TypeMappings MappingsForGame { get; } = new();
    public void Load(string path, StringComparer? comparer = null) => throw new NotSupportedException();
    public void Load(byte[] data, StringComparer? comparer = null) => throw new NotSupportedException();
    public void Reload() => throw new NotSupportedException();
}
