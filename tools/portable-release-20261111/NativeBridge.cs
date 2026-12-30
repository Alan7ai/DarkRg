using System.Diagnostics;
using System.Runtime.InteropServices;
using System.Security.Cryptography;
using System.Text;

internal sealed partial class NativeBridge
{
    internal const string ClientHash = ReleaseHashes.ClientExecutable;
    private const int TutorialStateRva = 0x1452c000;
    private readonly Process client;
    private readonly long creationTime;
    private readonly string executable;
    private readonly string runDirectory;
    private readonly IntPtr imageBase;
    private readonly int imageSize;

    [DllImport("kernel32.dll", SetLastError = true)]
    private static extern IntPtr OpenProcess(uint access, bool inherit, int pid);
    [DllImport("kernel32.dll", SetLastError = true)]
    private static extern bool ReadProcessMemory(IntPtr process, IntPtr address, byte[] buffer, UIntPtr count, out UIntPtr read);
    [DllImport("kernel32.dll", SetLastError = true)]
    private static extern bool WriteProcessMemory(IntPtr process, IntPtr address, byte[] buffer, UIntPtr count, out UIntPtr written);
    [DllImport("kernel32.dll", CharSet = CharSet.Unicode, SetLastError = true)]
    private static extern bool QueryFullProcessImageName(IntPtr process, uint flags, StringBuilder image, ref uint length);
    [DllImport("kernel32.dll", SetLastError = true)]
    private static extern bool GetProcessTimes(IntPtr process, out long creation, out long exit, out long kernel, out long user);
    [DllImport("kernel32.dll")]
    private static extern bool CloseHandle(IntPtr handle);

    internal NativeBridge(Process client, string executable, string runDirectory)
    {
        this.client = client;
        this.executable = Path.GetFullPath(executable);
        this.runDirectory = Path.GetFullPath(runDirectory);
        creationTime = client.StartTime.ToUniversalTime().ToFileTimeUtc();
        var module = client.MainModule ?? throw new IOException("Could not identify the game image.");
        imageBase = module.BaseAddress;
        imageSize = module.ModuleMemorySize;
        using (var stream = File.OpenRead(executable))
            if (!HashMatches(SHA256.HashData(stream), ClientHash))
                throw new IOException("The game executable has changed.");

        IntPtr handle = OpenOwnedProcess(false, out _);
        try { VerifyLoadedImage(handle); }
        finally { CloseHandle(handle); }
    }

    private IntPtr OpenOwnedProcess(bool writable, out IntPtr image)
    {
        if (client.HasExited) throw new IOException("The game has exited.");
        IntPtr handle = OpenProcess(writable ? 0x1038u : 0x1010u, false, client.Id);
        if (handle == IntPtr.Zero) throw new IOException("The game process is unavailable.");
        try
        {
            if (!GetProcessTimes(handle, out long start, out _, out _, out _) || start != creationTime)
                throw new IOException("The game process identity changed.");
            var path = new StringBuilder(32768);
            uint length = (uint)path.Capacity;
            if (!QueryFullProcessImageName(handle, 0, path, ref length) ||
                !string.Equals(Path.GetFullPath(path.ToString()), executable, StringComparison.OrdinalIgnoreCase))
                throw new IOException("The game process path changed.");
            if (writable) VerifyLoadedImage(handle);
            image = imageBase;
            return handle;
        }
        catch
        {
            CloseHandle(handle);
            throw;
        }
    }

    private void VerifyLoadedImage(IntPtr handle)
    {
        // R4 is the only supported image. The inherited core, entry/exit and
        // data section checks guard the fixed record before each publication.
        var spans = new (int Rva, int Bytes, string Digest)[]
        {
            (0x15000000, 44400, "69a5087f144b7935ec42b912ccf276565412624d6409a3e8d8fe3aa41a87ec47"),
            (0x159dd000, 11535, "39d88f20c9c7bd8eeee50cee1e814b70470486f4130bdea01b8b5c1c232cd663"),
            (0x15a04dc0, 1474, "d49bcf72f92b2592c657d7fb842df08076f8e92286dd9aec1ad4a5dc69db4b25"),
            (0x15a05390, 164, "6d0b058f6ab836e80490cf604f9aba6303c66b57f0cdb3ddb8177782b7ebc0bc")
        };
        foreach (var span in spans)
            if (!HashMatches(SHA256.HashData(Read(handle, imageBase, span.Rva, span.Bytes)), span.Digest))
                throw new IOException("The loaded game bridge does not match R4.");
        var calls = new (int Rva, string Bytes)[]
        {
            (0x6a5b234, "E807F05A0E"),
            (0x63b70c5, "E9F6DC640F"),
            (0x66b5ddf, "E8ACF5340F")
        };
        foreach (var call in calls)
            if (!Read(handle, imageBase, call.Rva, call.Bytes.Length / 2).SequenceEqual(Convert.FromHexString(call.Bytes)))
                throw new IOException("The loaded game call site does not match R4.");
        byte[] header = Read(handle, imageBase, 0, 2048);
        int pe = BitConverter.ToInt32(header, 60);
        int table = pe + 24 + BitConverter.ToUInt16(header, pe + 20);
        int sections = BitConverter.ToUInt16(header, pe + 6);
        if (sections != 17 || table < 0 || table + sections * 40 > header.Length)
            throw new IOException("The game image section table changed.");
        for (int index = 0; index < sections; index++)
        {
            int at = table + index * 40;
            if (BitConverter.ToUInt32(header, at + 12) == 0x14523000 &&
                BitConverter.ToUInt32(header, at + 8) == 0xadd000 &&
                BitConverter.ToUInt32(header, at + 36) == 0xc0000040) return;
        }
        throw new IOException("The game's local data section is unavailable.");
    }

    private static bool HashMatches(byte[] digest, string expected) =>
        string.Equals(Convert.ToHexString(digest), expected, StringComparison.OrdinalIgnoreCase);

    private static string Hash(byte[] bytes) => Convert.ToHexString(SHA256.HashData(bytes)).ToLowerInvariant();

    private static byte[] Read(IntPtr handle, IntPtr image, int offset, int length) =>
        Read(handle, unchecked((ulong)IntPtr.Add(image, offset).ToInt64()), length);

    private static byte[] Read(IntPtr handle, ulong address, int length)
    {
        if (length < 0 || length > 1024 * 1024) throw new IOException("Invalid game data length.");
        byte[] bytes = new byte[length];
        if (!TryRead(handle, address, bytes, length, out int read) || read != length)
            throw new IOException("Could not read the local game record.");
        return bytes;
    }

    private static bool TryRead(IntPtr handle, ulong address, byte[] buffer, int length, out int read)
    {
        read = 0;
        if (address < 0x10000 || length <= 0 || length > buffer.Length) return false;
        if (!ReadProcessMemory(handle, new IntPtr(unchecked((long)address)), buffer, (UIntPtr)length, out var count)) return false;
        read = checked((int)count.ToUInt64());
        return read > 0;
    }

    private static void Write(IntPtr handle, IntPtr image, int offset, byte[] bytes)
    {
        if (!WriteProcessMemory(handle, IntPtr.Add(image, offset), bytes, (UIntPtr)bytes.Length, out var written) ||
            written.ToUInt64() != (ulong)bytes.Length)
            throw new IOException("Could not publish the local game record.");
    }

    private T WithReadHandle<T>(Func<IntPtr, ulong, T> reader)
    {
        IntPtr handle = OpenOwnedProcess(false, out IntPtr image);
        try { return reader(handle, unchecked((ulong)image.ToInt64())); }
        finally { CloseHandle(handle); }
    }

    internal bool HasPossessedPawn(string pawnKey) => WithReadHandle((handle, image) =>
        CheckLocalController(handle, image, image + (uint)imageSize, Convert.ToUInt64(pawnKey[2..], 16)));

    private static bool CheckLocalController(IntPtr handle, ulong image, ulong imageEnd, ulong expectedPawn)
    {
        // Same native links used by RuntimeInputGraphScanner's observe-only route.
        ulong subsystemClass = BitConverter.ToUInt64(Read(handle, image + 0xe3ea620, 8));
        ulong objects = BitConverter.ToUInt64(Read(handle, image + 0xe230000, 8));
        int count = BitConverter.ToInt32(Read(handle, image + 0xe230008, 4));
        if (subsystemClass < 0x10000 || objects < 0x10000 || count is <= 0 or > 4_194_304) return false;
        const int stride = 0x18;
        const int capacity = 0x10000;
        byte[] chunk = new byte[capacity * stride];
        byte[] header = new byte[0x28];
        for (int start = 0; start < count; start += capacity)
        {
            ulong pointer = BitConverter.ToUInt64(Read(handle, objects + (ulong)(start / capacity * 8), 8));
            if (pointer < 0x10018) continue;
            int length = Math.Min(capacity, count - start) * stride;
            ulong chunkStart = LocateObjectChunk(handle, pointer, length, image, imageEnd, header);
            if (chunkStart == 0 || !TryRead(handle, chunkStart, chunk, length, out int read)) continue;
            for (int offset = 0; offset <= read - stride; offset += stride)
            {
                ulong address = BitConverter.ToUInt64(chunk, offset);
                if (!TryRead(handle, address, header, header.Length, out int bytes) || bytes != header.Length ||
                    BitConverter.ToUInt64(header, 0x10) != subsystemClass) continue;
                ulong player = BitConverter.ToUInt64(header, 0x20);
                if (PossessedByLocalPlayer(handle, player, expectedPawn, image, imageEnd)) return true;
            }
        }
        return false;
    }

    private static ulong LocateObjectChunk(IntPtr handle, ulong pointer, int length, ulong image, ulong imageEnd, byte[] header)
    {
        ulong best = 0;
        int bestScore = 0;
        var probe = new byte[Math.Min(0x100, length)];
        foreach (int offset in new[] { 0, 8, 16, 24, -8, -16, -24 })
        {
            ulong address = (ulong)((long)pointer + offset);
            if (!TryRead(handle, address, probe, probe.Length, out int read)) continue;
            int score = 0;
            for (int item = 0; item <= read - 0x18; item += 0x18)
            {
                ulong candidate = BitConverter.ToUInt64(probe, item);
                if (TryRead(handle, candidate, header, header.Length, out int bytes) && bytes == header.Length &&
                    BitConverter.ToUInt64(header) >= image && BitConverter.ToUInt64(header) < imageEnd) score++;
            }
            if (score > bestScore) { best = address; bestScore = score; }
        }
        return best;
    }

    private static bool PossessedByLocalPlayer(IntPtr handle, ulong player, ulong pawn, ulong image, ulong imageEnd)
    {
        var link = new byte[8];
        if (player < 0x10000 || !TryRead(handle, player + 0x30, link, 8, out int linkRead) || linkRead != 8) return false;
        ulong controller = BitConverter.ToUInt64(link);
        byte[] body = new byte[0x428];
        if (!TryRead(handle, controller, body, body.Length, out int read) || read != body.Length) return false;
        ulong vtable = BitConverter.ToUInt64(body);
        if (vtable < image || vtable >= imageEnd || BitConverter.ToUInt64(body, 0x2e8) != pawn ||
            BitConverter.ToUInt64(body, 0x348) != player || BitConverter.ToUInt64(body, 0x350) < 0x10000 ||
            BitConverter.ToUInt64(body, 0x420) < 0x10000) return false;
        byte[] root = Read(handle, pawn + 0x1b8, 8);
        byte[] location = Read(handle, BitConverter.ToUInt64(root) + 0x148, 24);
        return Enumerable.Range(0, 3).All(i => double.IsFinite(BitConverter.ToDouble(location, i * 8))) &&
            BitConverter.ToUInt64(Read(handle, controller + 0x2e8, 8)) == pawn &&
            BitConverter.ToUInt64(Read(handle, player + 0x30, 8)) == controller;
    }
}
