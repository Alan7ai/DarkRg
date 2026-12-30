#nullable disable
using System.Globalization;
using System.Runtime.InteropServices;
using System.Text;
internal static class DndRuntimeInputGraphScanner {
    [DllImport("kernel32.dll", SetLastError = true)]
    private static extern bool ReadProcessMemory(IntPtr process, IntPtr address, byte[] buffer, UIntPtr count, out UIntPtr read);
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

    public static bool TryReadNativeFName(IntPtr handle, ulong moduleStart, ulong raw, out string name)
    {
        name = null;
        int read;
        byte[] ready = new byte[1];
        if (!TryRead(handle, moduleStart + 0xe164108, ready, 1, out read) || read != 1 || ready[0] == 0)
            return false;
        uint id = unchecked((uint)raw);
        uint number = unchecked((uint)(raw >> 32));
        // Native ToString 16CEA70: allocator global E164380, Blocks+10,
        // block=id>>16, entry=blockPointer+2*(id&FFFF). Never infer page bases.
        uint blockIndex = id >> 16;
        if (blockIndex > 8191) return false; // bounded observer limit, not a type proof
        byte[] pointer = new byte[8];
        if (!TryRead(handle, moduleStart + 0xe164380 + 0x10 + blockIndex * 8UL,
            pointer, 8, out read) || read != 8) return false;
        ulong block = BitConverter.ToUInt64(pointer, 0);
        if (block < 0x10000) return false;
        ulong entry = block + (id & 0xffff) * 2UL;
        byte[] headerBytes = new byte[2];
        if (!TryRead(handle, entry, headerBytes, 2, out read) || read != 2) return false;
        ushort header = BitConverter.ToUInt16(headerBytes, 0);
        int length = header >> 6;
        bool wide = (header & 1) != 0;
        if (length <= 0 || length > 1023) return false;
        byte[] text = new byte[length * (wide ? 2 : 1)];
        if (!TryRead(handle, entry + 2, text, text.Length, out read) || read != text.Length) return false;
        if (wide)
        {
            try { name = new UnicodeEncoding(false, false, true).GetString(text); }
            catch (DecoderFallbackException) { return false; }
        }
        else
        {
            // The native narrow conversion sign-extends bytes. Restrict the
            // observer to ASCII instead of guessing a locale for other names.
            foreach (byte value in text) if (value >= 0x80 || value == 0) return false;
            name = Encoding.ASCII.GetString(text);
        }
        if (number != 0) name += "_" + (number - 1).ToString(CultureInfo.InvariantCulture);
        return true;
    }
    internal static bool CheckLocalController(IntPtr handle, ulong image, ulong imageEnd, ulong expectedPawn)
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
