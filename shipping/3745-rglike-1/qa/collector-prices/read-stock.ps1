param([string]$Indices = '1351')
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '../../../..')).Path
$codec = Join-Path $root 'tools/DndAssetProbe/bin/Release/net10.0/OodleSharp.dll'
[void][Reflection.Assembly]::LoadFrom($codec)
Add-Type -ReferencedAssemblies $codec -CompilerOptions '/nowarn:1701' -TypeDefinition @'
using System;
using System.IO;
public static class CollectorStock {
    static int Int(byte[] a, int pos) => BitConverter.ToInt32(a, pos);
    static long Wide(byte[] a, int pos, int n, bool big = false) {
        long v = 0;
        for (int j=0; j<n; ++j) v = 256*v + a[pos + (big ? j : n-1-j)];
        return v;
    }
    public static byte[] Read(string stem, int index) {
        byte[] t = File.ReadAllBytes(stem+".utoc");
        int count = Int(t,24), header = Int(t,20), blockSize = Int(t,44);
        if (t[16]!=8 || (t[80]&2)!=0 || Int(t,32)!=12 || blockSize!=65536 || index>=count)
            throw new InvalidDataException();
        int table = header + count*22 + 4*(Int(t,84)+Int(t,96));
        int pos = header + count*12 + index*10;
        long start = Wide(t,pos,5,true);
        int size = checked((int)Wide(t,pos+5,5,true));
        byte[] result = new byte[size];
        using var f = File.OpenRead(stem+".ucas");
        for (int used=0; used<size;) {
            int p = table + (int)((start+used)/blockSize)*12;
            f.Position = Wide(t,p,5);
            byte[] source = new byte[Wide(t,p+5,3)], block = new byte[Wide(t,p+8,3)];
            f.ReadExactly(source);
            if (t[p+11]==0 && source.Length==block.Length) block = source;
            else if (t[p+11]!=1 || OodleSharp.OodleDecompressor.Decompress(source,block)!=block.Length)
                throw new InvalidDataException();
            int skip = (int)((start+used)%blockSize), take = Math.Min(block.Length-skip,size-used);
            if (take<=0) throw new InvalidDataException();
            Array.Copy(block,skip,result,used,take);
            used += take;
        }
        return result;
    }
}
'@
$stem = Join-Path $root 'runtime/client/DungeonCrawler/Content/Paks/pakchunk500-Windows_0_P'
foreach ($index in $Indices.Split(',')) {
    [Convert]::ToBase64String([CollectorStock]::Read($stem,[int]$index))
}
