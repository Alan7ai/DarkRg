using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Globalization;
using System.Runtime.InteropServices;
using System.Text;

public static class DndRuntimeInputGraphScanner
{
    public const string InputBindingEvidenceVersion = "20261030-native-start-cache-v23";
    public const string AccountDataEvidenceVersion259 = "259-bounded-pawn-account-data-v1";
    private static byte[] correlationScope;
    public static void ConfigureReadinessCorrelation(string runScope)
    {
        if (string.IsNullOrWhiteSpace(runScope)) throw new ArgumentException("Run scope is required");
        runScope = System.IO.Path.GetFullPath(runScope).TrimEnd('\\', '/').ToUpperInvariant();
        byte[] key;
        using (var sha = System.Security.Cryptography.SHA256.Create()) key = sha.ComputeHash(Encoding.UTF8.GetBytes(runScope));
        if (correlationScope != null && HexBytes(correlationScope) != HexBytes(key))
            throw new InvalidOperationException("A scanner process cannot change correlation scope");
        correlationScope = key;
    }

    private static string ReadControllerAssociation(IntPtr handle, ulong controller, byte[] body)
    {
        // Native668F570 copies ControllerAF8 before the manager lookup.
        return ReadNativeIdentifierAssociation(handle, controller, body, 0xaf8, "controller");
    }

    private static string ReadNativeIdentifierAssociation(IntPtr handle, ulong owner, byte[] body, int offset, string source)
    {
        if (correlationScope == null) return "{\"Status\":\"correlation_scope_unset\"}";
        ulong data = BitConverter.ToUInt64(body, offset);
        int count = BitConverter.ToInt32(body, offset + 8), capacity = BitConverter.ToInt32(body, offset + 12);
        string bounds = ",\"ObservedCount\":" + count + ",\"ObservedCapacity\":" + capacity;
        if (data < 0x10000 || count < 2 || count > 257 || capacity < count || capacity > 4096)
            return "{\"Status\":\"" + source + "_identifier_bounds_unproven\"" + bounds + "}";
        byte[] value = new byte[count * 2], repeat = new byte[count * 2], after = new byte[16]; int read;
        if (!TryRead(handle, data, value, value.Length, out read) || read != value.Length)
            return "{\"Status\":\"" + source + "_identifier_unreadable\"" + bounds + "}";
        if (value[value.Length - 1] != 0 || value[value.Length - 2] != 0)
            return "{\"Status\":\"" + source + "_identifier_unterminated\",\"TerminatingZero\":false" + bounds + "}";
        try { new UnicodeEncoding(false, false, true).GetCharCount(value, 0, value.Length - 2); }
        catch (DecoderFallbackException) { return "{\"Status\":\"" + source + "_identifier_encoding_unproven\"}"; }
        if (!TryRead(handle, owner + (ulong)offset, after, 16, out read) || read != 16 ||
            BitConverter.ToUInt64(after, 0) != data || BitConverter.ToInt32(after, 8) != count || BitConverter.ToInt32(after, 12) != capacity ||
            !TryRead(handle, data, repeat, repeat.Length, out read) || read != repeat.Length || HexBytes(repeat) != HexBytes(value))
            return "{\"Status\":\"" + source + "_identifier_changed\"}";
        byte[] digest;
        using (var hmac = new System.Security.Cryptography.HMACSHA256(correlationScope)) digest = hmac.ComputeHash(value, 0, value.Length - 2);
        return "{\"Status\":\"same_run_identifier_digest\",\"Utf16Units\":" + (count - 1) +
            ",\"Digest\":\"" + HexBytes(digest) + "\",\"SelectedPlayerAccepted\":false}";
    }
    private static int activeMoveSampler, moveSamplerSamples;
    public static int MoveSamplerSampleCount { get { return System.Threading.Volatile.Read(ref moveSamplerSamples); } }
    [StructLayout(LayoutKind.Sequential)]
    private struct MemoryBasicInformation
    {
        public UIntPtr BaseAddress;
        public UIntPtr AllocationBase;
        public uint AllocationProtect;
        public ushort PartitionId;
        public UIntPtr RegionSize;
        public uint State;
        public uint Protect;
        public uint Type;
    }

    [DllImport("kernel32.dll", SetLastError = true)]
    private static extern IntPtr OpenProcess(uint access, bool inherit, int processId);

    [DllImport("kernel32.dll", SetLastError = true)]
    private static extern bool ReadProcessMemory(
        IntPtr process,
        IntPtr address,
        byte[] buffer,
        UIntPtr size,
        out UIntPtr read);

    [DllImport("kernel32.dll")]
    private static extern bool CloseHandle(IntPtr handle);

    [DllImport("kernel32.dll", SetLastError = true)]
    private static extern UIntPtr VirtualQueryEx(
        IntPtr process,
        IntPtr address,
        out MemoryBasicInformation information,
        UIntPtr length);

    private const uint MemCommit = 0x1000;
    private const uint MemPrivate = 0x20000;
    private const uint PageNoAccess = 0x01;
    private const uint PageGuard = 0x100;
    private const int BufferSize = 1024 * 1024;
    private const int ObjectHeaderSize = 0x28;

    private static bool IsReadable(uint protect)
    {
        if ((protect & PageNoAccess) != 0 || (protect & PageGuard) != 0) return false;
        uint access = protect & 0xff;
        return access == 0x02 || access == 0x04 || access == 0x06 ||
               access == 0x20 || access == 0x40 || access == 0x80;
    }

    private static bool Read(
        IntPtr handle,
        ulong address,
        byte[] buffer,
        int count,
        out int bytesRead)
    {
        UIntPtr read;
        bool ok = ReadProcessMemory(
            handle,
            new IntPtr(unchecked((long)address)),
            buffer,
            new UIntPtr((uint)count),
            out read);
        bytesRead = ok ? checked((int)read.ToUInt64()) : 0;
        return ok;
    }

    private static ulong ReadUInt64(IntPtr handle, ulong address)
    {
        byte[] buffer = new byte[8];
        int read;
        if (!Read(handle, address, buffer, buffer.Length, out read) || read != buffer.Length) {
            throw new System.ComponentModel.Win32Exception(Marshal.GetLastWin32Error());
        }
        return BitConverter.ToUInt64(buffer, 0);
    }

    private static bool TryRead(
        IntPtr handle,
        ulong address,
        byte[] buffer,
        int count,
        out int bytesRead)
    {
        bytesRead = 0;
        if (address < 0x10000 || count <= 0 || buffer == null || count > buffer.Length) return false;
        return Read(handle, address, buffer, count, out bytesRead) && bytesRead > 0;
    }

    private static string Hex(ulong value)
    {
        return "0x" + value.ToString("X", CultureInfo.InvariantCulture);
    }

    private static string HexBytes(byte[] bytes)
    {
        return BitConverter.ToString(bytes).Replace("-", "").ToLowerInvariant();
    }

    private static string FindPointerOffsets(
        IntPtr handle,
        ulong objectAddress,
        ulong pointer,
        int span)
    {
        if (objectAddress < 0x10000 || pointer < 0x10000 || span <= 0) return null;
        List<string> hits = new List<string>();
        byte[] chunk = new byte[0x200];
        for (int block = 0; block < span; block += chunk.Length)
        {
            int read;
            if (!TryRead(handle, objectAddress + (ulong)block, chunk, chunk.Length, out read) ||
                read < 8)
            {
                continue;
            }
            for (int offset = 0; offset <= read - 8; offset += 8)
            {
                if (BitConverter.ToUInt64(chunk, offset) == pointer)
                {
                    hits.Add((block + offset).ToString());
                }
            }
        }
        return hits.Count == 0 ? null : string.Join(",", hits);
    }

    private static int Find(byte[] data, int length, byte[] needle, int start)
    {
        if (needle.Length == 0 || length < needle.Length || start < 0) return -1;
        for (int index = start; index <= length - needle.Length; index++)
        {
            int offset = 0;
            while (offset < needle.Length && data[index + offset] == needle[offset]) offset++;
            if (offset == needle.Length) return index;
        }
        return -1;
    }

    private static void AddNameHit(
        List<string> hits,
        IntPtr handle,
        ulong textAddress,
        string text,
        ulong blockBase)
    {
        byte[] headerBytes = new byte[2];
        int read;
        if (!Read(handle, textAddress - 2, headerBytes, headerBytes.Length, out read) ||
            read != headerBytes.Length)
        {
            return;
        }

        ushort header = BitConverter.ToUInt16(headerBytes, 0);
        int encodedLength = (header >> 6) & 0x3ff;
        if (encodedLength != text.Length || (header & 1) != 0) return;

        ulong strideOffset = (textAddress - blockBase) / 2;
        hits.Add(
            "{\"Address\":\"" + Hex(textAddress) +
            "\",\"HeaderHex\":\"" + headerBytes[1].ToString("x2") + headerBytes[0].ToString("x2") +
            "\",\"Low16Index\":" + (strideOffset & 0xffff) +
            ",\"Text\":\"" + text.Replace("\\", "\\\\").Replace("\"", "\\\"") + "\"}");
    }

    public static string Scan(
        int processId,
        long moduleBase,
        int moduleSize,
        long playerPointer)
    {
        if (moduleBase <= 0 || moduleSize <= 0 || playerPointer <= 0) {
            throw new ArgumentException("A positive module base, module size, and player pointer are required");
        }

        ulong subsystemClassRva = 0xe3ea620;
        ulong mappingContextClassRva = 0xe3ea108;
        ulong subsystemClassStorage = unchecked((ulong)moduleBase) + subsystemClassRva;
        ulong mappingContextClassStorage = unchecked((ulong)moduleBase) + mappingContextClassRva;
        ulong moduleEnd = unchecked((ulong)moduleBase) + unchecked((uint)moduleSize);
        ulong player = unchecked((ulong)playerPointer);

        string[] names =
        {
            "IMC_KBM_Movement",
            "InputMappingContext",
            "ClientRestart",
            "AddMappingContext",
            "EnhancedInputLocalPlayerSubsystem"
        };
        byte[][] needles = Array.ConvertAll(names, Encoding.ASCII.GetBytes);
        List<string> nameHits = new List<string>();
        List<string> subsystemObjects = new List<string>();
        List<string> mappingContextObjects = new List<string>();

        using (Process process = Process.GetProcessById(processId))
        {
            IntPtr handle = OpenProcess(0x1010, false, processId);
            if (handle == IntPtr.Zero) {
                throw new System.ComponentModel.Win32Exception(Marshal.GetLastWin32Error());
            }

            try
            {
                ulong subsystemClass = ReadUInt64(handle, subsystemClassStorage);
                ulong mappingContextClass = ReadUInt64(handle, mappingContextClassStorage);
                if (subsystemClass == 0 || mappingContextClass == 0) {
                    return "{\"Error\":\"One or both runtime UClass globals are still zero\"," +
                        "\"SubsystemClass\":" + '"' + Hex(subsystemClass) + '"' +
                        ",\"MappingContextClass\":" + '"' + Hex(mappingContextClass) + "\"}";
                }

                byte[] buffer = new byte[BufferSize + 64];
                long scanned = 0;
                long regionCount = 0;
                long address = 0x10000;
                long limit = 0x00007ffffffeffffL;
                UIntPtr querySize = new UIntPtr((uint)Marshal.SizeOf(typeof(MemoryBasicInformation)));

                while (address < limit)
                {
                    MemoryBasicInformation info;
                    if (VirtualQueryEx(
                        handle,
                        new IntPtr(address),
                        out info,
                        querySize).ToUInt64() == 0)
                    {
                        address += 0x10000;
                        continue;
                    }

                    long baseAddress = checked((long)info.BaseAddress.ToUInt64());
                    long regionSize = checked((long)info.RegionSize.ToUInt64());
                    if (regionSize <= 0) break;
                    long nextAddress = baseAddress + regionSize;
                    if (info.State != MemCommit || info.Type != MemPrivate || !IsReadable(info.Protect)) {
                        address = nextAddress;
                        continue;
                    }

                    regionCount++;
                    ulong blockBase = unchecked((ulong)baseAddress) & ~0xffffUL;
                    long cursor = baseAddress;
                    while (cursor < nextAddress)
                    {
                        int request = (int)Math.Min(BufferSize, nextAddress - cursor);
                        int read;
                        if (Read(
                            handle,
                            unchecked((ulong)cursor),
                            buffer,
                            request,
                            out read) && read >= ObjectHeaderSize)
                        {
                            scanned += read;
                            for (int offset = 0; offset <= read - ObjectHeaderSize; offset += 8)
                            {
                                ulong objectAddress = unchecked((ulong)(cursor + offset));
                                ulong classPointer = BitConverter.ToUInt64(buffer, offset + 0x10);
                                if (classPointer != subsystemClass && classPointer != mappingContextClass) {
                                    continue;
                                }

                                ulong vtable = BitConverter.ToUInt64(buffer, offset);
                                if (vtable < unchecked((ulong)moduleBase) || vtable >= moduleEnd) continue;

                                ulong name = BitConverter.ToUInt64(buffer, offset + 0x18);
                                ulong outer = BitConverter.ToUInt64(buffer, offset + 0x20);
                                uint flags = BitConverter.ToUInt32(buffer, offset + 0x08);
                                int internalIndex = BitConverter.ToInt32(buffer, offset + 0x0c);
                                bool subsystem = classPointer == subsystemClass;
                                string item =
                                    "{\"Address\":\"" + Hex(objectAddress) +
                                    "\",\"Vtable\":\"" + Hex(vtable) +
                                    "\",\"VtableRva\":\"" + Hex(vtable - unchecked((ulong)moduleBase)) +
                                    "\",\"ClassPointer\":\"" + Hex(classPointer) +
                                    "\",\"Flags\":" + flags +
                                    ",\"InternalIndex\":" + internalIndex +
                                    ",\"NameRaw\":\"" + Hex(name) +
                                    "\",\"NameLow16\":" + (name & 0xffff) +
                                    ",\"Outer\":\"" + Hex(outer) +
                                    "\",\"OuterIsPlayer\":" + (outer == player ? "true" : "false") +
                                    "}";
                                List<string> target = subsystem ? subsystemObjects : mappingContextObjects;
                                if (target.Count < 256) target.Add(item);
                            }

                            for (int needleIndex = 0; needleIndex < needles.Length; needleIndex++)
                            {
                                int position = 0;
                                while ((position = Find(buffer, read, needles[needleIndex], position)) >= 0)
                                {
                                    AddNameHit(
                                        nameHits,
                                        handle,
                                        unchecked((ulong)(cursor + position)),
                                        names[needleIndex],
                                        blockBase);
                                    position++;
                                }
                            }
                        }

                        if (request <= ObjectHeaderSize) break;
                        int overlap = ObjectHeaderSize - 8;
                        cursor += request - overlap;
                    }

                    address = nextAddress;
                }

                string methodEvidence = "null";
                if (subsystemObjects.Count > 0)
                {
                    string first = subsystemObjects[0];
                    ulong vtable = ulong.Parse(
                        ExtractJsonString(first, "Vtable").Substring(2),
                        NumberStyles.HexNumber,
                        CultureInfo.InvariantCulture);
                    ulong method = ReadUInt64(handle, vtable + 0x98);
                    methodEvidence =
                        "{\"Vtable\":\"" + Hex(vtable) +
                        "\",\"SlotOffset\":\"0x98\"," +
                        "\"RuntimeTarget\":\"" + Hex(method) +
                        "\",\"TargetRva\":\"" +
                        (method >= unchecked((ulong)moduleBase) && method < moduleEnd
                            ? Hex(method - unchecked((ulong)moduleBase))
                            : "outside_module") +
                        "\"}";
                }

                return
                    "{\"ProcessId\":" + processId +
                    ",\"ModuleBase\":\"" + Hex(unchecked((ulong)moduleBase)) +
                    "\",\"ModuleEnd\":\"" + Hex(moduleEnd) +
                    "\",\"PlayerPointer\":\"" + Hex(player) +
                    "\",\"SubsystemClass\":\"" + Hex(subsystemClass) +
                    "\",\"SubsystemClassStorageRva\":\"0x" + subsystemClassRva.ToString("x") +
                    "\",\"MappingContextClass\":\"" + Hex(mappingContextClass) +
                    "\",\"MappingContextClassStorageRva\":\"0x" + mappingContextClassRva.ToString("x") +
                    "\",\"ScannedBytes\":" + scanned +
                    ",\"PrivateRegionsScanned\":" + regionCount +
                    ",\"NameHits\":[" + string.Join(",", nameHits) + "]" +
                    ",\"SubsystemObjects\":[" + string.Join(",", subsystemObjects) + "]" +
                    ",\"MappingContextObjects\":[" + string.Join(",", mappingContextObjects) + "]" +
                    ",\"AddMappingContextVirtualSlot\":" + methodEvidence + "}";
            }
            finally
            {
                CloseHandle(handle);
            }
        }
    }

    public static string ScanLocalGraph(
        int processId,
        long moduleBase,
        int moduleSize,
        long playerPointer)
    {
        if (moduleBase <= 0 || moduleSize <= 0 || playerPointer <= 0) {
            throw new ArgumentException("A positive module base, module size, and player pointer are required");
        }

        ulong subsystemClassRva = 0xe3ea620;
        ulong mappingContextClassRva = 0xe3ea108;
        ulong subsystemClassStorage = unchecked((ulong)moduleBase) + subsystemClassRva;
        ulong mappingContextClassStorage = unchecked((ulong)moduleBase) + mappingContextClassRva;
        ulong moduleStart = unchecked((ulong)moduleBase);
        ulong moduleEnd = moduleStart + unchecked((uint)moduleSize);
        ulong player = unchecked((ulong)playerPointer);

        using (Process process = Process.GetProcessById(processId))
        {
            IntPtr handle = OpenProcess(0x1010, false, processId);
            if (handle == IntPtr.Zero) {
                throw new System.ComponentModel.Win32Exception(Marshal.GetLastWin32Error());
            }

            try
            {
                ulong subsystemClass = ReadUInt64(handle, subsystemClassStorage);
                ulong mappingContextClass = ReadUInt64(handle, mappingContextClassStorage);
                if (subsystemClass == 0 || mappingContextClass == 0) {
                    return "{\"Error\":\"One or both runtime UClass globals are still zero\"," +
                        "\"SubsystemClass\":" + '"' + Hex(subsystemClass) + '"' +
                        ",\"MappingContextClass\":" + '"' + Hex(mappingContextClass) + "\"}";
                }

                byte[] objectBuffer = new byte[0x8000];
                List<string> subsystemObjects = new List<string>();
                List<string> mappingContextObjects = new List<string>();
                SortedSet<ulong> subsystemSet = new SortedSet<ulong>();
                SortedSet<ulong> mappingContextSet = new SortedSet<ulong>();
                Queue<Tuple<ulong, int, string>> queue =
                    new Queue<Tuple<ulong, int, string>>();
                SortedSet<ulong> followed = new SortedSet<ulong>();
                queue.Enqueue(Tuple.Create(player, 0, "local_player"));
                int readObjects = 0;
                string playerHead = null;

                while (queue.Count > 0 && readObjects < 96)
                {
                    Tuple<ulong, int, string> next = queue.Dequeue();
                    ulong objectAddress = next.Item1;
                    int depth = next.Item2;
                    if (objectAddress < 0x10000 ||
                        (objectAddress >= moduleStart && objectAddress < moduleEnd)) {
                        continue;
                    }
                    if (!followed.Add(objectAddress)) continue;

                    int request = objectBuffer.Length;
                    int read;
                    if (!TryRead(handle, objectAddress, objectBuffer, request, out read)) continue;
                    readObjects++;
                    if (next.Item3 == "local_player")
                    {
                        int headRead = Math.Min(0x800, read);
                        byte[] head = new byte[headRead];
                        Array.Copy(objectBuffer, head, headRead);
                        playerHead = HexBytes(head);
                    }

                    CollectObjectCandidates(
                        handle,
                        objectBuffer,
                        read,
                        subsystemClass,
                        mappingContextClass,
                        moduleStart,
                        moduleEnd,
                        subsystemSet,
                        mappingContextSet,
                        queue,
                        depth);

                }

                foreach (ulong subsystemAddress in subsystemSet)
                {
                    int read;
                    if (!TryRead(handle, subsystemAddress, objectBuffer, objectBuffer.Length, out read)) continue;
                    CollectObjectCandidates(
                        handle,
                        objectBuffer,
                        read,
                        subsystemClass,
                        mappingContextClass,
                        moduleStart,
                        moduleEnd,
                        subsystemSet,
                        mappingContextSet,
                        new Queue<Tuple<ulong, int, string>>(),
                        2);
                }

                foreach (ulong item in subsystemSet) {
                    subsystemObjects.Add(BuildObjectEvidence(handle, item, subsystemClass, moduleStart, moduleEnd, player));
                }
                foreach (ulong item in mappingContextSet) {
                    mappingContextObjects.Add(BuildObjectEvidence(handle, item, mappingContextClass, moduleStart, moduleEnd, player));
                }

                string virtualSlot = "null";
                if (subsystemSet.Count > 0)
                {
                    ulong first = ulong.MinValue;
                    foreach (ulong item in subsystemSet) {
                        first = item;
                        break;
                    }
                    byte[] head = new byte[ObjectHeaderSize];
                    int read;
                    if (TryRead(handle, first, head, head.Length, out read) && read == head.Length)
                    {
                        ulong vtable = BitConverter.ToUInt64(head, 0);
                        ulong method = 0;
                        byte[] methodBytes = new byte[8];
                        if (TryRead(handle, vtable + 0x98, methodBytes, methodBytes.Length, out read) &&
                            read == methodBytes.Length)
                        {
                            method = BitConverter.ToUInt64(methodBytes, 0);
                        }
                        virtualSlot =
                            "{\"Vtable\":\"" + Hex(vtable) +
                            "\",\"SlotOffset\":\"0x98\"," +
                            "\"RuntimeTarget\":\"" + Hex(method) +
                            "\",\"TargetRva\":\"" +
                            (method >= moduleStart && method < moduleEnd
                                ? Hex(method - moduleStart)
                                : "outside_module") +
                            "\"}";
                    }
                }

                return
                    "{\"ProcessId\":" + processId +
                    ",\"ModuleBase\":\"" + Hex(moduleStart) +
                    "\",\"ModuleEnd\":\"" + Hex(moduleEnd) +
                    "\",\"PlayerPointer\":\"" + Hex(player) +
                    "\",\"SubsystemClass\":\"" + Hex(subsystemClass) +
                    "\",\"MappingContextClass\":\"" + Hex(mappingContextClass) +
                    "\",\"PlayerHeadHex\":\"" + (playerHead ?? string.Empty) + "\"" +
                    ",\"ObjectsRead\":" + readObjects +
                    ",\"SubsystemObjects\":[" + string.Join(",", subsystemObjects) + "]" +
                    ",\"MappingContextObjects\":[" + string.Join(",", mappingContextObjects) + "]" +
                    ",\"AddMappingContextVirtualSlot\":" + virtualSlot +
                    ",\"Limitations\":[" +
                    "\"The scan follows a bounded two-level pointer graph from the ULocalPlayer and reads only committed private memory.\"," +
                    "\"A loaded IMC object is not evidence that the IMC is active.\"," +
                    "\"No call is made and no mapping-context state is modified.\"" +
                    "]}";
            }
            finally
            {
                CloseHandle(handle);
            }
        }
    }

    public static string ScanObjectChunk(
        int processId,
        long moduleBase,
        int moduleSize,
        long playerPointer)
    {
        if (moduleBase <= 0 || moduleSize <= 0 || playerPointer <= 0) {
            throw new ArgumentException("A positive module base, module size, and player pointer are required");
        }

        ulong subsystemClassRva = 0xe3ea620;
        ulong mappingContextClassRva = 0xe3ea108;
        ulong moduleStart = unchecked((ulong)moduleBase);
        ulong moduleEnd = moduleStart + unchecked((uint)moduleSize);
        ulong player = unchecked((ulong)playerPointer);

        using (Process process = Process.GetProcessById(processId))
        {
            IntPtr handle = OpenProcess(0x1010, false, processId);
            if (handle == IntPtr.Zero) {
                throw new System.ComponentModel.Win32Exception(Marshal.GetLastWin32Error());
            }

            try
            {
                ulong subsystemClass = ReadUInt64(handle, moduleStart + subsystemClassRva);
                ulong mappingContextClass = ReadUInt64(handle, moduleStart + mappingContextClassRva);
                byte[] playerHeader = new byte[ObjectHeaderSize];
                int read;
                if (!TryRead(handle, player, playerHeader, playerHeader.Length, out read) ||
                    read != playerHeader.Length)
                {
                    throw new InvalidOperationException("Could not read the ULocalPlayer object header");
                }

                int internalIndex = BitConverter.ToInt32(playerHeader, 0x0c);
                int lowIndex = internalIndex & 0xffff;
                int[] strides = { 0x18, 0x10, 0x20, 0x08 };
                int[] chunkPrefixes = { 0, 0x08, 0x10, 0x18, 0x20, 0x30 };
                long chunkBase = 0;
                int stride = 0;
                long regionsExamined = 0;
                long candidateRegions = 0;
                List<KeyValuePair<ulong, ulong>> playerPointerHits =
                    new List<KeyValuePair<ulong, ulong>>();
                byte[] playerPointerBytes = BitConverter.GetBytes(player);
                byte[] scanBuffer = new byte[BufferSize];

                long address = 0x10000;
                long limit = 0x00007ffffffeffffL;
                UIntPtr querySize = new UIntPtr((uint)Marshal.SizeOf(typeof(MemoryBasicInformation)));
                while (address < limit && chunkBase == 0)
                {
                    MemoryBasicInformation info;
                    if (VirtualQueryEx(handle, new IntPtr(address), out info, querySize).ToUInt64() == 0) {
                        address += 0x10000;
                        continue;
                    }
                    long baseAddress = checked((long)info.BaseAddress.ToUInt64());
                    long regionSize = checked((long)info.RegionSize.ToUInt64());
                    if (regionSize <= 0) break;
                    long nextAddress = baseAddress + regionSize;
                    if (info.State == MemCommit && info.Type == MemPrivate && IsReadable(info.Protect)) {
                        regionsExamined++;
                        if (regionSize >= 0x10000 && regionSize <= 0x800000) {
                            candidateRegions++;
                            foreach (int chunkPrefix in chunkPrefixes)
                            {
                                foreach (int candidateStride in strides)
                                {
                                    long itemAddress =
                                        baseAddress + chunkPrefix + (long)lowIndex * candidateStride;
                                    if (itemAddress + 8 > nextAddress) continue;
                                    byte[] itemBytes = new byte[8];
                                    if (TryRead(
                                        handle,
                                        unchecked((ulong)itemAddress),
                                        itemBytes,
                                        itemBytes.Length,
                                        out read) &&
                                        read == itemBytes.Length &&
                                        BitConverter.ToUInt64(itemBytes, 0) == player)
                                    {
                                        chunkBase = baseAddress + chunkPrefix;
                                        stride = candidateStride;
                                        break;
                                    }
                                }
                                if (chunkBase != 0) break;
                            }
                        }

                        if (regionSize >= 0x100000 && regionSize <= 0x800000 &&
                            playerPointerHits.Count < 64)
                        {
                            long cursor = baseAddress;
                            while (cursor < nextAddress && playerPointerHits.Count < 64)
                            {
                                int request = (int)Math.Min(scanBuffer.Length, nextAddress - cursor);
                                if (TryRead(
                                    handle,
                                    unchecked((ulong)cursor),
                                    scanBuffer,
                                    request,
                                    out read))
                                {
                                    int position = 0;
                                    while ((position = Find(
                                        scanBuffer,
                                        read,
                                        playerPointerBytes,
                                        position)) >= 0)
                                    {
                                        playerPointerHits.Add(
                                            new KeyValuePair<ulong, ulong>(
                                                unchecked((ulong)(cursor + position)),
                                                unchecked((ulong)baseAddress)));
                                        position++;
                                        if (playerPointerHits.Count >= 64) break;
                                    }
                                }
                                if (request <= playerPointerBytes.Length) break;
                                cursor += request - (playerPointerBytes.Length - 1);
                            }
                        }
                    }
                    address = nextAddress;
                }

                if (chunkBase == 0)
                {
                    List<string> hitEvidence = new List<string>();
                    foreach (KeyValuePair<ulong, ulong> hit in playerPointerHits)
                    {
                        long slotOffset = checked((long)(hit.Key - hit.Value));
                        int inferredStride = 0;
                        if (lowIndex > 0 && slotOffset % lowIndex == 0) {
                            long candidate = slotOffset / lowIndex;
                            if (candidate >= 8 && candidate <= 64) inferredStride = (int)candidate;
                        }
                        hitEvidence.Add(
                            "{\"Address\":\"" + Hex(hit.Key) +
                            "\",\"RegionBase\":\"" + Hex(hit.Value) +
                            "\",\"SlotOffset\":" + slotOffset +
                            ",\"InferredStride\":" + inferredStride + "}");
                    }
                    return
                        "{\"ProcessId\":" + processId +
                        ",\"PlayerPointer\":\"" + Hex(player) +
                        "\",\"PlayerInternalIndex\":" + internalIndex +
                        ",\"RegionsExamined\":" + regionsExamined +
                        ",\"CandidateRegions\":" + candidateRegions +
                        ",\"PlayerPointerHits\":[" + string.Join(",", hitEvidence) + "]" +
                        ",\"Error\":\"FUObjectItem chunk containing the player was not found\"}";
                }

                long chunkLength = Math.Min(0x400000, 65536L * stride);
                byte[] chunkBytes = new byte[chunkLength];
                if (!TryRead(
                    handle,
                    unchecked((ulong)chunkBase),
                    chunkBytes,
                    chunkBytes.Length,
                    out read))
                {
                    throw new InvalidOperationException("Could not read the located FUObjectItem chunk");
                }

                SortedSet<ulong> subsystemObjects = new SortedSet<ulong>();
                SortedSet<ulong> mappingContextObjects = new SortedSet<ulong>();
                Dictionary<ulong, bool> mappingContextClassCache =
                    new Dictionary<ulong, bool>();
                int validItems = 0;
                for (int offset = 0; offset <= read - stride; offset += stride)
                {
                    ulong objectAddress = BitConverter.ToUInt64(chunkBytes, offset);
                    if (objectAddress < 0x10000 ||
                        objectAddress >= moduleStart && objectAddress < moduleEnd)
                    {
                        continue;
                    }

                    byte[] header = new byte[ObjectHeaderSize];
                    int headerRead;
                    if (!TryRead(handle, objectAddress, header, header.Length, out headerRead) ||
                        headerRead != header.Length)
                    {
                        continue;
                    }
                    ulong vtable = BitConverter.ToUInt64(header, 0);
                    if (vtable < moduleStart || vtable >= moduleEnd) continue;
                    validItems++;
                    ulong classPointer = BitConverter.ToUInt64(header, 0x10);
                    if (classPointer == subsystemClass) subsystemObjects.Add(objectAddress);
                    bool isMappingContext;
                    if (!mappingContextClassCache.TryGetValue(classPointer, out isMappingContext))
                    {
                        isMappingContext = IsClassOrSubclassOf(
                            handle,
                            classPointer,
                            mappingContextClass,
                            moduleStart,
                            moduleEnd,
                            16);
                        mappingContextClassCache[classPointer] = isMappingContext;
                    }
                    if (isMappingContext) mappingContextObjects.Add(objectAddress);
                }

                string virtualSlot = FindVirtualSlot(
                    handle,
                    subsystemObjects,
                    moduleStart,
                    moduleEnd);
                return
                    "{\"ProcessId\":" + processId +
                    ",\"ModuleBase\":\"" + Hex(moduleStart) +
                    "\",\"ModuleEnd\":\"" + Hex(moduleEnd) +
                    "\",\"PlayerPointer\":\"" + Hex(player) +
                    "\",\"PlayerInternalIndex\":" + internalIndex +
                    ",\"FUObjectItemChunkBase\":\"" + Hex(unchecked((ulong)chunkBase)) +
                    "\",\"FUObjectItemStride\":" + stride +
                    ",\"FUObjectItemsRead\":" + (read / stride) +
                    ",\"ValidUObjectItems\":" + validItems +
                    ",\"SubsystemClass\":\"" + Hex(subsystemClass) +
                    "\",\"MappingContextClass\":\"" + Hex(mappingContextClass) +
                    "\",\"MappingContextClassVariants\":" + mappingContextClassCache.Count +
                    ",\"SubsystemObjects\":[" + string.Join(",", BuildObjectEvidenceList(
                        handle,
                        subsystemObjects,
                        subsystemClass,
                        moduleStart,
                        moduleEnd,
                        player)) + "]" +
                    ",\"MappingContextObjects\":[" + string.Join(",", BuildObjectEvidenceList(
                        handle,
                        mappingContextObjects,
                        mappingContextClass,
                        moduleStart,
                        moduleEnd,
                        player)) + "]" +
                    ",\"AddMappingContextVirtualSlot\":" + virtualSlot +
                    ",\"Limitations\":[" +
                    "\"Only the FUObjectItem chunk containing the observed ULocalPlayer is enumerated.\"," +
                    "\"A loaded IMC object is not evidence that the IMC is active.\"," +
                    "\"No call is made and no mapping-context state is modified.\"" +
                    "]}";
            }
            finally
            {
                CloseHandle(handle);
            }
        }
    }

    public static string ScanAllObjectChunks(
        int processId,
        long moduleBase,
        int moduleSize,
        long playerPointer,
        int targetNameLow16)
    {
        if (moduleBase <= 0 || moduleSize <= 0 || playerPointer <= 0 ||
            targetNameLow16 < 0 || targetNameLow16 > 0xffff)
        {
            throw new ArgumentException("Invalid object chunk scan arguments");
        }

        ulong subsystemClassRva = 0xe3ea620;
        ulong mappingContextClassRva = 0xe3ea108;
        ulong objectTableRva = 0xe230000;
        ulong objectCountRva = 0xe230008;
        ulong moduleStart = unchecked((ulong)moduleBase);
        ulong moduleEnd = moduleStart + unchecked((uint)moduleSize);
        ulong player = unchecked((ulong)playerPointer);

        using (Process process = Process.GetProcessById(processId))
        {
            IntPtr handle = OpenProcess(0x1010, false, processId);
            if (handle == IntPtr.Zero) {
                throw new System.ComponentModel.Win32Exception(Marshal.GetLastWin32Error());
            }

            try
            {
                ulong subsystemClass = ReadUInt64(handle, moduleStart + subsystemClassRva);
                ulong mappingContextClass = ReadUInt64(handle, moduleStart + mappingContextClassRva);
                ulong objectTable = ReadUInt64(handle, moduleStart + objectTableRva);
                byte[] playerHeadBytes = new byte[0x800];
                int playerHeadRead;
                string playerHeadHex =
                    TryRead(handle, player, playerHeadBytes, playerHeadBytes.Length, out playerHeadRead)
                        ? HexBytes(playerHeadBytes)
                        : string.Empty;
                byte[] countBytes = new byte[4];
                int read;
                if (!TryRead(handle, moduleStart + objectCountRva, countBytes, countBytes.Length, out read) ||
                    read != countBytes.Length)
                {
                    throw new InvalidOperationException("Could not read the GObjects object-count global");
                }
                int objectCount = BitConverter.ToInt32(countBytes, 0);
                if (objectTable == 0 || objectCount <= 0) {
                    throw new InvalidOperationException("GObjects is not initialized");
                }

                SortedSet<ulong> subsystemObjects = new SortedSet<ulong>();
                SortedSet<ulong> mappingContextObjects = new SortedSet<ulong>();
                SortedSet<ulong> namedMappingContextObjects = new SortedSet<ulong>();
                Dictionary<ulong, bool> mappingVariantCache = new Dictionary<ulong, bool>();
                int chunks = (objectCount + 0xffff) >> 16;
                int validObjects = 0;
                int itemsExamined = 0;
                List<string> chunkEvidence = new List<string>();
                const int stride = 0x18;
                const int chunkCapacity = 0x10000;
                byte[] chunkBytes = new byte[chunkCapacity * stride];
                byte[] tableEntry = new byte[8];

                for (int chunk = 0; chunk < chunks; chunk++)
                {
                    if (!TryRead(
                        handle,
                        objectTable + (ulong)chunk * 8,
                        tableEntry,
                        tableEntry.Length,
                        out read) ||
                        read != tableEntry.Length)
                    {
                        continue;
                    }
                    ulong chunkPointer = BitConverter.ToUInt64(tableEntry, 0);
                    if (chunkPointer == 0) continue;
                    int firstIndex = chunk * chunkCapacity;
                    int count = Math.Min(chunkCapacity, objectCount - firstIndex);
                    int byteCount = count * stride;
                    int[] prefixes = { 0, 0x08, 0x10, 0x18, -0x08, -0x10, -0x18 };
                    ulong bestChunkData = 0;
                    byte[] bestBytes = null;
                    int bestRead = 0;
                    int bestScore = 0;
                    foreach (int prefix in prefixes)
                    {
                        ulong candidateData = prefix >= 0
                            ? chunkPointer + (ulong)prefix
                            : chunkPointer - (ulong)(-prefix);
                        byte[] candidateBytes = new byte[chunkBytes.Length];
                        int candidateRead;
                        if (!TryRead(handle, candidateData, candidateBytes, byteCount, out candidateRead)) {
                            continue;
                        }
                        int score = ScoreChunkItems(
                            handle,
                            candidateBytes,
                            Math.Min(candidateRead, 0x100),
                            stride,
                            moduleStart,
                            moduleEnd);
                        if (score > bestScore)
                        {
                            bestChunkData = candidateData;
                            bestBytes = candidateBytes;
                            bestRead = candidateRead;
                            bestScore = score;
                        }
                    }
                    if (bestBytes == null)
                    {
                        chunkEvidence.Add(
                            "{\"Chunk\":" + chunk +
                            ",\"TablePointer\":\"" + Hex(chunkPointer) +
                            "\",\"Readable\":false}");
                        continue;
                    }
                    chunkBytes = bestBytes;
                    read = bestRead;
                    ulong chunkData = bestChunkData;
                    ulong firstObject = read >= 8 ? BitConverter.ToUInt64(chunkBytes, 0) : 0;
                    chunkEvidence.Add(
                        "{\"Chunk\":" + chunk +
                        ",\"TablePointer\":\"" + Hex(chunkPointer) +
                        "\",\"ChunkData\":\"" + Hex(chunkData) +
                        "\",\"BytesRead\":" + read +
                        ",\"ValidPrefixSamples\":" + bestScore +
                        ",\"FirstObject\":\"" + Hex(firstObject) + "\"}");

                    for (int offset = 0; offset <= read - stride; offset += stride)
                    {
                        itemsExamined++;
                        ulong objectAddress = BitConverter.ToUInt64(chunkBytes, offset);
                        if (objectAddress < 0x10000 ||
                            objectAddress >= moduleStart && objectAddress < moduleEnd)
                        {
                            continue;
                        }

                        byte[] header = new byte[ObjectHeaderSize];
                        int headerRead;
                        if (!TryRead(handle, objectAddress, header, header.Length, out headerRead) ||
                            headerRead != header.Length)
                        {
                            continue;
                        }
                        ulong vtable = BitConverter.ToUInt64(header, 0);
                        if (vtable < moduleStart || vtable >= moduleEnd) continue;
                        validObjects++;

                        ulong classPointer = BitConverter.ToUInt64(header, 0x10);
                        ulong name = BitConverter.ToUInt64(header, 0x18);
                        if (classPointer == subsystemClass) subsystemObjects.Add(objectAddress);
                        if ((name & 0xffff) == (ulong)targetNameLow16) {
                            namedMappingContextObjects.Add(objectAddress);
                        }

                        bool isMappingContext;
                        if (!mappingVariantCache.TryGetValue(classPointer, out isMappingContext))
                        {
                            isMappingContext = classPointer == mappingContextClass ||
                                IsClassOrSubclassOf(
                                    handle,
                                    classPointer,
                                    mappingContextClass,
                                    moduleStart,
                                    moduleEnd,
                                    16);
                            mappingVariantCache[classPointer] = isMappingContext;
                        }
                        if (isMappingContext) mappingContextObjects.Add(objectAddress);
                    }
                }

                string virtualSlot = FindVirtualSlot(
                    handle,
                    subsystemObjects,
                    moduleStart,
                    moduleEnd);
                return
                    "{\"ProcessId\":" + processId +
                    ",\"ModuleBase\":\"" + Hex(moduleStart) +
                    "\",\"ModuleEnd\":\"" + Hex(moduleEnd) +
                    "\",\"PlayerPointer\":\"" + Hex(player) +
                    "\",\"PlayerHeadHex\":\"" + playerHeadHex +
                    "\",\"ObjectTable\":\"" + Hex(objectTable) +
                    "\",\"ObjectCount\":" + objectCount +
                    ",\"Chunks\":" + chunks +
                    ",\"ItemsExamined\":" + itemsExamined +
                    ",\"ValidUObjectItems\":" + validObjects +
                    ",\"ChunkEvidence\":[" + string.Join(",", chunkEvidence) + "]" +
                    ",\"SubsystemClass\":\"" + Hex(subsystemClass) +
                    "\",\"MappingContextClass\":\"" + Hex(mappingContextClass) +
                    "\",\"TargetNameLow16\":" + targetNameLow16 +
                    ",\"SubsystemObjects\":[" + string.Join(",", BuildObjectEvidenceList(
                        handle,
                        subsystemObjects,
                        subsystemClass,
                        moduleStart,
                        moduleEnd,
                        player)) + "]" +
                    ",\"MappingContextObjects\":[" + string.Join(",", BuildObjectEvidenceList(
                        handle,
                        mappingContextObjects,
                        mappingContextClass,
                        moduleStart,
                        moduleEnd,
                        player)) + "]" +
                    ",\"NamedMappingContextCandidates\":[" + string.Join(",", BuildObjectEvidenceList(
                        handle,
                        namedMappingContextObjects,
                        mappingContextClass,
                        moduleStart,
                        moduleEnd,
                        player)) + "]" +
                    ",\"AddMappingContextVirtualSlot\":" + virtualSlot +
                    ",\"Limitations\":[" +
                    "\"GObjects enumeration uses the observed UE 5.8 24-byte FUObjectItem stride and read-only table access.\"," +
                    "\"The name-low16 seed is evidence-linked for this client version, not a general identifier.\"," +
                    "\"A loaded IMC object is not evidence that the IMC is active.\"," +
                    "\"No call is made and no mapping-context state is modified.\"" +
                    "]}";
            }
            finally
            {
                CloseHandle(handle);
            }
        }
    }

    public static string ObserveLocalPlayerAndPawn(
        int processId,
        long moduleBase,
        int moduleSize)
    {
        return ObserveLocalPlayerAndPawn(processId, moduleBase, moduleSize, 0);
    }

    public static string ObserveLocalPlayerAndPawn(
        int processId,
        long moduleBase,
        int moduleSize,
        int controllerNameLow16)
    {
        return ObserveLocalPlayerAndPawn(processId, moduleBase, moduleSize, controllerNameLow16, 0);
    }

    public static string ObserveLocalPlayerAndPawn(
        int processId,
        long moduleBase,
        int moduleSize,
        int controllerNameLow16,
        int mappingContextNameLow16)
    {
        return ObserveLocalPlayerAndPawn(
            processId,
            moduleBase,
            moduleSize,
            controllerNameLow16,
            mappingContextNameLow16,
            0);
    }

    public static string ObserveLocalPlayerAndPawn(
        int processId,
        long moduleBase,
        int moduleSize,
        int controllerNameLow16,
        int mappingContextNameLow16,
        int mappingEnumNameLow16)
    {
        if (moduleBase <= 0 || moduleSize <= 0) {
            throw new ArgumentException("A positive module base and module size are required");
        }

        ulong subsystemClassRva = 0xe3ea620;
        ulong objectTableRva = 0xe230000;
        ulong objectCountRva = 0xe230008;
        ulong moduleStart = unchecked((ulong)moduleBase);
        ulong moduleEnd = moduleStart + unchecked((uint)moduleSize);

        using (Process process = Process.GetProcessById(processId))
        {
            IntPtr handle = OpenProcess(0x1010, false, processId);
            if (handle == IntPtr.Zero) {
                throw new System.ComponentModel.Win32Exception(Marshal.GetLastWin32Error());
            }
            try
            {
                ulong subsystemClass = ReadUInt64(handle, moduleStart + subsystemClassRva);
                ulong mappingContextClass = ReadUInt64(handle, moduleStart + 0xe3ea108);
                ulong objectTable = ReadUInt64(handle, moduleStart + objectTableRva);
                byte[] countBytes = new byte[4];
                int read;
                if (!TryRead(handle, moduleStart + objectCountRva, countBytes, countBytes.Length, out read) ||
                    read != countBytes.Length) {
                    throw new InvalidOperationException("Could not read the GObjects object-count global");
                }
                int objectCount = BitConverter.ToInt32(countBytes, 0);
                if (subsystemClass == 0 || objectTable == 0 || objectCount <= 0) {
                    return "{\"Error\":\"Runtime class/object globals are not initialized\"}";
                }

                ulong helperMappingContext = 0;
                ulong helperSubsystem = 0;
                ulong helperManager = 0;
                byte[] helperState = new byte[0x200];
                int helperStateRead;
                if (TryRead(
                    handle,
                    moduleStart + 0xe55b900,
                    helperState,
                    helperState.Length,
                    out helperStateRead) &&
                    helperStateRead == helperState.Length)
                {
                    helperMappingContext = BitConverter.ToUInt64(helperState, 0x108);
                    helperSubsystem = BitConverter.ToUInt64(helperState, 0x110);
                    helperManager = BitConverter.ToUInt64(helperState, 0x188);
                }

                const int stride = 0x18;
                const int chunkCapacity = 0x10000;
                int chunks = (objectCount + chunkCapacity - 1) / chunkCapacity;
                List<ulong> objects = new List<ulong>(objectCount);
                SortedSet<ulong> subsystemObjects = new SortedSet<ulong>();
                SortedSet<ulong> namedControllerObjects = new SortedSet<ulong>();
                SortedSet<ulong> namedMappingContextObjects = new SortedSet<ulong>();
                SortedSet<ulong> exactMovementContextObjects = new SortedSet<ulong>();
                Dictionary<ulong, bool> classMatchCache = new Dictionary<ulong, bool>();
                byte[] tableEntry = new byte[8];
                byte[] chunkBytes = new byte[chunkCapacity * stride];

                for (int chunk = 0; chunk < chunks; chunk++)
                {
                    if (!TryRead(handle, objectTable + (ulong)chunk * 8, tableEntry, tableEntry.Length, out read) ||
                        read != tableEntry.Length) {
                        continue;
                    }
                    ulong chunkPointer = BitConverter.ToUInt64(tableEntry, 0);
                    if (chunkPointer == 0) continue;
                    int firstIndex = chunk * chunkCapacity;
                    int count = Math.Min(chunkCapacity, objectCount - firstIndex);
                    int byteCount = count * stride;
                    int[] prefixes = { 0, 0x08, 0x10, 0x18, -0x08, -0x10, -0x18 };
                    byte[] bestBytes = null;
                    int bestRead = 0;
                    int bestScore = 0;
                    foreach (int prefix in prefixes)
                    {
                        ulong candidateData = prefix >= 0
                            ? chunkPointer + (ulong)prefix
                            : chunkPointer - (ulong)(-prefix);
                        byte[] candidateBytes = new byte[chunkBytes.Length];
                        int candidateRead;
                        if (!TryRead(handle, candidateData, candidateBytes, byteCount, out candidateRead)) {
                            continue;
                        }
                        int score = ScoreChunkItems(
                            handle,
                            candidateBytes,
                            Math.Min(candidateRead, 0x100),
                            stride,
                            moduleStart,
                            moduleEnd);
                        if (score > bestScore) {
                            bestBytes = candidateBytes;
                            bestRead = candidateRead;
                            bestScore = score;
                        }
                    }
                    if (bestBytes == null) continue;
                    for (int offset = 0; offset <= bestRead - stride; offset += stride)
                    {
                        ulong objectAddress = BitConverter.ToUInt64(bestBytes, offset);
                        if (objectAddress < 0x10000 ||
                            objectAddress >= moduleStart && objectAddress < moduleEnd) {
                            continue;
                        }
                        byte[] header = new byte[ObjectHeaderSize];
                        int headerRead;
                        if (!TryRead(handle, objectAddress, header, header.Length, out headerRead) ||
                            headerRead != header.Length) {
                            continue;
                        }
                        ulong vtable = BitConverter.ToUInt64(header, 0);
                        if (vtable < moduleStart || vtable >= moduleEnd) continue;
                        objects.Add(objectAddress);
                        ulong classPointer = BitConverter.ToUInt64(header, 0x10);
                        if (classPointer == subsystemClass) {
                            subsystemObjects.Add(objectAddress);
                        }
                        if (controllerNameLow16 > 0 && classPointer != 0)
                        {
                            bool matches;
                            if (!classMatchCache.TryGetValue(classPointer, out matches))
                            {
                                byte[] classHeader = new byte[0x28];
                                int classRead;
                                matches = TryRead(
                                    handle,
                                    classPointer,
                                    classHeader,
                                    classHeader.Length,
                                    out classRead) &&
                                    classRead == classHeader.Length &&
                                    (BitConverter.ToUInt64(classHeader, 0x18) & 0xffff) ==
                                        (ulong)controllerNameLow16;
                                classMatchCache[classPointer] = matches;
                            }
                            if (matches) namedControllerObjects.Add(objectAddress);
                        }
                        if (mappingContextNameLow16 > 0 &&
                            mappingContextClass != 0 &&
                            classPointer == mappingContextClass &&
                            (BitConverter.ToUInt64(header, 0x18) & 0xffff) ==
                                (ulong)mappingContextNameLow16)
                        {
                            namedMappingContextObjects.Add(objectAddress);
                        }
                        // Evidence 074 established this exact FName index for
                        // IMC_KBM_Movement in this client build. Keep the match
                        // read-only and independent of the unstable low-16 text
                        // scan used for the other names.
                        if ((BitConverter.ToUInt64(header, 0x18) & 0xffffffffUL) == 0x31061UL)
                        {
                            exactMovementContextObjects.Add(objectAddress);
                        }
                    }
                }

                SortedSet<ulong> localPlayers = new SortedSet<ulong>();
                foreach (ulong subsystemObject in subsystemObjects)
                {
                    byte[] header = new byte[ObjectHeaderSize];
                    if (!TryRead(handle, subsystemObject, header, header.Length, out read) ||
                        read != header.Length) {
                        continue;
                    }
                    ulong outer = BitConverter.ToUInt64(header, 0x20);
                    if (outer >= 0x10000 &&
                        (outer < moduleStart || outer >= moduleEnd)) {
                        localPlayers.Add(outer);
                    }
                }

                List<string> controllers = new List<string>();
                List<string> directControllers = new List<string>();

                // ULocalPlayer+0x30 points at the owning PlayerController in this
                // build. Follow that native link first so a live network controller
                // is not lost when the GObjects-derived +0x348 scan is incomplete.
                foreach (ulong localPlayer in localPlayers)
                {
                    byte[] playerControllerBytes = new byte[8];
                    if (!TryRead(
                        handle,
                        localPlayer + 0x30,
                        playerControllerBytes,
                        playerControllerBytes.Length,
                        out read) ||
                        read != playerControllerBytes.Length)
                    {
                        continue;
                    }

                    ulong objectAddress = BitConverter.ToUInt64(playerControllerBytes, 0);
                    if (objectAddress < 0x10000 ||
                        (objectAddress >= moduleStart && objectAddress < moduleEnd))
                    {
                        continue;
                    }

                    byte[] body = new byte[0x430];
                    int bodyRead;
                    if (!TryRead(handle, objectAddress, body, body.Length, out bodyRead) ||
                        bodyRead < 0x428)
                    {
                        continue;
                    }

                    ulong pawn = BitConverter.ToUInt64(body, 0x2E8);
                    ulong acknowledgedPawn = BitConverter.ToUInt64(body, 0x350);
                    ulong playerInput = BitConverter.ToUInt64(body, 0x420);
                    ulong controllerVtable = BitConverter.ToUInt64(body, 0);
                    ulong setIgnoreMoveInput = 0;
                    ulong isMoveInputIgnored = 0;
                    ulong resetIgnoreMoveInput = 0;
                    int ignoreMoveInputByte = -1;
                    int ignoreLookInputByte = -1;
                    byte[] vtableSlot = new byte[8];
                    int vtableSlotRead;
                    byte[] controllerInputFlags = new byte[2];
                    int controllerInputFlagsRead;
                    if (TryRead(
                        handle,
                        objectAddress + 0x339,
                        controllerInputFlags,
                        controllerInputFlags.Length,
                        out controllerInputFlagsRead) &&
                        controllerInputFlagsRead == controllerInputFlags.Length)
                    {
                        ignoreMoveInputByte = controllerInputFlags[0];
                        ignoreLookInputByte = controllerInputFlags[1];
                    }
                    if (controllerVtable >= 0x10000)
                    {
                        if (TryRead(handle, controllerVtable + 0x830, vtableSlot, vtableSlot.Length, out vtableSlotRead) &&
                            vtableSlotRead == vtableSlot.Length)
                        {
                            setIgnoreMoveInput = BitConverter.ToUInt64(vtableSlot, 0);
                        }
                        if (TryRead(handle, controllerVtable + 0x838, vtableSlot, vtableSlot.Length, out vtableSlotRead) &&
                            vtableSlotRead == vtableSlot.Length)
                        {
                            isMoveInputIgnored = BitConverter.ToUInt64(vtableSlot, 0);
                        }
                        if (TryRead(handle, controllerVtable + 0x860, vtableSlot, vtableSlot.Length, out vtableSlotRead) &&
                            vtableSlotRead == vtableSlot.Length)
                        {
                            resetIgnoreMoveInput = BitConverter.ToUInt64(vtableSlot, 0);
                        }
                    }
                    ulong controllerLocalPlayer = BitConverter.ToUInt64(body, 0x348);
                    byte[] classHeader = new byte[0x28];
                    ulong classPointer = BitConverter.ToUInt64(body, 0x10);
                    ulong classNameId = 0;
                    if (classPointer != 0 &&
                        TryRead(handle, classPointer, classHeader, classHeader.Length, out read) &&
                        read == classHeader.Length) {
                        classNameId = BitConverter.ToUInt64(classHeader, 0x18) & 0xffff;
                    }

                    ulong pawnClassPointer = 0;
                    ulong pawnClassNameId = 0;
                    ulong rootComponent = 0;
                    string rootLocationHex = null;
                    if (pawn != 0)
                    {
                        byte[] pawnHeader = new byte[0x200];
                        int pawnRead;
                        if (TryRead(handle, pawn, pawnHeader, pawnHeader.Length, out pawnRead) &&
                            pawnRead >= 0x1C0) {
                            pawnClassPointer = BitConverter.ToUInt64(pawnHeader, 0x10);
                            if (pawnClassPointer != 0 &&
                                TryRead(handle, pawnClassPointer, classHeader, classHeader.Length, out read) &&
                                read == classHeader.Length) {
                                pawnClassNameId = BitConverter.ToUInt64(classHeader, 0x18) & 0xffff;
                            }
                            rootComponent = BitConverter.ToUInt64(pawnHeader, 0x1B8);
                            if (rootComponent != 0) {
                                byte[] location = new byte[24];
                                int locationRead;
                                if (TryRead(handle, rootComponent + 0x148, location, location.Length, out locationRead) &&
                                    locationRead == location.Length) {
                                    rootLocationHex = HexBytes(location);
                                }
                            }
                        }
                    }

                    string contextsHex = null;
                    string legacyInputStateHex = null;
                    if (playerInput != 0) {
                        byte[] contexts = new byte[24];
                        int contextRead;
                        if (TryRead(handle, playerInput + 0x638, contexts, contexts.Length, out contextRead) &&
                            contextRead == contexts.Length) {
                            contextsHex = HexBytes(contexts);
                        }
                        byte[] legacyInputState = new byte[64];
                        int legacyRead;
                        if (TryRead(
                            handle,
                            playerInput + 0x688,
                            legacyInputState,
                            legacyInputState.Length,
                            out legacyRead) &&
                            legacyRead == legacyInputState.Length)
                        {
                            legacyInputStateHex = HexBytes(legacyInputState);
                        }
                    }

                    string appliedImcOffsets = FindPointerOffsets(
                        handle,
                        playerInput,
                        helperMappingContext,
                        0x8000);
                    string subsystemImcOffsets = FindPointerOffsets(
                        handle,
                        helperSubsystem,
                        helperMappingContext,
                        0x10000);
                    string managerImcOffsets = FindPointerOffsets(
                        handle,
                        helperManager,
                        helperMappingContext,
                        0x10000);
                    ulong activeContextData = 0;
                    int activeContextCount = 0;
                    ulong movementMappingData = 0;
                    int movementMappingCount = 0;
                    string movementContextHeaderHex = null;
                    List<string> namedMappingMapOffsets = new List<string>();
                    List<string> activeContextNames = new List<string>();
                    List<ulong> activeContextObjectAddresses = new List<ulong>();
                    string helperContextMapOffsets = null;
                    byte[] mapHeader = new byte[24];
                    int mapHeaderRead;
                    if (helperMappingContext >= 0x10000)
                    {
                        byte[] movementContextHeader = new byte[0x100];
                        int movementContextRead;
                        if (TryRead(
                            handle,
                            helperMappingContext,
                            movementContextHeader,
                            movementContextHeader.Length,
                            out movementContextRead) &&
                            movementContextRead == movementContextHeader.Length)
                        {
                            movementContextHeaderHex = HexBytes(movementContextHeader);
                            movementMappingData = BitConverter.ToUInt64(movementContextHeader, 0x28);
                            movementMappingCount = BitConverter.ToInt32(movementContextHeader, 0x30);
                        }
                    }
                    if (playerInput != 0 &&
                        TryRead(handle, playerInput + 0x638, mapHeader, mapHeader.Length, out mapHeaderRead) &&
                        mapHeaderRead == mapHeader.Length)
                    {
                        activeContextData = BitConverter.ToUInt64(mapHeader, 0);
                        activeContextCount = BitConverter.ToInt32(mapHeader, 8);
                        int mapSpan = Math.Max(0, Math.Min(0x10000, activeContextCount * 0x18));
                        helperContextMapOffsets = FindPointerOffsets(
                            handle,
                            activeContextData,
                            helperMappingContext,
                            mapSpan);
                        for (int entryOffset = 0; entryOffset + 0x18 <= mapSpan; entryOffset += 0x18)
                        {
                            byte[] entryPointerBytes = new byte[8];
                            int entryPointerRead;
                            if (!TryRead(
                                handle,
                                activeContextData + (ulong)entryOffset,
                                entryPointerBytes,
                                entryPointerBytes.Length,
                                out entryPointerRead) ||
                                entryPointerRead != entryPointerBytes.Length)
                            {
                                continue;
                            }
                            ulong contextObject = BitConverter.ToUInt64(entryPointerBytes, 0);
                            if (contextObject < 0x10000) continue;
                            if (activeContextObjectAddresses.Count < 32)
                            {
                                activeContextObjectAddresses.Add(contextObject);
                            }
                            byte[] contextNameBytes = new byte[8];
                            int contextNameRead;
                            if (TryRead(
                                handle,
                                contextObject + 0x18,
                                contextNameBytes,
                                contextNameBytes.Length,
                                out contextNameRead) &&
                                contextNameRead == contextNameBytes.Length)
                            {
                                ulong nameLow = BitConverter.ToUInt64(contextNameBytes, 0) & 0xffff;
                                activeContextNames.Add(
                                    Hex(contextObject) + "@" + nameLow.ToString());
                            }
                        }
                        foreach (ulong namedMappingContext in namedMappingContextObjects)
                        {
                            string offsets = FindPointerOffsets(
                                handle,
                                activeContextData,
                                namedMappingContext,
                                mapSpan);
                            if (offsets != null)
                            {
                                namedMappingMapOffsets.Add(
                                    Hex(namedMappingContext) + "@" + offsets);
                            }
                        }
                    }

                    directControllers.Add(
                        "{\"Controller\":\"" + Hex(objectAddress) +
                        "\",\"ControllerClassNameId\":\"" + "0x" + classNameId.ToString("X8") +
                        "\",\"LocalPlayer\":\"" + Hex(controllerLocalPlayer) +
                        "\",\"ExpectedLocalPlayer\":\"" + Hex(localPlayer) +
                        "\",\"PawnPrivate\":\"" + Hex(pawn) +
                        "\",\"AcknowledgedPawn\":\"" + Hex(acknowledgedPawn) +
                        "\",\"PawnClassNameId\":\"" + "0x" + pawnClassNameId.ToString("X8") +
                        "\",\"PawnClassPointer\":\"" + Hex(pawnClassPointer) +
                        "\",\"PlayerInput\":\"" + Hex(playerInput) +
                        "\",\"InputContextMapHeaderHex\":\"" + contextsHex +
                        "\",\"LegacyInputStateHex\":\"" + legacyInputStateHex +
                        "\",\"AppliedImcPointerOffsets\":\"" + appliedImcOffsets +
                        "\",\"SubsystemImcPointerOffsets\":\"" + subsystemImcOffsets +
                        "\",\"ManagerImcPointerOffsets\":\"" + managerImcOffsets +
                        "\",\"ActiveContextMapPointer\":\"" + Hex(activeContextData) +
                        "\",\"ActiveContextCount\":" + activeContextCount +
                        ",\"MovementMappingData\":\"" + Hex(movementMappingData) +
                        "\",\"MovementMappingCount\":" + movementMappingCount +
                        ",\"MovementContextHeaderHex\":\"" + movementContextHeaderHex + "\"" +
                        ",\"NamedMovementContextMapOffsets\":[" +
                        string.Join(",", namedMappingMapOffsets.ConvertAll(
                            value => "\"" + value + "\"")) + "]" +
                        ",\"ActiveContextDetails\":[" +
                        string.Join(",", activeContextObjectAddresses.ConvertAll(
                            value => BuildActiveMappingContextEvidence(
                                handle,
                                value,
                                moduleStart,
                                moduleEnd))) + "]" +
                        ",\"HelperContextMapOffsets\":\"" + helperContextMapOffsets +
                        "\",\"ActiveContextObjects\":[" +
                        string.Join(",", activeContextNames.ConvertAll(
                            value => "\"" + value + "\"")) + "]" +
                        ",\"LoadingScreenGateEvidence\":" + BuildLoadingScreenGateEvidence(handle, objectAddress, moduleStart, moduleEnd, objectTable, objectCount) +
                        ",\"NativeMovementEvidence\":" + BuildPostActionMovementEvidence(handle, pawn, moduleStart, moduleEnd) +
                        ",\"NativeInputStateEvidence\":" + BuildNativeInputStateEvidence(handle, pawn, moduleStart, moduleEnd, objectTable, objectCount, true) +
                        ",\"NativeAttributeSetEvidence\":" + BuildNativeAttributeSetEvidence(handle, pawn, moduleStart, moduleEnd, objectTable, objectCount) +
                        ",\"PawnAccountDataEvidence\":" + BuildPawnAccountDataEvidence259(handle, pawn, moduleStart, moduleEnd, objectTable, objectCount) +
                        ",\"NativeFinalSpeedDependencyEvidence\":" + BuildFinalSpeedDependencyEvidence(handle, pawn, moduleStart, moduleEnd, objectTable, objectCount) +
                        ",\"EffectiveMappingEvidence\":" + BuildEffectiveMappingEvidence(handle, playerInput, moduleStart, moduleEnd) +
                        ",\"InputBindingEvidence\":" + BuildControllerBindingEvidence(
                            handle, objectAddress, moduleStart, moduleEnd, objectTable, objectCount, pawn, playerInput) +
                        ",\"ControllerVtable\":\"" + Hex(controllerVtable) +
                        "\",\"SetIgnoreMoveInputTarget\":\"" + Hex(setIgnoreMoveInput) +
                        "\",\"IsMoveInputIgnoredTarget\":\"" + Hex(isMoveInputIgnored) +
                        "\",\"ResetIgnoreMoveInputTarget\":\"" + Hex(resetIgnoreMoveInput) + "\"" +
                        ",\"ControllerIgnoreMoveInputByte\":" + ignoreMoveInputByte +
                        ",\"ControllerIgnoreLookInputByte\":" + ignoreLookInputByte +
                        ",\"RootComponent\":\"" + Hex(rootComponent) +
                        "\",\"RootLocationHex\":\"" + rootLocationHex + "\"}");
                    if (directControllers.Count >= 16) break;
                }

                foreach (ulong localPlayer in localPlayers)
                {
                    foreach (ulong objectAddress in objects)
                    {
                        byte[] body = new byte[0x430];
                        int bodyRead;
                        if (!TryRead(handle, objectAddress, body, body.Length, out bodyRead) ||
                            bodyRead < 0x428) {
                            continue;
                        }
                        if (BitConverter.ToUInt64(body, 0x348) != localPlayer) continue;

                        ulong pawn = BitConverter.ToUInt64(body, 0x2E8);
                        ulong acknowledgedPawn = BitConverter.ToUInt64(body, 0x350);
                        ulong playerInput = BitConverter.ToUInt64(body, 0x420);
                        byte[] classHeader = new byte[0x28];
                        ulong classPointer = BitConverter.ToUInt64(body, 0x10);
                        ulong classNameId = 0;
                        if (classPointer != 0 &&
                            TryRead(handle, classPointer, classHeader, classHeader.Length, out read) &&
                            read == classHeader.Length) {
                            classNameId = BitConverter.ToUInt64(classHeader, 0x18) & 0xffff;
                        }

                        ulong pawnClassPointer = 0;
                        ulong pawnClassNameId = 0;
                        ulong rootComponent = 0;
                        string rootLocationHex = null;
                        if (pawn != 0)
                        {
                            byte[] pawnHeader = new byte[0x200];
                            int pawnRead;
                            if (TryRead(handle, pawn, pawnHeader, pawnHeader.Length, out pawnRead) &&
                                pawnRead >= 0x1C0) {
                                pawnClassPointer = BitConverter.ToUInt64(pawnHeader, 0x10);
                                if (pawnClassPointer != 0 &&
                                    TryRead(handle, pawnClassPointer, classHeader, classHeader.Length, out read) &&
                                    read == classHeader.Length) {
                                    pawnClassNameId = BitConverter.ToUInt64(classHeader, 0x18) & 0xffff;
                                }
                                rootComponent = BitConverter.ToUInt64(pawnHeader, 0x1B8);
                                if (rootComponent != 0) {
                                    byte[] location = new byte[24];
                                    int locationRead;
                                    if (TryRead(handle, rootComponent + 0x148, location, location.Length, out locationRead) &&
                                        locationRead == location.Length) {
                                        rootLocationHex = HexBytes(location);
                                    }
                                }
                            }
                        }

                        string contextsHex = null;
                        if (playerInput != 0) {
                            byte[] contexts = new byte[24];
                            int contextRead;
                            if (TryRead(handle, playerInput + 0x638, contexts, contexts.Length, out contextRead) &&
                                contextRead == contexts.Length) {
                                contextsHex = HexBytes(contexts);
                            }
                        }

                        controllers.Add(
                            "{\"Controller\":\"" + Hex(objectAddress) +
                            "\",\"ControllerClassNameId\":\"" + "0x" + classNameId.ToString("X8") +
                            "\",\"LocalPlayer\":\"" + Hex(localPlayer) +
                            "\",\"PawnPrivate\":\"" + Hex(pawn) +
                            "\",\"AcknowledgedPawn\":\"" + Hex(acknowledgedPawn) +
                            "\",\"PawnClassNameId\":\"" + "0x" + pawnClassNameId.ToString("X8") +
                            "\",\"PawnClassPointer\":\"" + Hex(pawnClassPointer) +
                            "\",\"PlayerInput\":\"" + Hex(playerInput) +
                            "\",\"InputContextMapHeaderHex\":\"" + contextsHex +
                            "\",\"RootComponent\":\"" + Hex(rootComponent) +
                            "\",\"RootLocationHex\":\"" + rootLocationHex + "\"}");
                        if (controllers.Count >= 16) break;
                    }
                    if (controllers.Count >= 16) break;
                }

                List<string> namedControllers = new List<string>();
                foreach (ulong objectAddress in namedControllerObjects)
                {
                    byte[] body = new byte[0x430];
                    int bodyRead;
                    if (!TryRead(handle, objectAddress, body, body.Length, out bodyRead) ||
                        bodyRead < 0x428)
                    {
                        continue;
                    }
                    ulong localPlayer = BitConverter.ToUInt64(body, 0x348);
                    ulong pawn = BitConverter.ToUInt64(body, 0x2E8);
                    ulong acknowledgedPawn = BitConverter.ToUInt64(body, 0x350);
                    ulong playerInput = BitConverter.ToUInt64(body, 0x420);
                    string contextsHex = null;
                    if (playerInput != 0)
                    {
                        byte[] contexts = new byte[24];
                        int contextRead;
                        if (TryRead(
                            handle,
                            playerInput + 0x638,
                            contexts,
                            contexts.Length,
                            out contextRead) &&
                            contextRead == contexts.Length)
                        {
                            contextsHex = HexBytes(contexts);
                        }
                    }
                    namedControllers.Add(
                        "{\"Controller\":\"" + Hex(objectAddress) +
                        "\",\"ControllerClassNameId\":\"" + "0x" +
                        controllerNameLow16.ToString("X8") +
                        "\",\"LocalPlayer\":\"" + Hex(localPlayer) +
                        "\",\"PawnPrivate\":\"" + Hex(pawn) +
                        "\",\"AcknowledgedPawn\":\"" + Hex(acknowledgedPawn) +
                        "\",\"PlayerInput\":\"" + Hex(playerInput) +
                        "\",\"InputContextMapHeaderHex\":\"" + contextsHex + "\"}");
                    if (namedControllers.Count >= 64) break;
                }

                List<string> movementEnumCandidates = new List<string>();
                List<string> movementEnumEntries = new List<string>();
                string movementEnumObject = null;
                string movementEnumHeaderHex = null;
                if (mappingEnumNameLow16 > 0)
                {
                    byte[] enumPointerBytes = new byte[8];
                    int enumPointerRead;
                    if (TryRead(
                        handle,
                        moduleStart + 0xe4248b8,
                        enumPointerBytes,
                        enumPointerBytes.Length,
                        out enumPointerRead) &&
                        enumPointerRead == enumPointerBytes.Length)
                    {
                        ulong enumObject = BitConverter.ToUInt64(enumPointerBytes, 0);
                        byte[] enumHeader = new byte[0x80];
                        int enumHeaderRead;
                        if (enumObject >= 0x10000 &&
                            TryRead(handle, enumObject, enumHeader, enumHeader.Length, out enumHeaderRead) &&
                            enumHeaderRead == enumHeader.Length)
                        {
                            movementEnumObject = Hex(enumObject);
                            movementEnumHeaderHex = HexBytes(enumHeader);
                            ulong namesData = BitConverter.ToUInt64(enumHeader, 0x40) & ~1UL;
                            int namesCount = BitConverter.ToInt32(enumHeader, 0x50);
                            ulong valuesData = BitConverter.ToUInt64(enumHeader, 0x48) & ~1UL;
                            int valuesCount = BitConverter.ToInt32(enumHeader, 0x50);
                            if (namesData >= 0x10000 &&
                                namesCount > 0 &&
                                namesCount <= 1024 &&
                                valuesData >= 0x10000 &&
                                valuesCount >= namesCount)
                            {
                                int namesBytes = namesCount * 8;
                                byte[] names = new byte[namesBytes];
                                byte[] values = new byte[namesCount * 8];
                                int namesRead;
                                int valuesRead;
                                if (TryRead(handle, namesData, names, namesBytes, out namesRead) &&
                                    namesRead == namesBytes &&
                                    TryRead(handle, valuesData, values, values.Length, out valuesRead) &&
                                    valuesRead == values.Length)
                                {
                                    for (int index = 0; index < namesCount; index++)
                                    {
                                        int offset = index * 8;
                                        ulong nameRaw = BitConverter.ToUInt64(names, offset);
                                        long enumValue = BitConverter.ToInt64(values, offset);
                                        movementEnumEntries.Add(
                                            (nameRaw & 0xffff).ToString() + "@" + enumValue.ToString());
                                        if ((nameRaw & 0xffff) == (ulong)mappingEnumNameLow16)
                                        {
                                            movementEnumCandidates.Add(
                                                enumValue.ToString() + "@0x" + enumObject.ToString("X"));
                                        }
                                    }
                                }
                            }
                        }
                    }
                }

                return
                    "{\"ProcessId\":" + processId +
                    ",\"ModuleBase\":\"" + Hex(moduleStart) +
                    "\",\"SubsystemClass\":\"" + Hex(subsystemClass) +
                    "\",\"MappingContextClass\":\"" + Hex(mappingContextClass) +
                    "\",\"ObjectCount\":" + objectCount +
                    ",\"ValidObjects\":" + objects.Count +
                    ",\"SubsystemObjects\":" + subsystemObjects.Count +
                    ",\"LocalPlayerPointers\":[" +
                    string.Join(",", new List<ulong>(localPlayers).ConvertAll(
                        value => "\"" + Hex(value) + "\"")) +
                    "],\"Controllers\":[" + string.Join(",", controllers) + "]" +
                    ",\"DirectControllers\":[" + string.Join(",", directControllers) + "]" +
                    ",\"ControllerNameLow16\":" + controllerNameLow16 +
                    ",\"NamedControllerObjects\":[" +
                    string.Join(",", namedControllers) + "]" +
                    ",\"NamedMappingContextObjects\":[" +
                    string.Join(",", new List<ulong>(namedMappingContextObjects).ConvertAll(
                        value => "\"" + Hex(value) + "\"")) + "]" +
                    ",\"ExactFName0x31061Candidates\":[" +
                    string.Join(",", new List<ulong>(exactMovementContextObjects).ConvertAll(
                        value => BuildInputMappingContextEvidence(
                            handle,
                            value,
                            moduleStart,
                            moduleEnd))) + "]" +
                    ",\"MovementEnumCandidates\":[" +
                    string.Join(",", movementEnumCandidates.ConvertAll(
                        value => "\"" + value + "\"")) + "]" +
                    ",\"MovementEnumEntries\":[" +
                    string.Join(",", movementEnumEntries.ConvertAll(
                        value => "\"" + value + "\"")) + "]" +
                    ",\"MovementEnumObject\":\"" + movementEnumObject +
                    "\",\"MovementEnumHeaderHex\":\"" + movementEnumHeaderHex + "\"" +
                    ",\"Limitations\":[" +
                    "\"Read-only GObjects enumeration and pointer inspection.\"," +
                    "\"InputContextMapHeaderHex is sampled from PlayerInput+0x638; LegacyInputStateHex is retained separately and is not an input-context acceptance signal.\"," +
                    "\"No object or input state is modified.\"]}";
            }
            finally
            {
                CloseHandle(handle);
            }
        }
    }

    public static string ReadMappingHelperState(int processId, long moduleBase)
    {
        if (moduleBase <= 0) {
            throw new ArgumentException("A positive module base is required");
        }

        using (Process process = Process.GetProcessById(processId))
        {
            IntPtr handle = OpenProcess(0x1010, false, processId);
            if (handle == IntPtr.Zero) {
                throw new System.ComponentModel.Win32Exception(Marshal.GetLastWin32Error());
            }
            try
            {
                byte[] state = new byte[0x400];
                int read;
                if (!TryRead(
                    handle,
                    unchecked((ulong)moduleBase) + 0xe55b900,
                    state,
                    state.Length,
                    out read) ||
                    read != state.Length)
                {
                    return null;
                }

                List<string> enumCounts = new List<string>();
                for (int index = 0; index < 32; index++)
                {
                    enumCounts.Add(BitConverter.ToUInt32(state, 0x80 + index * 4).ToString());
                }

                List<string> enumObjects = new List<string>();
                for (int index = 0; index < 32; index++)
                {
                    ulong mappingObject = BitConverter.ToUInt64(state, 0x200 + index * 8);
                    ulong nameLow = 0;
                    byte[] nameBytes = new byte[8];
                    int nameRead;
                    if (mappingObject >= 0x10000 &&
                        TryRead(handle, mappingObject + 0x18, nameBytes, nameBytes.Length, out nameRead) &&
                        nameRead == nameBytes.Length)
                    {
                        nameLow = BitConverter.ToUInt64(nameBytes, 0) & 0xffff;
                    }
                    enumObjects.Add(Hex(mappingObject) + "@" + nameLow.ToString());
                }

                return string.Join("|", new string[]
                {
                    BitConverter.ToUInt32(state, 0).ToString(),
                    BitConverter.ToUInt32(state, 4).ToString(),
                    Hex(BitConverter.ToUInt64(state, 8)),
                    Hex(BitConverter.ToUInt64(state, 0x10)),
                    BitConverter.ToUInt64(state, 0x18).ToString(),
                    Hex(BitConverter.ToUInt64(state, 0x20)),
                    BitConverter.ToUInt32(state, 0x40).ToString(),
                    BitConverter.ToUInt32(state, 0x44).ToString(),
                    Hex(BitConverter.ToUInt64(state, 0x48)),
                    string.Join(",", enumCounts),
                    BitConverter.ToUInt32(state, 0x100).ToString(),
                    Hex(BitConverter.ToUInt64(state, 0x108)),
                    Hex(BitConverter.ToUInt64(state, 0x110)),
                    BitConverter.ToUInt32(state, 0x118).ToString(),
                    Hex(BitConverter.ToUInt64(state, 0x120)),
                    Hex(BitConverter.ToUInt64(state, 0x128)),
                    Hex(BitConverter.ToUInt64(state, 0x130)),
                    BitConverter.ToUInt64(state, 0x138).ToString(),
                    Hex(BitConverter.ToUInt64(state, 0x140)),
                    BitConverter.ToUInt32(state, 0x148).ToString(),
                    Hex(BitConverter.ToUInt64(state, 0x150)),
                    Hex(BitConverter.ToUInt64(state, 0x158)),
                    BitConverter.ToUInt64(state, 0x160).ToString(),
                    Hex(BitConverter.ToUInt64(state, 0x168)),
                    Hex(BitConverter.ToUInt64(state, 0x170)),
                    BitConverter.ToUInt32(state, 0x178).ToString(),
                    BitConverter.ToUInt32(state, 0x180).ToString(),
                    Hex(BitConverter.ToUInt64(state, 0x188)),
                    BitConverter.ToUInt32(state, 0x190).ToString(),
                    Hex(BitConverter.ToUInt64(state, 0x198)),
                    Hex(BitConverter.ToUInt64(state, 0x1a0)),
                    Hex(BitConverter.ToUInt64(state, 0x1a8)),
                    BitConverter.ToUInt32(state, 0x1b0).ToString(),
                    Hex(BitConverter.ToUInt64(state, 0x1b8)),
                    Hex(BitConverter.ToUInt64(state, 0x1c0)),
                    Hex(BitConverter.ToUInt64(state, 0x1c8)),
                    BitConverter.ToUInt32(state, 0x1d0).ToString(),
                    string.Join(",", enumObjects)
                });
            }
            finally
            {
                CloseHandle(handle);
            }
        }
    }

    private static string FindVirtualSlot(
        IntPtr handle,
        SortedSet<ulong> subsystemObjects,
        ulong moduleStart,
        ulong moduleEnd)
    {
        if (subsystemObjects.Count == 0) return "null";
        ulong first = ulong.MinValue;
        foreach (ulong item in subsystemObjects) {
            first = item;
            break;
        }

        byte[] head = new byte[ObjectHeaderSize];
        byte[] methodBytes = new byte[8];
        int read;
        if (!TryRead(handle, first, head, head.Length, out read) || read != head.Length) return "null";
        ulong vtable = BitConverter.ToUInt64(head, 0);
        ulong method = 0;
        if (TryRead(handle, vtable + 0x98, methodBytes, methodBytes.Length, out read) &&
            read == methodBytes.Length)
        {
            method = BitConverter.ToUInt64(methodBytes, 0);
        }
        return
            "{\"Vtable\":\"" + Hex(vtable) +
            "\",\"SlotOffset\":\"0x98\"," +
            "\"RuntimeTarget\":\"" + Hex(method) +
            "\",\"TargetRva\":\"" +
            (method >= moduleStart && method < moduleEnd
                ? Hex(method - moduleStart)
                : "outside_module") +
            "\"}";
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

    private static string JsonName(string value)
    {
        if (value == null) return "null";
        StringBuilder escaped = new StringBuilder("\"");
        foreach (char c in value)
        {
            if (c == '"' || c == '\\') escaped.Append('\\').Append(c);
            else if (c < 0x20) escaped.Append("\\u").Append(((int)c).ToString("x4", CultureInfo.InvariantCulture));
            else escaped.Append(c);
        }
        return escaped.Append('"').ToString();
    }

    private static string BuildPrimaryAttackDelegateEvidence(IntPtr handle, byte[] binding, ulong start, ulong end)
    {
        int read;
        if(binding.Length < 0x28 || BitConverter.ToUInt64(binding,0)!=start+0xc174be0)
            return "{\"Status\":\"unsupported_primary_attack_binding_type\",\"RuntimeEventAccepted\":false}";
        ulong storage=BitConverter.ToUInt64(binding,0x20);
        byte[] header=new byte[16];
        if(storage<0x10000 || !TryRead(handle,storage,header,16,out read) || read!=16)
            return "{\"Status\":\"attack_delegate_storage_unreadable\"}";
        int count=BitConverter.ToInt32(header,8);ulong instance=BitConverter.ToUInt64(header,0);
        if(count<=0 || count>4096 || instance<0x10000)
            return "{\"Status\":\"attack_delegate_instance_unproven\"}";
        byte[] body=new byte[0x50], table=new byte[0x50], again=new byte[16], bodyAgain=new byte[0x50];
        if(!TryRead(handle,instance,body,body.Length,out read) || read!=body.Length)
            return "{\"Status\":\"attack_delegate_instance_unreadable\"}";
        ulong vtable=BitConverter.ToUInt64(body,0);
        if(vtable<start || vtable>end-0x50 || !TryRead(handle,vtable,table,table.Length,out read) || read!=table.Length)
            return "{\"Status\":\"attack_delegate_vtable_unproven\"}";
        ulong check=BitConverter.ToUInt64(table,0x30), execute=BitConverter.ToUInt64(table,0x48);
        if(check<start || check>=end || execute<start || execute>=end ||
           !TryRead(handle,storage,again,16,out read) || read!=16 || HexBytes(header)!=HexBytes(again) ||
           !TryRead(handle,instance,bodyAgain,bodyAgain.Length,out read) || read!=bodyAgain.Length || HexBytes(body)!=HexBytes(bodyAgain))
            return "{\"Status\":\"attack_delegate_changed_or_targets_unproven\"}";
        return "{\"Status\":\"primary_attack_delegate_targets_snapshot\",\"Instance\":\""+Hex(instance)+
            "\",\"VtableRva\":\""+Hex(vtable-start)+"\",\"PreExecutionCheckRva\":\""+Hex(check-start)+
            "\",\"ExecuteRva\":\""+Hex(execute-start)+"\",\"InstanceHex\":\""+HexBytes(body)+
            "\",\"RuntimeEventAccepted\":false,\"BusinessRejectionAccepted\":false,\"GameFunctionsInvoked\":false}";
    }

    private static string BuildMovementDelegateEvidence(
        IntPtr handle, byte[] binding, ulong moduleStart, ulong moduleEnd,
        ulong objectTable, int objectCount, ulong pawn, bool exactMoveAction)
    {
        // Character binding construction64D6560 and execution64E1780/64E1930.
        // Other delegate specializations must not be interpreted with this layout.
        if (BitConverter.ToUInt64(binding, 0) != moduleStart + 0xc174c10)
            return "{\"Status\":\"unsupported_binding_specialization\",\"RuntimeEventAccepted\":false}";
        int read;
        ulong storage = BitConverter.ToUInt64(binding, 0x20);
        byte[] storageBytes = new byte[16];
        if (!TryRead(handle, storage, storageBytes, storageBytes.Length, out read) || read != storageBytes.Length)
            return "{\"Status\":\"delegate_storage_unreadable\"}";
        int storageCount = BitConverter.ToInt32(storageBytes, 8);
        ulong instance = BitConverter.ToUInt64(storageBytes, 0);
        if (storageCount <= 0 || storageCount > 4096 || instance < 0x10000)
            return "{\"Status\":\"delegate_storage_unbound_or_unknown\"}";
        byte[] instanceBytes = new byte[0x30];
        if (!TryRead(handle, instance, instanceBytes, instanceBytes.Length, out read) || read != instanceBytes.Length ||
            BitConverter.ToUInt64(instanceBytes, 0) != moduleStart + 0xc175d80)
            return "{\"Status\":\"delegate_instance_identity_unproven\"}";
        int ownerIndex = BitConverter.ToInt32(instanceBytes, 0x18);
        int ownerSerial = BitConverter.ToInt32(instanceBytes, 0x1c);
        bool ownerMatchesPawn = false;
        byte[] pointer = new byte[8];
        if (ownerIndex >= 0 && ownerIndex < objectCount && ownerSerial > 0 &&
            TryRead(handle, objectTable + (ulong)(ownerIndex >> 16) * 8, pointer, 8, out read) && read == 8)
        {
            ulong chunk = BitConverter.ToUInt64(pointer, 0);
            byte[] item = new byte[24];
            byte[] pawnHeader = new byte[0x28];
            if (chunk >= 0x10000 && TryRead(handle, chunk + (ulong)(ownerIndex & 0xffff) * 24,
                item, 24, out read) && read == 24 && BitConverter.ToInt32(item, 0x10) == ownerSerial &&
                (BitConverter.ToUInt32(item, 4) & 0x10200000U) == 0 &&
                BitConverter.ToUInt64(item, 8) == pawn &&
                TryRead(handle, pawn, pawnHeader, pawnHeader.Length, out read) && read == pawnHeader.Length &&
                BitConverter.ToInt32(pawnHeader, 0x0c) == ownerIndex &&
                BitConverter.ToUInt64(pawnHeader, 0) >= moduleStart && BitConverter.ToUInt64(pawnHeader, 0) < moduleEnd)
                ownerMatchesPawn = true;
        }
        ulong callback = BitConverter.ToUInt64(instanceBytes, 0x20);
        int adjustment = BitConverter.ToInt32(instanceBytes, 0x28);
        ulong expectedRva = binding[0x18] == 1 ? 0x64da23cUL :
            binding[0x18] == 2 ? 0x64e85b0UL : binding[0x18] == 16 ? 0x64e8550UL : 0;
        bool callbackMatches = expectedRva != 0 && callback == moduleStart + expectedRva && adjustment == 0;
        ulong triggeredTarget = 0;
        byte[] pawnVtable = new byte[8];
        if (binding[0x18] == 1 && ownerMatchesPawn &&
            TryRead(handle, pawn, pawnVtable, 8, out read) && read == 8)
        {
            ulong vtable = BitConverter.ToUInt64(pawnVtable, 0);
            if (vtable >= moduleStart && vtable + 0xa28 <= moduleEnd &&
                TryRead(handle, vtable + 0xa20, pointer, 8, out read) && read == 8)
                triggeredTarget = BitConverter.ToUInt64(pointer, 0);
        }
        bool matches = exactMoveAction && ownerMatchesPawn && callbackMatches &&
            (binding[0x18] != 1 || triggeredTarget == moduleStart + 0x64e82e0);
        return "{\"Status\":\"read_only_delegate_snapshot\",\"Storage\":\"" + Hex(storage) +
            "\",\"Instance\":\"" + Hex(instance) + "\",\"OwnerIndex\":" + ownerIndex +
            ",\"OwnerSerial\":" + ownerSerial + ",\"OwnerMatchesPawn\":" + (ownerMatchesPawn ? "true" : "false") +
            ",\"Callback\":\"" + Hex(callback) + "\",\"ThisAdjustment\":" + adjustment +
            ",\"TriggeredVirtualTarget\":\"" + Hex(triggeredTarget) +
            "\",\"MatchesExpectedMoveBinding\":" + (matches ? "true" : "false") +
            ",\"RuntimeEventAccepted\":false,\"InstanceHex\":\"" + HexBytes(instanceBytes) + "\"}";
    }

    private static string BuildControllerBindingEvidence(
        IntPtr handle, ulong controller, ulong moduleStart, ulong moduleEnd,
        ulong objectTable, int objectCount, ulong pawn, ulong playerInput)
    {
        // Evidence 097/098: owner+178 -> DCInputComponent, +148 TArray of
        // binding pointers. Binding+10 is FWeakObjectPtr(index, serial), not UObject*.
        byte[] pointer = new byte[8];
        int read;
        if (!TryRead(handle, controller + 0x178, pointer, 8, out read) || read != 8)
            return "{\"Status\":\"owner_component_unreadable\"}";
        ulong component = BitConverter.ToUInt64(pointer, 0);
        if (component < 0x10000) return "{\"Status\":\"component_absent\"}";
        byte[] body = new byte[0x180];
        if (!TryRead(handle, component, body, body.Length, out read) || read != body.Length)
            return "{\"Status\":\"component_unreadable\"}";
        byte[] classBytes = new byte[8];
        if (!TryRead(handle, moduleStart + 0xe427978, classBytes, 8, out read) || read != 8)
            return "{\"Status\":\"canonical_class_unreadable\"}";
        ulong canonicalClass = BitConverter.ToUInt64(classBytes, 0);
        ulong actualClass = BitConverter.ToUInt64(body, 0x10);
        string identity = "\"Component\":\"" + Hex(component) +
            "\",\"Class\":\"" + Hex(actualClass) +
            "\",\"NativeVtable\":\"" + Hex(BitConverter.ToUInt64(body, 0)) + "\"";
        // Do not reuse the old unvalidated SuperStruct walker. Unsupported
        // subclasses remain unknown, not missing bindings, and never open W gate.
        if (canonicalClass < 0x10000 || actualClass != canonicalClass ||
            BitConverter.ToUInt64(body, 0) != moduleStart + 0xbe2ba58)
            return "{" + identity + ",\"Status\":\"type_identity_unproven\"}";
        ulong data = BitConverter.ToUInt64(body, 0x148);
        int count = BitConverter.ToInt32(body, 0x150);
        int capacity = BitConverter.ToInt32(body, 0x154);
        if (count < 0 || capacity < count || capacity > 4096 || count > 512 ||
            (count > 0 && data < 0x10000))
            return "{" + identity + ",\"Status\":\"container_bounds_invalid\"}";
        List<string> bindings = new List<string>();
        HashSet<ulong> exactMoveActions = new HashSet<ulong>();
        string noneName;
        bool namePoolValidated = TryReadNativeFName(handle, moduleStart, 0, out noneName) && noneName == "None";
        byte[] actionClassBytes = new byte[8];
        ulong canonicalActionClass = 0;
        if (TryRead(handle, moduleStart + 0xe3ea608, actionClassBytes, 8, out read) && read == 8)
            canonicalActionClass = BitConverter.ToUInt64(actionClassBytes, 0);
        string componentClassName = null;
        string actionClassName = null;
        byte[] knownClassHeader = new byte[0x28];
        if (namePoolValidated && TryRead(handle, canonicalClass, knownClassHeader, knownClassHeader.Length, out read) && read == knownClassHeader.Length)
            TryReadNativeFName(handle, moduleStart, BitConverter.ToUInt64(knownClassHeader, 0x18), out componentClassName);
        if (namePoolValidated && TryRead(handle, canonicalActionClass, knownClassHeader, knownClassHeader.Length, out read) && read == knownClassHeader.Length)
            TryReadNativeFName(handle, moduleStart, BitConverter.ToUInt64(knownClassHeader, 0x18), out actionClassName);
        bool nameIdentityCalibrated = namePoolValidated && componentClassName == "DCInputComponent" && actionClassName == "InputAction";
        for (int i = 0; i < count; i++)
        {
            if (!TryRead(handle, data + (ulong)i * 8, pointer, 8, out read) || read != 8)
                return "{" + identity + ",\"Status\":\"container_changed_or_unreadable\"}";
            ulong binding = BitConverter.ToUInt64(pointer, 0);
            byte[] entry = new byte[0x38];
            if (!TryRead(handle, binding, entry, entry.Length, out read) || read != entry.Length)
            {
                bindings.Add("{\"Binding\":\"" + Hex(binding) + "\",\"Readable\":false}");
                continue;
            }
            int index = BitConverter.ToInt32(entry, 0x10);
            int serial = BitConverter.ToInt32(entry, 0x14);
            ulong action = 0;
            string state = "weak_reference_invalid";
            string actionNameRaw = "";
            string weakItemHex = "";
            string weakObjectHeaderHex = "";
            ulong weakCandidate = 0;
            string actionName = null;
            string actionOuterName = null;
            string actionOuterType = null;
            bool exactMoveAction = false;
            if (index >= 0 && index < objectCount && serial > 0)
            {
                byte[] chunkBytes = new byte[8];
                if (TryRead(handle, objectTable + (ulong)(index >> 16) * 8,
                    chunkBytes, 8, out read) && read == 8)
                {
                    ulong chunk = BitConverter.ToUInt64(chunkBytes, 0);
                    byte[] item = new byte[24];
                    if (chunk >= 0x10000 && TryRead(handle, chunk + (ulong)(index & 0xffff) * 24,
                        item, 24, out read) && read == 24)
                    {
                        weakItemHex = HexBytes(item);
                        // Native resolver 18D93B0: item+0 contains flags,
                        // item+8 is UObject*, item+10 is serial (24-byte stride).
                        ulong candidate = BitConverter.ToUInt64(item, 8);
                        weakCandidate = candidate;
                        byte[] header = new byte[0x28];
                        bool headerReadable = TryRead(handle, candidate, header, header.Length, out read) && read == header.Length;
                        if (headerReadable) weakObjectHeaderHex = HexBytes(header);
                        state = BitConverter.ToInt32(item, 0x10) != serial ? "item_serial_mismatch" :
                            (BitConverter.ToUInt32(item, 4) & 0x10200000U) != 0 ? "native_object_flags_rejected" :
                            !headerReadable ? "object_header_unreadable" :
                            BitConverter.ToInt32(header, 0x0c) != index ? "object_index_mismatch" : "object_vtable_unproven";
                        if (BitConverter.ToInt32(item, 0x10) == serial &&
                            (BitConverter.ToUInt32(item, 4) & 0x10200000U) == 0 && headerReadable &&
                            BitConverter.ToInt32(header, 0x0c) == index &&
                            BitConverter.ToUInt64(header, 0) >= moduleStart &&
                            BitConverter.ToUInt64(header, 0) < moduleEnd)
                        {
                            action = candidate;
                            state = "weak_index_serial_validated";
                            actionNameRaw = Hex(BitConverter.ToUInt64(header, 0x18));
                            if (nameIdentityCalibrated)
                            {
                                TryReadNativeFName(handle, moduleStart, BitConverter.ToUInt64(header, 0x18), out actionName);
                                byte[] outerHeader = new byte[0x28];
                                ulong outer = BitConverter.ToUInt64(header, 0x20);
                                if (TryRead(handle, outer, outerHeader, outerHeader.Length, out read) && read == outerHeader.Length)
                                {
                                    TryReadNativeFName(handle, moduleStart, BitConverter.ToUInt64(outerHeader, 0x18), out actionOuterName);
                                    byte[] outerClassHeader = new byte[0x28];
                                    if (TryRead(handle, BitConverter.ToUInt64(outerHeader, 0x10), outerClassHeader,
                                        outerClassHeader.Length, out read) && read == outerClassHeader.Length)
                                        TryReadNativeFName(handle, moduleStart, BitConverter.ToUInt64(outerClassHeader, 0x18), out actionOuterType);
                                }
                                exactMoveAction = actionName == "IA_Move" && actionOuterType == "Package" &&
                                    actionOuterName == "/Game/DungeonCrawler/Core/Input/Action/Common/IA_Move" &&
                                    canonicalActionClass >= 0x10000 && BitConverter.ToUInt64(header, 0x10) == canonicalActionClass;
                                if (exactMoveAction) exactMoveActions.Add(action);
                            }
                        }
                    }
                }
            }
            bindings.Add("{\"Binding\":\"" + Hex(binding) +
                "\",\"EventByte\":" + entry[0x18] +
                ",\"ActionObjectIndex\":" + index + ",\"ActionObjectSerial\":" + serial +
                ",\"WeakItemHex\":\"" + weakItemHex + "\",\"WeakCandidate\":\"" + Hex(weakCandidate) +
                "\",\"WeakObjectHeaderHex\":\"" + weakObjectHeaderHex + "\"" +
                ",\"Action\":\"" + Hex(action) + "\",\"ActionNameRaw\":\"" + actionNameRaw +
                "\",\"ReferenceStatus\":\"" + state + "\",\"ActionName\":" + JsonName(actionName) +
                ",\"ActionOuterName\":" + JsonName(actionOuterName) + ",\"ActionOuterType\":" + JsonName(actionOuterType) +
                ",\"IsExactShippedMoveAction\":" + (exactMoveAction ? "true" : "false") +
                ",\"DelegateEvidence\":" + (actionName == "IA_PrimaryAttack" && actionOuterName == "/Game/DungeonCrawler/Core/Input/Action/Character/IA_PrimaryAttack" ? BuildPrimaryAttackDelegateEvidence(handle, entry, moduleStart, moduleEnd) : BuildMovementDelegateEvidence(
                    handle, entry, moduleStart, moduleEnd, objectTable, objectCount, pawn, exactMoveAction)) +
                ",\"BindingHex\":\"" + HexBytes(entry) + "\"}");
        }
        // A second header read detects simple rebuild races. No pointer or count
        // observation is labelled IA_Move or movement acceptance.
        byte[] after = new byte[16];
        if (!TryRead(handle, component + 0x148, after, 16, out read) || read != 16 ||
            BitConverter.ToUInt64(after, 0) != data || BitConverter.ToInt32(after, 8) != count ||
            BitConverter.ToInt32(after, 12) != capacity)
            return "{" + identity + ",\"Status\":\"container_changed\"}";
        return "{" + identity + ",\"Status\":\"read_only_snapshot\",\"NamePoolNoneValidated\":" +
            (namePoolValidated ? "true" : "false") + ",\"Count\":" + count +
            ",\"NameIdentityCalibrated\":" + (nameIdentityCalibrated ? "true" : "false") +
            ",\"CanonicalComponentClassName\":" + JsonName(componentClassName) +
            ",\"CanonicalActionClassName\":" + JsonName(actionClassName) +
            ",\"Capacity\":" + capacity + ",\"Bindings\":[" + string.Join(",", bindings) +
            "],\"ActionInstances\":[" + string.Join(",", new List<ulong>(exactMoveActions).ConvertAll(
                action => BuildActionInstanceEvidence(handle, playerInput, action))) +
            "],\"MovementAcceptance\":false}";
    }

    private static string BuildLoadingScreenGateEvidence(
        IntPtr handle, ulong controller, ulong moduleStart, ulong moduleEnd, ulong objectTable, int objectCount)
    {
        // LocalPlayer.Outer was proven GameEngine in run082753. Locate the
        // owning World candidate from Controller.Outers instead; never cast an
        // engine into GI. Native63DE730 then uses World+228 with a GI type check.
        byte[] canonicalBytes = new byte[8];
        int read;
        ulong cursor = controller, world = 0;
        List<string> outerTrace = new List<string>();
        HashSet<ulong> visited = new HashSet<ulong>();
        for (int depth = 0; depth < 8 && cursor >= 0x10000 && visited.Add(cursor); depth++)
        {
            byte[] header = new byte[0x28], classHeader = new byte[0x28];
            string className;
            if (!TryRead(handle, cursor, header, header.Length, out read) || read != header.Length ||
                BitConverter.ToUInt64(header, 0) < moduleStart || BitConverter.ToUInt64(header, 0) >= moduleEnd ||
                !TryRead(handle, BitConverter.ToUInt64(header, 0x10), classHeader, classHeader.Length, out read) || read != classHeader.Length ||
                !TryReadNativeFName(handle, moduleStart, BitConverter.ToUInt64(classHeader, 0x18), out className)) break;
            outerTrace.Add("{\"Object\":\"" + Hex(cursor) + "\",\"ClassName\":" + JsonName(className) + "}");
            if (className == "World") { world = cursor; break; }
            cursor = BitConverter.ToUInt64(header, 0x20);
        }
        if (world == 0 || !TryRead(handle, world + 0x228, canonicalBytes, 8, out read) || read != 8)
            return "{\"Status\":\"controller_owning_world_unproven\",\"OuterTrace\":[" + string.Join(",", outerTrace) + "]}";
        ulong gameInstance = BitConverter.ToUInt64(canonicalBytes, 0);
        byte[] body = new byte[0x240];
        if (!TryRead(handle, gameInstance, body, body.Length, out read) || read != body.Length ||
            !TryRead(handle, moduleStart + 0xe425508, canonicalBytes, 8, out read) || read != 8 ||
            BitConverter.ToUInt64(canonicalBytes, 0) < 0x10000 ||
            BitConverter.ToUInt64(body, 0) < moduleStart || BitConverter.ToUInt64(body, 0) >= moduleEnd)
            return "{\"Status\":\"game_instance_outer_identity_unproven\"}";
        ulong actualClass = BitConverter.ToUInt64(body, 0x10), canonicalClass = BitConverter.ToUInt64(canonicalBytes, 0);
        byte[] actualClassHeader = new byte[0x40], canonicalClassHeader = new byte[0x40];
        string actualClassName = null;
        bool nativeClassMatch = actualClass == canonicalClass;
        if (TryRead(handle, actualClass, actualClassHeader, actualClassHeader.Length, out read) && read == actualClassHeader.Length)
        {
            TryReadNativeFName(handle, moduleStart, BitConverter.ToUInt64(actualClassHeader, 0x18), out actualClassName);
            if (!nativeClassMatch && TryRead(handle, canonicalClass, canonicalClassHeader, canonicalClassHeader.Length, out read) && read == canonicalClassHeader.Length)
            {
                // Native18237D0: compare StructBaseChain[base depth] to base+30.
                // +30 is not an unverified SuperStruct pointer walk.
                int baseDepth = BitConverter.ToInt32(canonicalClassHeader, 0x38);
                int actualDepth = BitConverter.ToInt32(actualClassHeader, 0x38);
                ulong chain = BitConverter.ToUInt64(actualClassHeader, 0x30);
                byte[] ancestor = new byte[8];
                if (baseDepth >= 0 && baseDepth <= 128 && actualDepth >= baseDepth && actualDepth <= 128 && chain >= 0x10000 &&
                    TryRead(handle, chain + (ulong)baseDepth * 8, ancestor, 8, out read) && read == 8)
                    nativeClassMatch = BitConverter.ToUInt64(ancestor, 0) == canonicalClass + 0x30;
            }
        }
        if (!nativeClassMatch)
            return "{\"Status\":\"game_instance_outer_class_chain_unproven\",\"Candidate\":\"" + Hex(gameInstance) +
                "\",\"ActualClass\":\"" + Hex(actualClass) + "\",\"ActualClassName\":" + JsonName(actualClassName) +
                ",\"CandidateHeaderHex\":\"" + HexBytes(new ArraySegment<byte>(body, 0, 0x28).ToArray()) + "\"}";
        ulong loading = BitConverter.ToUInt64(body, 0x230), buffer = BitConverter.ToUInt64(body, 0x238);
        string bufferCondition = buffer == 0 ? "false" : "null";
        string bufferStatus = buffer == 0 ? "buffer_null" : "buffer_widget_unreadable";
        int bufferFlags = -1;
        string bufferHeaderHex = "", bufferPredicateEvidence = "null";
        if (buffer >= 0x10000)
        {
            byte[] bufferBody = new byte[0xe0];
            if (TryRead(handle, buffer, bufferBody, bufferBody.Length, out read) && read == bufferBody.Length &&
                BitConverter.ToUInt64(bufferBody, 0) >= moduleStart && BitConverter.ToUInt64(bufferBody, 0) < moduleEnd)
            {
                bufferHeaderHex = HexBytes(bufferBody);
                bufferFlags = bufferBody[0xd9];
                // Native49E3360 and49296FA both return false when D9&20==0.
                if ((bufferFlags & 0x20) == 0) { bufferCondition = "false"; bufferStatus = "native_widget_bit_clear"; }
                else
                {
                    bool? state;
                    bufferPredicateEvidence = BuildViewportBufferPredicate(handle, buffer, bufferBody, moduleStart, moduleEnd, objectTable, objectCount, out state);
                    bufferCondition = state.HasValue ? (state.Value ? "true" : "false") : "null";
                    bufferStatus = state.HasValue ? "native_viewport_predicate_evaluated" : "viewport_predicate_unproven";
                }
            }
        }
        string primaryValid = loading == 0 ? "false" : "null";
        string widgetHeaderHex = "", itemHex = "";
        if (loading >= 0x10000)
        {
            byte[] widget = new byte[0x28], pointer = new byte[8], item = new byte[24];
            if (TryRead(handle, loading, widget, widget.Length, out read) && read == widget.Length)
            {
                widgetHeaderHex = HexBytes(widget);
                int index = BitConverter.ToInt32(widget, 0x0c);
                if (index >= 0 && index < objectCount &&
                    TryRead(handle, objectTable + (ulong)(index >> 16) * 8, pointer, 8, out read) && read == 8)
                {
                    ulong chunk = BitConverter.ToUInt64(pointer, 0);
                    if (chunk >= 0x10000 && TryRead(handle, chunk + (ulong)(index & 0xffff) * 24, item, 24, out read) && read == 24 &&
                        BitConverter.ToUInt64(item, 8) == loading)
                    {
                        itemHex = HexBytes(item);
                        primaryValid = (BitConverter.ToUInt32(item, 4) & 0x10200000U) == 0 ? "true" : "false";
                    }
                }
            }
        }
        byte[] after = new byte[16];
        if (!TryRead(handle, gameInstance + 0x230, after, 16, out read) || read != 16 ||
            BitConverter.ToUInt64(after, 0) != loading || BitConverter.ToUInt64(after, 8) != buffer)
            return "{\"Status\":\"loading_widget_fields_changed\"}";
        return "{\"Status\":\"loading_screen_gate_snapshot\",\"GameInstance\":\"" + Hex(gameInstance) +
            "\",\"WorldCandidate\":\"" + Hex(world) + "\",\"OuterTrace\":[" + string.Join(",", outerTrace) + "]" +
            ",\"ActualClassName\":" + JsonName(actualClassName) + ",\"ClassIdentityMethod\":\"native_18237D0_predicate" +
            "\",\"LoadingScreenWidget\":\"" + Hex(loading) + "\",\"BufferLoadingScreenWidget\":\"" + Hex(buffer) +
            "\",\"PrimaryConditionWouldReturnTrue\":" + primaryValid +
            ",\"BufferConditionWouldReturnTrue\":" + bufferCondition + ",\"BufferPredicateStatus\":\"" + bufferStatus +
            "\",\"BufferWidgetD9\":" + bufferFlags + ",\"BufferWidgetHeaderHex\":\"" + bufferHeaderHex +
            "\",\"BufferPredicateEvidence\":" + bufferPredicateEvidence + ",\"BufferConditionAccepted\":false,\"WidgetHeaderHex\":\"" + widgetHeaderHex +
            "\",\"WidgetObjectItemHex\":\"" + itemHex + "\",\"ReadinessEvidence\":" +
            BuildTypedReadinessEvidence(handle, controller, world, gameInstance, moduleStart, moduleEnd, objectTable, objectCount) +
            ",\"RuntimeCallbackExecuted\":false}";
    }

    private static string ReadTypedObjectEvidence(IntPtr handle, ulong address, ulong classGlobalRva,
        ulong moduleStart, ulong moduleEnd, ulong objectTable, int objectCount, int length, out byte[] body)
    {
        body = null; int read;
        byte[] header = new byte[length], pointer = new byte[8], item = new byte[24];
        if (!TryRead(handle, address, header, length, out read) || read != length ||
            BitConverter.ToUInt64(header, 0) < moduleStart || BitConverter.ToUInt64(header, 0) >= moduleEnd)
            return "{\"Status\":\"object_unreadable_or_vtable_unproven\"}";
        int index = BitConverter.ToInt32(header, 0x0c);
        if (index < 0 || index >= objectCount || !TryRead(handle, objectTable + (ulong)(index >> 16) * 8, pointer, 8, out read) || read != 8)
            return "{\"Status\":\"object_index_unproven\"}";
        ulong chunk = BitConverter.ToUInt64(pointer, 0);
        if (chunk < 0x10000 || !TryRead(handle, chunk + (ulong)(index & 0xffff) * 24, item, 24, out read) || read != 24 ||
            BitConverter.ToUInt64(item, 8) != address || (BitConverter.ToUInt32(item, 4) & 0x10200000U) != 0 || BitConverter.ToInt32(item, 0x10) <= 0)
            return "{\"Status\":\"object_backreference_or_flags_unproven\"}";
        ulong actualClass = BitConverter.ToUInt64(header, 0x10);
        byte[] actual = new byte[0x40], canonical = new byte[0x40]; string name = null;
        if (!TryRead(handle, actualClass, actual, actual.Length, out read) || read != actual.Length)
            return "{\"Status\":\"actual_class_unreadable\"}";
        TryReadNativeFName(handle, moduleStart, BitConverter.ToUInt64(actual, 0x18), out name);
        bool matches = classGlobalRva == 0;
        if (classGlobalRva != 0 && TryRead(handle, moduleStart + classGlobalRva, pointer, 8, out read) && read == 8)
        {
            ulong expected = BitConverter.ToUInt64(pointer, 0);
            matches = expected >= 0x10000 && actualClass == expected;
            if (!matches && expected >= 0x10000 && TryRead(handle, expected, canonical, canonical.Length, out read) && read == canonical.Length)
            {
                int baseDepth = BitConverter.ToInt32(canonical, 0x38), actualDepth = BitConverter.ToInt32(actual, 0x38);
                ulong chain = BitConverter.ToUInt64(actual, 0x30);
                if (baseDepth >= 0 && baseDepth <= actualDepth && actualDepth <= 128 && chain >= 0x10000 &&
                    TryRead(handle, chain + (ulong)baseDepth * 8, pointer, 8, out read) && read == 8)
                    matches = BitConverter.ToUInt64(pointer, 0) == expected + 0x30;
            }
        }
        byte[] finalHeader = new byte[0x28], finalItem = new byte[24];
        if (!TryRead(handle, objectTable + (ulong)(index >> 16) * 8, pointer, 8, out read) || read != 8 ||
            BitConverter.ToUInt64(pointer, 0) != chunk ||
            !TryRead(handle, chunk + (ulong)(index & 0xffff) * 24, finalItem, 24, out read) || read != 24 ||
            BitConverter.ToUInt64(finalItem, 8) != address || BitConverter.ToInt32(finalItem, 0x10) != BitConverter.ToInt32(item, 0x10) ||
            (BitConverter.ToUInt32(finalItem, 4) & 0x10200000U) != 0 ||
            !TryRead(handle, address, finalHeader, finalHeader.Length, out read) || read != finalHeader.Length ||
            HexBytes(finalHeader) != HexBytes(new ArraySegment<byte>(header, 0, 0x28).ToArray()))
            return "{\"Status\":\"object_identity_changed_or_unreadable\"}";
        if (matches) body = header;
        return "{\"Status\":\"" + (matches ? (classGlobalRva == 0 ? "object_identity_snapshot" : "typed_object_snapshot") : "canonical_class_unproven") +
            "\",\"Object\":\"" + Hex(address) + "\",\"ClassName\":" + JsonName(name) +
            ",\"CanonicalClassAccepted\":" + (matches && classGlobalRva != 0 ? "true" : "false") +
            ",\"Index\":" + index + ",\"Serial\":" + BitConverter.ToInt32(item, 0x10) + "}";
    }

    private static bool ReadAccountBytes259(IntPtr handle, ulong address, byte[] bytes, ref int budget)
    {
        if (bytes.Length < 1 || bytes.Length > 4096 || budget < bytes.Length || address < 0x10000 ||
            address >= 0x0000800000000000UL - (ulong)bytes.Length) return false;
        budget -= bytes.Length; int read;
        return TryRead(handle, address, bytes, bytes.Length, out read) && read == bytes.Length;
    }

    private static string ReadAccountString259(IntPtr handle, ulong owner, int offset, byte[] initial,
        bool exposeDesignId, ref int budget)
    {
        ulong data = BitConverter.ToUInt64(initial, offset);
        int count = BitConverter.ToInt32(initial, offset + 8), capacity = BitConverter.ToInt32(initial, offset + 12);
        if (count < 0 || count > 257 || capacity < count || capacity > 4096 ||
            (capacity > 0 && (data < 0x10000 || data >= 0x0000800000000000UL)))
            throw new InvalidOperationException("FString bounds unproven");
        byte[] content = new byte[count * 2], repeat = new byte[count * 2], header = new byte[16];
        if (count > 0 && (!ReadAccountBytes259(handle, data, content, ref budget) ||
            content[content.Length - 1] != 0 || content[content.Length - 2] != 0))
            throw new InvalidOperationException("FString unreadable or unterminated");
        if (!ReadAccountBytes259(handle, owner + (ulong)offset, header, ref budget) ||
            HexBytes(header) != HexBytes(new ArraySegment<byte>(initial, offset, 16).ToArray()) ||
            (count > 0 && (!ReadAccountBytes259(handle, data, repeat, ref budget) || HexBytes(content) != HexBytes(repeat))))
            throw new InvalidOperationException("FString changed or read budget exhausted");
        string text = count == 0 ? "" : new UnicodeEncoding(false, false, true).GetString(content, 0, content.Length - 2);
        if (text.IndexOf('\0') >= 0) throw new InvalidOperationException("Embedded FString terminator");
        string value;
        if (exposeDesignId) value = ",\"DesignId\":" + JsonName(text);
        else if (text.Length == 0) value = ",\"Digest\":null";
        else
        {
            if (correlationScope == null) throw new InvalidOperationException("Readiness correlation scope unset");
            byte[] digest; using (var hmac = new System.Security.Cryptography.HMACSHA256(correlationScope))
                digest = hmac.ComputeHash(content, 0, content.Length - 2);
            value = ",\"Digest\":\"" + HexBytes(digest) + "\"";
        }
        return "{\"Status\":\"stable_bounded_fstring\",\"Utf16Units\":" + text.Length +
            ",\"Empty\":" + (text.Length == 0 ? "true" : "false") + value + "}";
    }

    private static string ReadAccountArray259(IntPtr handle, ulong account, int offset, byte[] accountBytes,
        bool items, ref int budget)
    {
        ulong data = BitConverter.ToUInt64(accountBytes, offset);
        int count = BitConverter.ToInt32(accountBytes, offset + 8), capacity = BitConverter.ToInt32(accountBytes, offset + 12);
        int max = items ? 64 : 16, stride = items ? 0x188 : 0x18, prefix = items ? 0x28 : 0x18;
        if (count < 0 || count > max || capacity < count || capacity > 4096 ||
            (capacity > 0 && (data < 0x10000 || data >= 0x0000800000000000UL - (ulong)(count * stride))))
            throw new InvalidOperationException("Account array bounds unproven");
        var entries = new List<string>();
        for (int i = 0; i < count; i++)
        {
            ulong entry = data + (ulong)(i * stride); byte[] a = new byte[prefix], b = new byte[prefix];
            if (!ReadAccountBytes259(handle, entry, a, ref budget)) throw new InvalidOperationException("Account array entry unreadable or budget exhausted");
            string id = ReadAccountString259(handle, entry, 8, a, true, ref budget);
            if (!ReadAccountBytes259(handle, entry, b, ref budget) || HexBytes(a) != HexBytes(b))
                throw new InvalidOperationException("Account array entry changed");
            string values = items ? "\"UniqueId\":\"" + BitConverter.ToUInt64(a, 0).ToString(CultureInfo.InvariantCulture) +
                "\",\"InventoryId\":" + BitConverter.ToInt32(a, 0x18) + ",\"Slot\":" + BitConverter.ToInt32(a, 0x1c) +
                ",\"Count\":" + BitConverter.ToInt32(a, 0x20) : "\"Index\":" + BitConverter.ToInt32(a, 0);
            entries.Add("{" + values + ",\"Id\":" + id + "}");
        }
        byte[] after = new byte[16];
        if (!ReadAccountBytes259(handle, account + (ulong)offset, after, ref budget) ||
            HexBytes(after) != HexBytes(new ArraySegment<byte>(accountBytes, offset, 16).ToArray()))
            throw new InvalidOperationException("Account array header changed");
        return "{\"Status\":\"stable_bounded_account_array\",\"Count\":" + count + ",\"Capacity\":" + capacity +
            ",\"Empty\":" + (count == 0 ? "true" : "false") + ",\"HeaderHex\":\"" + HexBytes(after) +
            "\",\"Limit\":" + max + ",\"Entries\":[" + string.Join(",", entries) + "],\"MetaDataRead\":false}";
    }

    private static string BuildPawnAccountDataEvidence259(IntPtr handle, ulong pawn, ulong moduleStart,
        ulong moduleEnd, ulong objectTable, int objectCount)
    {
        const int maximum = 131072; int budget = maximum; byte[] pawnBytes, linkBytes;
        string pawnIdentity = ReadTypedObjectEvidence(handle, pawn, 0xe4214a0, moduleStart, moduleEnd,
            objectTable, objectCount, 0x868, out pawnBytes);
        if (pawnBytes == null) return "{\"Status\":\"unknown\",\"Reason\":\"typed_pawn_unproven\",\"PawnIdentity\":" + pawnIdentity + "}";
        ulong link = BitConverter.ToUInt64(pawnBytes, 0x860);
        string linkIdentity = ReadTypedObjectEvidence(handle, link, 0xe417380, moduleStart, moduleEnd,
            objectTable, objectCount, 0x28, out linkBytes);
        if (linkBytes == null) return "{\"Status\":\"unknown\",\"Reason\":\"typed_account_link_unproven\",\"AccountLinkIdentity\":" + linkIdentity + "}";
        ulong account = link + 0x118; byte[] data = new byte[0x118], after = new byte[0x118];
        try
        {
            // Read only the requested slices; unused buffer positions are never reported as raw evidence.
            byte[] designHead = new byte[16], remaining = new byte[0x50];
            if (!ReadAccountBytes259(handle, account + 0xa8, designHead, ref budget) ||
                !ReadAccountBytes259(handle, account + 0xc8, remaining, ref budget)) throw new InvalidOperationException("AccountData slices unreadable");
            Array.Copy(designHead, 0, data, 0xa8, designHead.Length); Array.Copy(remaining, 0, data, 0xc8, remaining.Length);
            string design = ReadAccountString259(handle, account, 0xa8, data, true, ref budget);
            string character = ReadAccountString259(handle, account, 0xc8, data, false, ref budget);
            string itemArray = ReadAccountArray259(handle, account, 0xe8, data, true, ref budget);
            string perks = ReadAccountArray259(handle, account, 0xf8, data, false, ref budget);
            string skills = ReadAccountArray259(handle, account, 0x108, data, false, ref budget);
            byte[] finalPawn, finalLink;
            string finalPawnIdentity = ReadTypedObjectEvidence(handle, pawn, 0xe4214a0, moduleStart, moduleEnd,
                objectTable, objectCount, 0x868, out finalPawn);
            string finalLinkIdentity = ReadTypedObjectEvidence(handle, link, 0xe417380, moduleStart, moduleEnd,
                objectTable, objectCount, 0x28, out finalLink);
            if (finalPawn == null || finalLink == null || pawnIdentity != finalPawnIdentity || linkIdentity != finalLinkIdentity ||
                BitConverter.ToUInt64(finalPawn, 0x860) != link ||
                !ReadAccountBytes259(handle, account + 0xa8, designHead, ref budget) ||
                !ReadAccountBytes259(handle, account + 0xc8, remaining, ref budget)) throw new InvalidOperationException("Pawn/AccountLink ownership changed");
            Array.Copy(designHead, 0, after, 0xa8, designHead.Length); Array.Copy(remaining, 0, after, 0xc8, remaining.Length);
            foreach (int offset in new int[] { 0xa8, 0xc8, 0xd8, 0xe8, 0xf8, 0x108 })
                if (HexBytes(new ArraySegment<byte>(data, offset, 16).ToArray()) != HexBytes(new ArraySegment<byte>(after, offset, 16).ToArray()))
                    throw new InvalidOperationException("AccountData identity/level/flags/array head changed");
            return "{\"Status\":\"stable_sequential_pawn_account_data\",\"Version\":\"" + AccountDataEvidenceVersion259 +
                "\",\"Source\":\"Pawn+860 typed AccountLink+118 retained AccountData\",\"PawnIdentity\":" + pawnIdentity +
                ",\"AccountLinkIdentity\":" + linkIdentity + ",\"PlayerCharacterIdA8\":" + design + ",\"CharacterIdC8\":" + character +
                ",\"Level\":" + BitConverter.ToInt32(data, 0xdc) + ",\"BInitRaw\":" + data[0xe0] +
                ",\"Items\":" + itemArray + ",\"Perks\":" + perks + ",\"Skills\":" + skills +
                ",\"BytesRead\":" + (maximum - budget) + ",\"Budget\":" + maximum +
                ",\"EquipmentComponentSource\":\"unknown_not_read\",\"AtomicSnapshot\":false,\"SessionMapRead\":false,\"RuntimeEventExecutionAccepted\":false}";
        }
        catch (Exception error)
        {
            return "{\"Status\":\"unknown\",\"Reason\":" + JsonName(error.Message) + ",\"BytesRead\":" + (maximum - budget) +
                ",\"Budget\":" + maximum + ",\"ArrayEmptinessAccepted\":false,\"Source\":\"typed AccountLink retained AccountData\"}";
        }
    }

    private static string BuildPawnAccountInitializationEvidence(IntPtr handle, ulong pawn, ulong moduleStart,
        ulong moduleEnd, ulong objectTable, int objectCount)
    {
        // Native64ECB10 copies the AccountDataReplication prefix of
        // MsgAccountLinkBegin.AccountData(+20) to Pawn+870 via6047C20.
        // AccountDataReplication is its first member; native602BA80 sets bInit+E0.
        // These are observations of retained data, never proof the event ran.
        byte[] body;
        string identity = ReadTypedObjectEvidence(handle, pawn, 0xe4214a0, moduleStart, moduleEnd,
            objectTable, objectCount, 0x958, out body);
        if (body == null) return "{\"Status\":\"pawn_account_type_unproven\",\"Identity\":" + identity + "}";
        ulong table = BitConverter.ToUInt64(body, 0); int read;
        byte[] slot = new byte[8];
        if (table < moduleStart || table > moduleEnd - 0xa78 ||
            !TryRead(handle, table + 0xa70, slot, 8, out read) || read != 8 ||
            BitConverter.ToUInt64(slot, 0) != moduleStart + 0x6805e30)
            return "{\"Status\":\"pawn_account_handler_unproven\",\"Identity\":" + identity + "}";
        // Separate byte associations from Pawn850 and copied AccountId870;
        // neither establishes selected-user authority or event execution.
        string pawnIdentifier = ReadNativeIdentifierAssociation(handle, pawn, body, 0x850, "pawn");
        string accountIdentifier = ReadNativeIdentifierAssociation(handle, pawn, body, 0x870, "pawn_account");
        byte[] after;
        string afterIdentity = ReadTypedObjectEvidence(handle, pawn, 0xe4214a0, moduleStart, moduleEnd,
            objectTable, objectCount, 0x958, out after);
        if (after == null || identity != afterIdentity || BitConverter.ToUInt64(after, 0) != table ||
            body[0x168] != after[0x168] ||
            HexBytes(new ArraySegment<byte>(body, 0x950, 6).ToArray()) !=
            HexBytes(new ArraySegment<byte>(after, 0x950, 6).ToArray()) ||
            !TryRead(handle, table + 0xa70, slot, 8, out read) || read != 8 ||
            BitConverter.ToUInt64(slot, 0) != moduleStart + 0x6805e30)
            return "{\"Status\":\"pawn_account_snapshot_changed\"}";
        bool valid = true;
        for (int i = 0; i < 6; i++) if (body[0x950 + i] > 1) valid = false;
        return "{\"Status\":\"stable_sequential_pawn_account_snapshot\",\"Identity\":" + identity +
            ",\"RoleByte168\":" + body[0x168] + ",\"BInitRaw\":" + body[0x950] +
            ",\"ReplicationByteE1Raw\":" + body[0x951] + ",\"BLoginRaw\":" + body[0x952] +
            ",\"BAliveRaw\":" + body[0x953] + ",\"ReplicationByteE4Raw\":" + body[0x954] +
            ",\"ReplicationByteE5Raw\":" + body[0x955] + ",\"BooleanBytesValid\":" + (valid ? "true" : "false") +
            ",\"PawnIdentifierAssociation\":" + pawnIdentifier + ",\"AccountIdentifierAssociation\":" + accountIdentifier +
            ",\"RuntimeEventExecutionAccepted\":false,\"OverallInitializationAccepted\":false}";
    }

    private static string BuildNativeContextEvidence(IntPtr handle, ulong gameInstance, ulong world, ulong moduleStart,
        ulong moduleEnd, ulong objectTable, int objectCount)
    {
        byte[] instanceBody, worldBody; int read;
        string instanceIdentity = ReadTypedObjectEvidence(handle, gameInstance, 0xe425508, moduleStart, moduleEnd, objectTable, objectCount, 0x38, out instanceBody);
        string worldIdentity = ReadTypedObjectEvidence(handle, world, 0, moduleStart, moduleEnd, objectTable, objectCount, 0x40, out worldBody);
        if (instanceBody == null || worldBody == null) return "{\"Status\":\"native_context_owners_unproven\"}";
        ulong context = BitConverter.ToUInt64(instanceBody, 0x30), driver = BitConverter.ToUInt64(worldBody, 0x38);
        byte[] flag = new byte[1], repeat = new byte[1];
        if (context != 0 && (context < 0x10000 || !TryRead(handle, context + 0x23c, flag, 1, out read) || read != 1))
            return "{\"Status\":\"native_context_flag_unreadable\"}";
        byte[] driverBody;
        string driverIdentity = driver == 0 ? "null" : ReadTypedObjectEvidence(handle, driver, 0, moduleStart, moduleEnd, objectTable, objectCount, 0x28, out driverBody);
        byte[] afterInstance, afterWorld;
        string afterInstanceIdentity = ReadTypedObjectEvidence(handle, gameInstance, 0xe425508, moduleStart, moduleEnd, objectTable, objectCount, 0x38, out afterInstance);
        string afterWorldIdentity = ReadTypedObjectEvidence(handle, world, 0, moduleStart, moduleEnd, objectTable, objectCount, 0x40, out afterWorld);
        if (afterInstance == null || afterWorld == null || instanceIdentity != afterInstanceIdentity || worldIdentity != afterWorldIdentity ||
            BitConverter.ToUInt64(afterInstance, 0x30) != context || BitConverter.ToUInt64(afterWorld, 0x38) != driver ||
            (context != 0 && (!TryRead(handle, context + 0x23c, repeat, 1, out read) || read != 1 || flag[0] != repeat[0])))
            return "{\"Status\":\"native_context_links_or_flag_changed\"}";
        return "{\"Status\":\"native_context_raw_snapshot\",\"GameInstanceIdentity\":" + instanceIdentity +
            ",\"WorldIdentity\":" + worldIdentity + ",\"ContextPointer\":\"" + Hex(context) +
            "\",\"ContextByte23C\":" + (context == 0 ? "null" : flag[0].ToString()) +
            ",\"WorldNetDriver38\":\"" + Hex(driver) + "\",\"DriverIdentity\":" + driverIdentity +
            ",\"NativeGuardExecutionAccepted\":false,\"AtomicSnapshot\":false}";
    }

    private static string BuildAdmittedUserRecordEvidence(IntPtr handle, ulong controller, byte[] controllerBody,
        ulong gameInstance, ulong manager, byte[] managerBody, string managerIdentity, ulong moduleStart, ulong moduleEnd, ulong objectTable, int objectCount)
    {
        // 6A50990 returns slot(index * 548) + 10. Conservative subset:
        // require NumFreeIndices==0, so every slot below ArrayNum is allocated.
        // Do not inspect arbitrary freed slots or infer native callback execution.
        string expected = ReadControllerAssociation(handle, controller, controllerBody);
        if (!expected.Contains("\"Status\":\"same_run_identifier_digest\""))
            return "{\"Status\":\"controller_key_unproven\"}";
        byte[] header = new ArraySegment<byte>(managerBody, 0x30, 0x50).ToArray();
        ulong data = BitConverter.ToUInt64(header, 0);
        int count = BitConverter.ToInt32(header, 8), capacity = BitConverter.ToInt32(header, 12);
        int free = BitConverter.ToInt32(header, 0x34);
        if (count < 0 || count > 32 || capacity < count || capacity > 4096 || free != 0 || (count > 0 && data < 0x10000))
            return "{\"Status\":\"map_layout_or_bound_unproven\",\"Slots\":" + count + ",\"FreeSlots\":" + free + "}";
        int read, matches = 0, unprovenKeys = 0, matchIndex = -1;
        var slots = new List<byte[]>(); var keys = new List<string>();
        for (int i = 0; i < count; i++)
        {
            byte[] slot = new byte[0x548];
            if (!TryRead(handle, data + (ulong)i * 0x548, slot, slot.Length, out read) || read != slot.Length)
                return "{\"Status\":\"map_slot_unreadable\"}";
            string key = ReadNativeIdentifierAssociation(handle, data + (ulong)i * 0x548, slot, 0, "map_key");
            slots.Add(slot); keys.Add(key);
            if (!key.Contains("\"Status\":\"same_run_identifier_digest\"")) unprovenKeys++;
            // Successful identifier JSON is source-independent. Exact byte match is
            // sufficient; differing case is unknown, not native key non-membership.
            if (key == expected) { matches++; matchIndex = i; }
        }
        string fields = "", payload0 = null, payload10 = null;
        if (matches == 1)
        {
            byte[] slot = slots[matchIndex]; ulong address = data + (ulong)matchIndex * 0x548;
            fields = ",\"MatchedSlot\":" + matchIndex;
            foreach (int offset in new int[] { 0x178, 0x181, 0x183, 0x184, 0x186, 0x358, 0x370, 0x371 })
                fields += ",\"RecordByte" + offset.ToString("X") + "\":" + slot[0x10 + offset];
            payload0 = ReadNativeIdentifierAssociation(handle, address, slot, 0x48, "payload0");
            payload10 = ReadNativeIdentifierAssociation(handle, address, slot, 0x58, "payload10");
            fields += ",\"PayloadString0\":" + payload0 + ",\"PayloadString10\":" + payload10;
        }
        // Recheck each entire slot, key contents, controller key and typed manager
        // identity/map header/link. Sequential consistency checks are not atomicity.
        for (int i = 0; i < count; i++)
        {
            byte[] repeat = new byte[0x548]; ulong address = data + (ulong)i * 0x548;
            if (!TryRead(handle, address, repeat, repeat.Length, out read) || read != repeat.Length ||
                HexBytes(repeat) != HexBytes(slots[i]) ||
                ReadNativeIdentifierAssociation(handle, address, repeat, 0, "map_key") != keys[i] ||
                (matches == 1 && i == matchIndex &&
                    (ReadNativeIdentifierAssociation(handle, address, repeat, 0x48, "payload0") != payload0 ||
                     ReadNativeIdentifierAssociation(handle, address, repeat, 0x58, "payload10") != payload10)))
                return "{\"Status\":\"map_slot_or_key_changed\"}";
        }
        byte[] after, pointer = new byte[8], controllerAfter = new byte[0xb50];
        string identity = ReadTypedObjectEvidence(handle, manager, 0xe427dc8, moduleStart, moduleEnd, objectTable, objectCount, 0x80, out after);
        if (after == null || identity != managerIdentity || HexBytes(new ArraySegment<byte>(after, 0, 0x28).ToArray()) != HexBytes(new ArraySegment<byte>(managerBody, 0, 0x28).ToArray()) ||
            HexBytes(new ArraySegment<byte>(after, 0x30, 0x50).ToArray()) != HexBytes(header) ||
            !TryRead(handle, gameInstance + 0x368, pointer, 8, out read) || read != 8 || BitConverter.ToUInt64(pointer, 0) != manager ||
            !TryRead(handle, controller, controllerAfter, controllerAfter.Length, out read) || read != controllerAfter.Length ||
            HexBytes(new ArraySegment<byte>(controllerAfter, 0, 0x28).ToArray()) != HexBytes(new ArraySegment<byte>(controllerBody, 0, 0x28).ToArray()) ||
            ReadControllerAssociation(handle, controller, controllerAfter) != expected)
            return "{\"Status\":\"manager_or_controller_changed\"}";
        return "{\"Status\":\"" + (matches == 1 ? (unprovenKeys == 0 ? "unique_exact_key_snapshot" : "matched_exact_key_with_unproven_entries") : matches > 1 ? "ambiguous_exact_keys" : "no_exact_key_match_native_membership_unknown") +
            "\",\"Slots\":" + count + ",\"ExactMatches\":" + matches + ",\"UnprovenKeys\":" + unprovenKeys + fields +
            ",\"CallbackExecutionProven\":false,\"SelectedUserRecordAccepted\":false}";
    }

    private static string BuildGameStatePawnAssociationEvidence(IntPtr handle, ulong controller, ulong world,
        byte[] controllerBody, ulong gameState, ulong moduleStart, ulong moduleEnd, ulong objectTable, int objectCount)
    {
        // Native63DAD40: sparse slots20, FString key0, FWeakObjectPtr value10.
        // Require free0 instead of guessing allocation bits. No native lookup call.
        byte[] body; int read;
        string identity = ReadTypedObjectEvidence(handle, gameState, 0xe4265a0, moduleStart, moduleEnd, objectTable, objectCount, 0x4c8, out body);
        if (body == null) return "{\"Status\":\"typed_game_state_unproven\"}";
        byte[] header = new ArraySegment<byte>(body, 0x478, 0x50).ToArray();
        ulong data = BitConverter.ToUInt64(header, 0);
        int count = BitConverter.ToInt32(header, 8), capacity = BitConverter.ToInt32(header, 12), free = BitConverter.ToInt32(header, 0x34);
        if (count < 0 || count > 32 || capacity < count || capacity > 4096 || free != 0 || (count > 0 && data < 0x10000))
            return "{\"Status\":\"pawn_map_layout_or_bound_unproven\",\"Slots\":" + count + ",\"FreeSlots\":" + free + "}";
        string af8 = ReadControllerAssociation(handle, controller, controllerBody);
        string b08 = ReadNativeIdentifierAssociation(handle, controller, controllerBody, 0xb08, "controller_b08");
        var slots = new List<byte[]>(); var keys = new List<string>(); var entries = new List<string>();
        int unproven = 0, af8Matches = 0, b08Matches = 0;
        for (int i = 0; i < count; i++)
        {
            ulong address = data + (ulong)i * 0x20; byte[] slot = new byte[0x20];
            if (!TryRead(handle, address, slot, slot.Length, out read) || read != slot.Length)
                return "{\"Status\":\"pawn_map_slot_unreadable\"}";
            string key = ReadNativeIdentifierAssociation(handle, address, slot, 0, "game_state_key");
            bool proven = key.Contains("\"Status\":\"same_run_identifier_digest\"");
            bool matchAf8 = proven && key == af8, matchB08 = proven && key == b08;
            if (!proven) unproven++;
            if (matchAf8) af8Matches++; if (matchB08) b08Matches++;
            slots.Add(slot); keys.Add(key);
            if (!matchAf8 && !matchB08) continue;
            int index = BitConverter.ToInt32(slot, 0x10), serial = BitConverter.ToInt32(slot, 0x14);
            string weakStatus = "weak_index_or_serial_unproven", pawnIdentity = "null", samePawn = "null";
            byte[] pointer = new byte[8], item = new byte[24], itemAfter = new byte[24];
            if (index >= 0 && index < objectCount && serial > 0 &&
                TryRead(handle, objectTable + (ulong)(index >> 16) * 8, pointer, 8, out read) && read == 8)
            {
                ulong chunk = BitConverter.ToUInt64(pointer, 0), itemAddress = chunk + (ulong)(index & 0xffff) * 24;
                if (chunk >= 0x10000 && TryRead(handle, itemAddress, item, 24, out read) && read == 24 &&
                    BitConverter.ToInt32(item, 0x10) == serial && (BitConverter.ToUInt32(item, 4) & 0x10200000U) == 0)
                {
                    ulong pawn = BitConverter.ToUInt64(item, 8); byte[] pawnBody;
                    pawnIdentity = ReadTypedObjectEvidence(handle, pawn, 0xe4214a0, moduleStart, moduleEnd, objectTable, objectCount, 0x28, out pawnBody);
                    if (pawnBody != null && BitConverter.ToInt32(pawnBody, 0xc) == index &&
                        TryRead(handle, itemAddress, itemAfter, 24, out read) && read == 24 && HexBytes(itemAfter) == HexBytes(item) &&
                        TryRead(handle, objectTable + (ulong)(index >> 16) * 8, pointer, 8, out read) && read == 8 && BitConverter.ToUInt64(pointer, 0) == chunk)
                    {
                        weakStatus = "typed_weak_pawn_snapshot";
                        samePawn = pawn == BitConverter.ToUInt64(controllerBody, 0x2e8) ? "true" : "false";
                    }
                    else weakStatus = "weak_pawn_identity_or_reread_unproven";
                }
            }
            entries.Add("{\"Slot\":" + i + ",\"MatchesAF8\":" + (matchAf8 ? "true" : "false") +
                ",\"MatchesB08\":" + (matchB08 ? "true" : "false") + ",\"WeakStatus\":\"" + weakStatus +
                "\",\"WeakIndex\":" + index + ",\"WeakSerial\":" + serial + ",\"PawnIdentity\":" + pawnIdentity +
                ",\"SameAsControllerPawn\":" + samePawn + "}");
        }
        for (int i = 0; i < count; i++)
        {
            byte[] after = new byte[0x20]; ulong address = data + (ulong)i * 0x20;
            if (!TryRead(handle, address, after, after.Length, out read) || read != after.Length || HexBytes(after) != HexBytes(slots[i]) ||
                ReadNativeIdentifierAssociation(handle, address, after, 0, "game_state_key") != keys[i])
                return "{\"Status\":\"pawn_map_or_keys_changed\"}";
        }
        byte[] finalBody, controllerAfter = new byte[0xb50], link = new byte[8];
        string finalIdentity = ReadTypedObjectEvidence(handle, gameState, 0xe4265a0, moduleStart, moduleEnd, objectTable, objectCount, 0x4c8, out finalBody);
        if (finalBody == null || identity != finalIdentity || finalBody[0x378] != body[0x378] ||
            HexBytes(new ArraySegment<byte>(finalBody, 0x478, 0x50).ToArray()) != HexBytes(header) ||
            !TryRead(handle, world + 0x1b0, link, 8, out read) || read != 8 || BitConverter.ToUInt64(link, 0) != gameState ||
            !TryRead(handle, controller, controllerAfter, controllerAfter.Length, out read) || read != controllerAfter.Length ||
            HexBytes(new ArraySegment<byte>(controllerAfter, 0, 0x28).ToArray()) != HexBytes(new ArraySegment<byte>(controllerBody, 0, 0x28).ToArray()) ||
            BitConverter.ToUInt64(controllerAfter, 0x2e8) != BitConverter.ToUInt64(controllerBody, 0x2e8) ||
            ReadControllerAssociation(handle, controller, controllerAfter) != af8 ||
            ReadNativeIdentifierAssociation(handle, controller, controllerAfter, 0xb08, "controller_b08") != b08)
            return "{\"Status\":\"pawn_association_links_or_state_changed\"}";
        return "{\"Status\":\"sequential_game_state_pawn_map_snapshot\",\"GameStateIdentity\":" + identity +
            ",\"WorldStateByte378\":" + body[0x378] + ",\"Slots\":" + count + ",\"UnprovenKeys\":" + unproven +
            ",\"AF8ExactMatches\":" + af8Matches + ",\"B08ExactMatches\":" + b08Matches + ",\"MatchedEntries\":[" + string.Join(",", entries) +
            "],\"NativeKeyAbsenceProven\":false,\"AtomicSnapshot\":false,\"MovementAccepted\":false}";
    }

    private static string ReadNativeFloorStartFilterEvidence(IntPtr handle, ulong floor, ulong moduleStart,
        ulong moduleEnd, ulong objectTable, int objectCount)
    {
        // DeathSwarmBase size838; interface offset508, native table slot30.
        byte[] body, pointer = new byte[8]; int read;
        string identity = ReadTypedObjectEvidence(handle, floor, 0xe434000, moduleStart, moduleEnd, objectTable, objectCount, 0x510, out body);
        if (body == null) return "{\"Status\":\"typed_death_swarm_floor_unproven\",\"Identity\":" + identity + "}";
        ulong table = BitConverter.ToUInt64(body, 0x508), target = 0;
        if (table < moduleStart || table + 0x38 > moduleEnd ||
            !TryRead(handle, table + 0x30, pointer, 8, out read) || read != 8)
            return "{\"Status\":\"floor_interface_target_unreadable\"}";
        target = BitConverter.ToUInt64(pointer, 0); byte[] after;
        string repeatIdentity = ReadTypedObjectEvidence(handle, floor, 0xe434000, moduleStart, moduleEnd, objectTable, objectCount, 0x510, out after);
        if (after == null || repeatIdentity != identity || BitConverter.ToUInt64(after, 0x508) != table ||
            !TryRead(handle, table + 0x30, pointer, 8, out read) || read != 8 || BitConverter.ToUInt64(pointer, 0) != target)
            return "{\"Status\":\"floor_interface_identity_or_target_changed\"}";
        return "{\"Status\":\"native_floor_interface_target_snapshot\",\"Identity\":" + identity +
            ",\"InterfaceOffset\":1288,\"Slot30Rva\":\"" + (target >= moduleStart && target < moduleEnd ? Hex(target - moduleStart) : "unknown") +
            "\",\"MatchesNativeFilterOnlyImplementation\":" + (target == moduleStart + 0x6542100 ? "true" : "false") +
            ",\"NativeProviderInvoked\":false,\"AtomicSnapshot\":false}";
    }

    private static string ReadNativeStartCacheEvidence(IntPtr handle, ulong mode, byte[] modeBody, ulong controller,
        byte[] controllerBody, ulong moduleStart, ulong moduleEnd, ulong objectTable, int objectCount)
    {
        string expected = ReadNativeIdentifierAssociation(handle, controller, controllerBody, 0xb08, "controller_b08");
        if (!expected.Contains("\"Status\":\"same_run_identifier_digest\"")) return "{\"Status\":\"cache_controller_key_unproven\"}";
        byte[] header = new ArraySegment<byte>(modeBody, 0x4b0, 0x50).ToArray();
        ulong data = BitConverter.ToUInt64(header, 0);
        int count = BitConverter.ToInt32(header, 8), capacity = BitConverter.ToInt32(header, 12), free = BitConverter.ToInt32(header, 0x34), read;
        if (count < 0 || count > 32 || capacity < count || capacity > 4096 || free != 0 || (count > 0 && data < 0x10000))
            return "{\"Status\":\"start_cache_layout_or_bound_unproven\",\"Slots\":" + count + ",\"FreeSlots\":" + free + "}";
        var slots = new List<byte[]>(); var keys = new List<string>(); var matches = new List<string>(); int unproven = 0;
        for (int i = 0; i < count; i++)
        {
            ulong address = data + (ulong)i * 0x20; byte[] slot = new byte[0x20];
            if (!TryRead(handle, address, slot, slot.Length, out read) || read != slot.Length) return "{\"Status\":\"start_cache_slot_unreadable\"}";
            string key = ReadNativeIdentifierAssociation(handle, address, slot, 0, "start_cache_key");
            slots.Add(slot); keys.Add(key);
            if (!key.Contains("\"Status\":\"same_run_identifier_digest\"")) unproven++;
            if (key != expected) continue;
            ulong start = BitConverter.ToUInt64(slot, 0x10); byte[] startBody;
            string startIdentity = ReadTypedObjectEvidence(handle, start, 0xe42c758, moduleStart, moduleEnd, objectTable, objectCount, 0x28, out startBody);
            matches.Add("{\"Slot\":" + i + ",\"PointerIsNull\":" + (start == 0 ? "true" : "false") + ",\"StartIdentity\":" + startIdentity + "}");
        }
        for (int i = 0; i < count; i++)
        {
            ulong address = data + (ulong)i * 0x20; byte[] repeat = new byte[0x20];
            if (!TryRead(handle, address, repeat, repeat.Length, out read) || read != repeat.Length || HexBytes(repeat) != HexBytes(slots[i]) ||
                ReadNativeIdentifierAssociation(handle, address, repeat, 0, "start_cache_key") != keys[i]) return "{\"Status\":\"start_cache_slots_or_keys_changed\"}";
        }
        byte[] headerAfter = new byte[0x50], controllerAfter = new byte[0xb50];
        if (!TryRead(handle, mode + 0x4b0, headerAfter, headerAfter.Length, out read) || read != headerAfter.Length || HexBytes(headerAfter) != HexBytes(header) ||
            !TryRead(handle, controller, controllerAfter, controllerAfter.Length, out read) || read != controllerAfter.Length ||
            HexBytes(new ArraySegment<byte>(controllerAfter, 0, 0x28).ToArray()) != HexBytes(new ArraySegment<byte>(controllerBody, 0, 0x28).ToArray()) ||
            ReadNativeIdentifierAssociation(handle, controller, controllerAfter, 0xb08, "controller_b08") != expected)
            return "{\"Status\":\"start_cache_header_or_controller_changed\"}";
        return "{\"Status\":\"sequential_native_start_cache_snapshot\",\"Slots\":" + count + ",\"UnprovenKeys\":" + unproven +
            ",\"ExactMatches\":" + matches.Count + ",\"MatchedEntries\":[" + string.Join(",", matches) + "],\"NativeLookupInvoked\":false,\"NativeAbsenceProven\":false}";
    }

    private static string ReadTutorialStartOverride354(IntPtr handle, ulong mode, ulong table,
        ulong moduleStart, ulong moduleEnd, ulong objectTable, int objectCount)
    {
        byte[] slot = new byte[8]; int read;
        if (table < moduleStart || table + 0x950 > moduleEnd ||
            !TryRead(handle, table + 0x948, slot, 8, out read) || read != 8)
            return "{\"Version\":354,\"Status\":\"provider_slot_unknown\"}";
        if (BitConverter.ToUInt64(slot, 0) != moduleStart + 0x66a6dc0)
            return "{\"Version\":354,\"Status\":\"not_exact_tutorial_provider\"}";
        // Only this exact native override establishes the derived offsets.
        // The complete body is bounded in353; no game function is invoked.
        byte[] code = new byte[13], checkpoint = new byte[4], respawn = new byte[8];
        if (!TryRead(handle, moduleStart + 0x66a6dc0, code, code.Length, out read) || read != code.Length ||
            HexBytes(code) != "83b9b8060000ff4c8bd24c8bc9" ||
            !TryRead(handle, mode + 0x6b8, checkpoint, 4, out read) || read != 4 ||
            !TryRead(handle, mode + 0x6d0, respawn, 8, out read) || read != 8)
            return "{\"Version\":354,\"Status\":\"provider_code_or_fields_unknown\"}";
        ulong start = BitConverter.ToUInt64(respawn, 0); byte[] candidateBody;
        string candidate = start == 0 ? "null" : ReadTypedObjectEvidence(handle, start, 0, moduleStart, moduleEnd,
            objectTable, objectCount, 0x28, out candidateBody);
        byte[] checkpointAfter = new byte[4], respawnAfter = new byte[8], slotAfter = new byte[8];
        if (!TryRead(handle, mode + 0x6b8, checkpointAfter, 4, out read) || read != 4 ||
            !TryRead(handle, mode + 0x6d0, respawnAfter, 8, out read) || read != 8 ||
            !TryRead(handle, table + 0x948, slotAfter, 8, out read) || read != 8 ||
            HexBytes(checkpointAfter) != HexBytes(checkpoint) || HexBytes(respawnAfter) != HexBytes(respawn) ||
            HexBytes(slotAfter) != HexBytes(slot))
            return "{\"Version\":354,\"Status\":\"provider_fields_changed\"}";
        return "{\"Version\":354,\"Status\":\"stable_sequential_tutorial_start_fields\",\"CheckpointIndexRaw\":" +
            BitConverter.ToInt32(checkpoint, 0) + ",\"RespawnStartPointer\":\"0x" + start.ToString("X") +
            "\",\"RespawnStartIdentity\":" + candidate +
            ",\"NativeObjectFlagsGateAccepted\":false,\"ProviderInvoked\":false,\"ActualReturnAccepted\":false}";
    }

    private static string BuildNativeSpawnResourceEvidence(IntPtr handle, ulong world, ulong gameState, ulong controller, byte[] controllerBody,
        ulong moduleStart, ulong moduleEnd, ulong objectTable, int objectCount)
    {
        // Native6697370 casts GameMode through61AD540/E426DA0. Provider968
        // copies4A0 and passes candidates through GameState370 FloorRuleInterface.
        byte[] pointer = new byte[8]; int read;
        if (!TryRead(handle, world + 0x1a8, pointer, 8, out read) || read != 8)
            return "{\"Status\":\"spawn_game_mode_link_unreadable\"}";
        ulong mode = BitConverter.ToUInt64(pointer, 0); byte[] body, gs;
        string identity = ReadTypedObjectEvidence(handle, mode, 0xe426da0, moduleStart, moduleEnd, objectTable, objectCount, 0x520, out body);
        string gsIdentity = ReadTypedObjectEvidence(handle, gameState, 0xe4265a0, moduleStart, moduleEnd, objectTable, objectCount, 0x390, out gs);
        if (body == null || gs == null) return "{\"Status\":\"typed_spawn_owners_unproven\",\"GameModeIdentity\":" + identity + ",\"GameStateIdentity\":" + gsIdentity + "}";
        // Canonical base size is520. Only the confirmed derived provider6666C50
        // establishes the600 link; do not interpret bytes beyond a base object.
        ulong table = BitConverter.ToUInt64(body, 0), linkedGs;
        if (table < moduleStart || table + 0x970 > moduleEnd ||
            !TryRead(handle, table + 0x968, pointer, 8, out read) || read != 8 ||
            BitConverter.ToUInt64(pointer, 0) != moduleStart + 0x6666c50 ||
            !TryRead(handle, mode + 0x600, pointer, 8, out read) || read != 8)
            return "{\"Status\":\"derived_spawn_provider_or_link_unproven\"}";
        linkedGs = BitConverter.ToUInt64(pointer, 0);
        ulong data = BitConverter.ToUInt64(body, 0x4a0), floor = BitConverter.ToUInt64(gs, 0x370);
        int count = BitConverter.ToInt32(body, 0x4a8), capacity = BitConverter.ToInt32(body, 0x4ac);
        if (count < 0 || count > 128 || capacity < count || capacity > 4096 || (count > 0 && data < 0x10000))
            return "{\"Status\":\"native_start_array_bound_unproven\",\"Count\":" + count + "}";
        byte[] array = new byte[count * 8];
        if (array.Length > 0 && (!TryRead(handle, data, array, array.Length, out read) || read != array.Length))
            return "{\"Status\":\"native_start_array_unreadable\"}";
        byte[] floorBody;
        string floorIdentity = ReadTypedObjectEvidence(handle, floor, 0, moduleStart, moduleEnd, objectTable, objectCount, 0x28, out floorBody);
        string floorFilter = ReadNativeFloorStartFilterEvidence(handle, floor, moduleStart, moduleEnd, objectTable, objectCount);
        string startCache = ReadNativeStartCacheEvidence(handle, mode, body, controller, controllerBody, moduleStart, moduleEnd, objectTable, objectCount);
        string tutorialStart = ReadTutorialStartOverride354(handle, mode, table, moduleStart, moduleEnd, objectTable, objectCount);
        var candidates = new List<string>();
        for (int i = 0; i < Math.Min(count, 16); i++)
        {
            byte[] candidateBody;
            candidates.Add(ReadTypedObjectEvidence(handle, BitConverter.ToUInt64(array, i * 8), 0, moduleStart, moduleEnd, objectTable, objectCount, 0x28, out candidateBody));
        }
        byte[] after, gsAfter, arrayAfter = new byte[array.Length];
        string identityAfter = ReadTypedObjectEvidence(handle, mode, 0xe426da0, moduleStart, moduleEnd, objectTable, objectCount, 0x520, out after);
        string gsIdentityAfter = ReadTypedObjectEvidence(handle, gameState, 0xe4265a0, moduleStart, moduleEnd, objectTable, objectCount, 0x390, out gsAfter);
        if (after == null || gsAfter == null || identityAfter != identity || gsIdentityAfter != gsIdentity || BitConverter.ToUInt64(after, 0) != table ||
            HexBytes(new ArraySegment<byte>(after, 0x4a0, 16).ToArray()) != HexBytes(new ArraySegment<byte>(body, 0x4a0, 16).ToArray()) ||
            BitConverter.ToUInt64(gsAfter, 0x370) != floor ||
            !TryRead(handle, table + 0x968, pointer, 8, out read) || read != 8 || BitConverter.ToUInt64(pointer, 0) != moduleStart + 0x6666c50 ||
            !TryRead(handle, mode + 0x600, pointer, 8, out read) || read != 8 || BitConverter.ToUInt64(pointer, 0) != linkedGs ||
            !TryRead(handle, world + 0x1a8, pointer, 8, out read) || read != 8 || BitConverter.ToUInt64(pointer, 0) != mode ||
            !TryRead(handle, world + 0x1b0, pointer, 8, out read) || read != 8 || BitConverter.ToUInt64(pointer, 0) != gameState ||
            (array.Length > 0 && (!TryRead(handle, data, arrayAfter, arrayAfter.Length, out read) || read != arrayAfter.Length || HexBytes(arrayAfter) != HexBytes(array))))
            return "{\"Status\":\"native_spawn_resource_links_or_array_changed\"}";
        return "{\"Status\":\"sequential_native_spawn_resource_snapshot\",\"GameModeIdentity\":" + identity +
            ",\"GameMode600EqualsWorldGameState\":" + (linkedGs == gameState ? "true" : "false") +
            ",\"NativeStartArrayCount\":" + count + ",\"CandidateIdentityPrefix\":[" + string.Join(",", candidates) +
            "],\"CandidateIdentityPrefixTruncated\":" + (count > 16 ? "true" : "false") + ",\"FloorObjectIdentity\":" + floorIdentity +
            ",\"FloorStartFilterEvidence\":" + floorFilter + ",\"StartCacheEvidence\":" + startCache +
            ",\"TutorialStartOverride354\":" + tutorialStart +
            ",\"FloorInterfaceAccepted\":false,\"NativeProviderInvoked\":false,\"ValidStartSpotAccepted\":false,\"AtomicSnapshot\":false}";
    }

    private static string BuildTypedReadinessEvidence(IntPtr handle, ulong controller, ulong world, ulong gameInstance,
        ulong moduleStart, ulong moduleEnd, ulong objectTable, int objectCount)
    {
        int read; byte[] pointer = new byte[8], controllerBody = new byte[0xb50];
        if (!TryRead(handle, controller, controllerBody, controllerBody.Length, out read) || read != controllerBody.Length ||
            !TryRead(handle, world + 0x1b0, pointer, 8, out read) || read != 8)
            return "{\"Status\":\"readiness_links_unreadable\"}";
        ulong gameState = BitConverter.ToUInt64(pointer, 0), playerState = BitConverter.ToUInt64(controllerBody, 0x2b0);
        byte[] gs, ps;
        string gsEvidence = ReadTypedObjectEvidence(handle, gameState, 0xe4265a0, moduleStart, moduleEnd, objectTable, objectCount, 0x390, out gs);
        string psEvidence = ReadTypedObjectEvidence(handle, playerState, 0xe42cde8, moduleStart, moduleEnd, objectTable, objectCount, 0x380, out ps);
        ulong virtualTarget = 0;
        if (gs != null && TryRead(handle, BitConverter.ToUInt64(gs, 0) + 0x7d0, pointer, 8, out read) && read == 8) virtualTarget = BitConverter.ToUInt64(pointer, 0);
        string timer = "unknown", managerMetadata = "null", sessionMetadata = "null";
        if (TryRead(handle, gameInstance + 0x240, pointer, 8, out read) && read == 8) timer = Hex(BitConverter.ToUInt64(pointer, 0));
        if (TryRead(handle, gameInstance + 0x368, pointer, 8, out read) && read == 8)
        {
            ulong manager = BitConverter.ToUInt64(pointer, 0); byte[] managerBody;
            string identity = ReadTypedObjectEvidence(handle, manager, 0xe427dc8, moduleStart, moduleEnd, objectTable, objectCount, 0x80, out managerBody);
            managerMetadata = "{\"Identity\":" + identity + ",\"UserMapHeaderHex\":" +
                (managerBody == null ? "null" : "\"" + HexBytes(new ArraySegment<byte>(managerBody, 0x30, 0x50).ToArray()) + "\"") +
                ",\"AdmittedRecordEvidence\":" + (managerBody == null ? "{\"Status\":\"typed_manager_unproven\"}" :
                    BuildAdmittedUserRecordEvidence(handle, controller, controllerBody, gameInstance, manager, managerBody, identity, moduleStart, moduleEnd, objectTable, objectCount)) +
                ",\"SelectedUserRecordAccepted\":false}";
        }
        // Native6A5AED0 uses World+1A8 -> GameMode+300, checked against
        // DCIngameGameSession getter61AE9A0/globalE426D40. No user key read.
        if (TryRead(handle, world + 0x1a8, pointer, 8, out read) && read == 8)
        {
            ulong gameMode = BitConverter.ToUInt64(pointer, 0); byte[] modeBody;
            string modeIdentity = ReadTypedObjectEvidence(handle, gameMode, 0, moduleStart, moduleEnd, objectTable, objectCount, 0x308, out modeBody);
            if (modeBody != null)
            {
                ulong session = BitConverter.ToUInt64(modeBody, 0x300); byte[] sessionBody;
                string sessionIdentity = ReadTypedObjectEvidence(handle, session, 0xe426d40, moduleStart, moduleEnd, objectTable, objectCount, 0x3c8, out sessionBody);
                ulong table = BitConverter.ToUInt64(modeBody, 0), target = 0;
                if (table >= moduleStart && table + 0x870 <= moduleEnd && TryRead(handle, table + 0x868, pointer, 8, out read) && read == 8)
                    target = BitConverter.ToUInt64(pointer, 0);
                sessionMetadata = "{\"GameModeIdentity\":" + modeIdentity + ",\"GameModeSlot868Rva\":\"" +
                    (target >= moduleStart && target < moduleEnd ? Hex(target - moduleStart) : "unknown") +
                    "\",\"GameModeVirtualTargets\":" + ReadVirtualTargetsEvidence(handle, table, new int[] { 0x860, 0x868, 0x8e0, 0x948, 0x968, 0x990 }, moduleStart, moduleEnd) +
                    ",\"SessionIdentity\":" + sessionIdentity + ",\"PlayerDataMapHeaderHex\":" +
                    (sessionBody == null ? "null" : "\"" + HexBytes(new ArraySegment<byte>(sessionBody, 0x378, 0x50).ToArray()) + "\"") +
                    ",\"SelectedSessionRecordAccepted\":false}";
            }
            else sessionMetadata = "{\"GameModeIdentity\":" + modeIdentity + "}";
        }
        ulong observedPawn = BitConverter.ToUInt64(controllerBody, 0x2e8);
        string pawnAccountEvidence = BuildPawnAccountInitializationEvidence(handle, observedPawn, moduleStart, moduleEnd, objectTable, objectCount);
        byte[] after = new byte[8];
        if (!TryRead(handle, world + 0x1b0, after, 8, out read) || read != 8 || BitConverter.ToUInt64(after, 0) != gameState ||
            !TryRead(handle, controller + 0x2b0, after, 8, out read) || read != 8 || BitConverter.ToUInt64(after, 0) != playerState ||
            !TryRead(handle, controller + 0x2e8, after, 8, out read) || read != 8 || BitConverter.ToUInt64(after, 0) != observedPawn)
            return "{\"Status\":\"readiness_links_changed\"}";
        return "{\"Status\":\"partial_native_readiness_snapshot\",\"GameState\":" + gsEvidence + ",\"PlayerState\":" + psEvidence +
            ",\"GameStateByte378\":" + (gs == null ? "null" : gs[0x378].ToString()) +
            ",\"GameStateByte379\":" + (gs == null ? "null" : gs[0x379].ToString()) +
            ",\"PlayerStateByte378\":" + (ps == null ? "null" : ps[0x378].ToString()) +
            ",\"PlayerStateByte360\":" + (ps == null ? "null" : ps[0x360].ToString()) +
            ",\"GameStateVirtual7D0TargetRva\":\"" + (virtualTarget >= moduleStart && virtualTarget < moduleEnd ? Hex(virtualTarget - moduleStart) : "unknown") +
            "\",\"ControllerStateNameRaw\":\"" + Hex(BitConverter.ToUInt64(controllerBody, 0xb48)) +
            "\",\"ControllerB08ContainerCount\":" + BitConverter.ToInt32(controllerBody, 0xb10) +
            ",\"ControllerAssociation\":" + ReadControllerAssociation(handle, controller, controllerBody) +
            ",\"ControllerB08Association\":" + ReadNativeIdentifierAssociation(handle, controller, controllerBody, 0xb08, "controller_b08") +
            ",\"BufferRemovalTimerHandle\":\"" + timer + "\",\"IngameUserManager\":" + managerMetadata +
            ",\"GameSessionEvidence\":" + sessionMetadata + ",\"PawnAccountInitializationEvidence\":" + pawnAccountEvidence +
            ",\"GameStatePawnAssociationEvidence\":" + BuildGameStatePawnAssociationEvidence(handle, controller, world, controllerBody, gameState, moduleStart, moduleEnd, objectTable, objectCount) +
            ",\"NativeSpawnResourceEvidence\":" + BuildNativeSpawnResourceEvidence(handle, world, gameState, controller, controllerBody, moduleStart, moduleEnd, objectTable, objectCount) +
            ",\"NativeContextEvidence\":" + BuildNativeContextEvidence(handle, gameInstance, world, moduleStart, moduleEnd, objectTable, objectCount) +
            ",\"OverallReadinessAccepted\":false}";
    }

    public static string ObserveLoadingGate(int processId, long moduleBase, int moduleSize, ulong controller)
    {
        if (moduleBase <= 0 || moduleSize <= 0) throw new ArgumentOutOfRangeException("moduleBase");
        IntPtr handle = OpenProcess(0x1010, false, processId);
        if (handle == IntPtr.Zero) throw new System.ComponentModel.Win32Exception(Marshal.GetLastWin32Error());
        try
        {
            ulong start = (ulong)moduleBase;
            ulong table = ReadUInt64(handle, start + 0xe230000);
            byte[] countBytes = new byte[4]; int read;
            if (!TryRead(handle, start + 0xe230008, countBytes, 4, out read) || read != 4)
                return "{\"Status\":\"object_count_unreadable\"}";
            int count = BitConverter.ToInt32(countBytes, 0);
            if (table < 0x10000 || count < 0 || count > 5000000) return "{\"Status\":\"object_table_bounds_invalid\"}";
            return BuildLoadingScreenGateEvidence(handle, controller, start, start + (ulong)moduleSize, table, count);
        }
        finally { CloseHandle(handle); }
    }

    public static string ObserveHostReadinessCandidates(int processId, long moduleBase, int moduleSize)
    {
        // Read the confirmed native FUObjectItem layout directly (+8 object,
        // +10 serial,24-byte stride). No heuristic chunk prefix scoring.
        if (moduleBase <= 0 || moduleSize <= 0) throw new ArgumentOutOfRangeException("moduleBase");
        IntPtr handle = OpenProcess(0x1010, false, processId);
        if (handle == IntPtr.Zero) throw new System.ComponentModel.Win32Exception(Marshal.GetLastWin32Error());
        try
        {
            ulong start = (ulong)moduleBase, end = start + (ulong)moduleSize;
            ulong table = ReadUInt64(handle, start + 0xe230000);
            byte[] countBytes = new byte[4]; int read;
            if (!TryRead(handle, start + 0xe230008, countBytes, 4, out read) || read != 4)
                return "{\"Status\":\"object_count_unreadable\"}";
            int count = BitConverter.ToInt32(countBytes, 0);
            if (table < 0x10000 || count < 0 || count > 2000000)
                return "{\"Status\":\"object_table_bounds_invalid\"}";
            List<string> candidates = new List<string>();
            Dictionary<ulong, string> names = new Dictionary<ulong, string>();
            Stopwatch budget = Stopwatch.StartNew();
            int scanned = 0, headerReads = 0;
            string truncated = "none";
            // Prioritize high slots under the same read/time bounds. Slots
            // can be reused: this is a search heuristic, not creation order.
            // Truncation remains explicit; this never proves global absence.
            for (int first = ((count - 1) >> 16) * 65536; first >= 0 && candidates.Count < 16 && truncated == "none"; first -= 65536)
            {
                byte[] pointer = new byte[8];
                if (!TryRead(handle, table + (ulong)(first >> 16) * 8, pointer, 8, out read) || read != 8) continue;
                ulong chunk = BitConverter.ToUInt64(pointer, 0);
                int items = Math.Min(65536, count - first);
                byte[] block = new byte[items * 24];
                if (chunk < 0x10000 || !TryRead(handle, chunk, block, block.Length, out read) || read != block.Length) continue;
                for (int offset = block.Length - 24; offset >= 0 && candidates.Count < 16; offset -= 24)
                {
                    if (budget.ElapsedMilliseconds >= 8000 || headerReads >= 100000)
                    { truncated = budget.ElapsedMilliseconds >= 8000 ? "time_budget" : "header_read_budget"; break; }
                    scanned++;
                    if ((BitConverter.ToUInt32(block, offset + 4) & 0x10200000U) != 0 || BitConverter.ToInt32(block, offset + 0x10) <= 0) continue;
                    ulong address = BitConverter.ToUInt64(block, offset + 8);
                    if (address < 0x10000 || address >= start && address < end) continue;
                    byte[] header = new byte[0x28];
                    headerReads++;
                    if (!TryRead(handle, address, header, header.Length, out read) || read != header.Length ||
                        BitConverter.ToInt32(header, 0x0c) != first + offset / 24 ||
                        BitConverter.ToUInt64(header, 0) < start || BitConverter.ToUInt64(header, 0) >= end ||
                        (BitConverter.ToUInt32(header, 8) & 0x10U) != 0) continue;
                    ulong classPointer = BitConverter.ToUInt64(header, 0x10); string className;
                    if (!names.TryGetValue(classPointer, out className))
                    {
                        byte[] classHeader = new byte[0x28]; className = null;
                        if (TryRead(handle, classPointer, classHeader, classHeader.Length, out read) && read == classHeader.Length)
                            TryReadNativeFName(handle, start, BitConverter.ToUInt64(classHeader, 0x18), out className);
                        names[classPointer] = className;
                    }
                    if (className != "BP_DCPlayerController_C" && className != "DCPlayerController") continue;
                    byte[] body;
                    string identity = ReadTypedObjectEvidence(handle, address, 0, start, end, table, count, 0x430, out body);
                    if (body == null) continue;
                    ulong candidatePawn = BitConverter.ToUInt64(body, 0x2e8);
                    byte[] pawnBody;
                    string pawnIdentity = ReadTypedObjectEvidence(handle, candidatePawn, 0xe4214a0, start, end, table, count, 0x788, out pawnBody);
                    string attributes = pawnBody == null ? "{\"Status\":\"host_pawn_type_unproven\"}" :
                        BuildNativeAttributeSetEvidence(handle, candidatePawn, start, end, table, count);
                    string speedDependencies = pawnBody == null ? "{\"Status\":\"host_pawn_type_unproven\"}" :
                        BuildFinalSpeedDependencyEvidence(handle, candidatePawn, start, end, table, count);
                    string inputStates = pawnBody == null ? "{\"Status\":\"host_pawn_type_unproven\"}" :
                        BuildNativeInputStateEvidence(handle, candidatePawn, start, end, table, count, true);
                    string gate = BuildLoadingScreenGateEvidence(handle, address, start, end, table, count);
                    if (pawnBody != null)
                    {
                        byte[] afterPawn;
                        string afterPawnIdentity = ReadTypedObjectEvidence(handle, candidatePawn, 0xe4214a0, start, end, table, count, 0x788, out afterPawn);
                        if (afterPawn == null || pawnIdentity != afterPawnIdentity ||
                            BitConverter.ToUInt64(pawnBody, 0) != BitConverter.ToUInt64(afterPawn, 0)) continue;
                    }
                    byte[] afterBody;
                    string afterIdentity = ReadTypedObjectEvidence(handle, address, 0, start, end, table, count, 0x430, out afterBody);
                    if (afterBody == null || identity != afterIdentity ||
                        BitConverter.ToUInt64(afterBody, 0) != BitConverter.ToUInt64(body, 0) ||
                        BitConverter.ToUInt64(afterBody, 0x2e8) != candidatePawn) continue;
                    candidates.Add("{\"Identity\":" + identity + ",\"Controller\":\"" + Hex(address) +
                        "\",\"Pawn\":\"" + Hex(candidatePawn) +
                        "\",\"PawnIdentity\":" + pawnIdentity + ",\"NativeAttributeSetEvidence\":" + attributes +
                        ",\"NativeFinalSpeedDependencyEvidence\":" + speedDependencies + ",\"NativeInputStateEvidence\":" + inputStates +
                        ",\"Evidence\":" + gate + "}");
                }
            }
            if (candidates.Count >= 16) truncated = "candidate_limit";
            return "{\"Status\":\"owned_host_controller_candidates\",\"ProcessId\":" + processId +
                ",\"ScanOrder\":\"high_object_slots_first\"" +
                ",\"ObjectCount\":" + count + ",\"ScannedCount\":" + scanned + ",\"HeaderReads\":" + headerReads +
                ",\"ElapsedMs\":" + budget.ElapsedMilliseconds + ",\"TruncatedReason\":\"" + truncated +
                "\",\"Candidates\":[" + string.Join(",", candidates) +
                "],\"SelectedPlayerAccepted\":false,\"OverallReadinessAccepted\":false}";
        }
        finally { CloseHandle(handle); }
    }

    private static uint NativePointerHash(ulong key)
    {
        unchecked { key ^= key >> 33; key *= 0xff51afd7ed558ccdUL; key ^= key >> 33; key *= 0xc4ceb9fe1a85ec53UL; key ^= key >> 33; return (uint)key + (uint)(key >> 32) * 23U; }
    }

    private static uint NativeWidgetWeakHash(uint index, uint serial)
    {
        // Exact register arithmetic in native491F4C0, all operations wrap32.
        unchecked
        {
            uint a = index - serial; a ^= serial >> 13;
            uint b = serial - a, c = 0x9e3779b9U - a - serial; c ^= a << 8;
            b -= c; b ^= c >> 13; a -= b; a -= c; a ^= b >> 12;
            c -= a; c -= b; c ^= a << 16; b -= c; b -= a; b ^= c >> 5;
            a -= b; a -= c; a ^= b >> 3; c -= a; c -= b; c ^= a << 10;
            b -= c; b -= a; b ^= c >> 15; return b;
        }
    }

    private static bool ReadNativeHashEntry(IntPtr handle, ulong map, ulong key, uint hash, int stride, int nextOffset,
        out byte[] entry, out bool found, out string status, byte[] expectedHeader = null)
    {
        entry = null; found = false; status = "map_unreadable";
        byte[] header = new byte[0x50]; int read;
        if (!TryRead(handle, map, header, header.Length, out read) || read != header.Length) return false;
        if (expectedHeader != null && HexBytes(header) != HexBytes(expectedHeader)) { status = "map_header_changed_between_phases"; return false; }
        int count = BitConverter.ToInt32(header, 8), capacity = BitConverter.ToInt32(header, 12), free = BitConverter.ToInt32(header, 0x34);
        int hashSize = BitConverter.ToInt32(header, 0x48);
        ulong data = BitConverter.ToUInt64(header, 0), buckets = BitConverter.ToUInt64(header, 0x40);
        if (count < 0 || count > 4096 || capacity < count || capacity > 65536 || free < 0 || free > count) { status = "map_bounds_invalid"; return false; }
        if (count != free)
        {
            if (data < 0x10000 || hashSize < 1 || hashSize > 65536 || (hashSize & (hashSize - 1)) != 0) { status = "hash_bounds_invalid"; return false; }
            if (buckets == 0) { if (hashSize > 2) { status = "inline_hash_bounds_invalid"; return false; } buckets = map + 0x38; }
            byte[] word = new byte[4];
            if (!TryRead(handle, buckets + (ulong)(hash & (uint)(hashSize - 1)) * 4, word, 4, out read) || read != 4) return false;
            int index = BitConverter.ToInt32(word, 0); HashSet<int> visited = new HashSet<int>();
            while (index != -1)
            {
                if (index < 0 || index >= count || !visited.Add(index)) { status = "chain_invalid_or_changed"; return false; }
                byte[] candidate = new byte[stride];
                if (!TryRead(handle, data + (ulong)index * (ulong)stride, candidate, candidate.Length, out read) || read != candidate.Length) return false;
                if (BitConverter.ToUInt64(candidate, 0) == key) { entry = candidate; found = true; break; }
                index = BitConverter.ToInt32(candidate, nextOffset);
            }
        }
        byte[] after = new byte[0x50];
        if (!TryRead(handle, map, after, after.Length, out read) || read != after.Length || HexBytes(after) != HexBytes(header)) { status = "map_header_changed"; return false; }
        status = found ? "native_hash_entry_found" : "native_hash_entry_absent"; return true;
    }

    private static string BuildViewportBufferPredicate(IntPtr handle, ulong widget, byte[] widgetBody, ulong moduleStart,
        ulong moduleEnd, ulong objectTable, int objectCount, out bool? predicate)
    {
        predicate = null; int read;
        byte[] bytes = new byte[8];
        if (!TryRead(handle, moduleStart + 0xe2b8f60, bytes, 8, out read) || read != 8) return "{\"Status\":\"engine_unreadable\"}";
        ulong engine = BitConverter.ToUInt64(bytes, 0);
        if (!TryRead(handle, moduleStart + 0xe3d1408, bytes, 8, out read) || read != 8) return "{\"Status\":\"viewport_class_unreadable\"}";
        ulong viewportClass = BitConverter.ToUInt64(bytes, 0);
        if (engine < 0x10000 || viewportClass < 0x10000) return "{\"Status\":\"engine_or_class_uninitialized\"}";
        byte[] cacheEntry; bool found; string status;
        // 4921B80 -> engine+12C8 collection ->37F8A90 cache map+8.
        if (!ReadNativeHashEntry(handle, engine + 0x12d0, viewportClass, NativePointerHash(viewportClass), 0x18, 0x10, out cacheEntry, out found, out status) || !found)
            return "{\"Status\":\"viewport_cache_unproven\",\"CacheStatus\":\"" + status + "\"}";
        ulong manager = BitConverter.ToUInt64(cacheEntry, 8);
        byte[] managerHeader = new byte[0x28];
        if (!TryRead(handle, manager, managerHeader, managerHeader.Length, out read) || read != managerHeader.Length ||
            BitConverter.ToUInt64(managerHeader, 0x10) != viewportClass || BitConverter.ToUInt64(managerHeader, 0) < moduleStart || BitConverter.ToUInt64(managerHeader, 0) >= moduleEnd)
            return "{\"Status\":\"viewport_manager_identity_unproven\"}";
        int index = BitConverter.ToInt32(widgetBody, 0x0c);
        if (index < 0 || index >= objectCount || !TryRead(handle, objectTable + (ulong)(index >> 16) * 8, bytes, 8, out read) || read != 8)
            return "{\"Status\":\"buffer_object_index_unproven\"}";
        ulong chunk = BitConverter.ToUInt64(bytes, 0); byte[] item = new byte[24];
        if (chunk < 0x10000 || !TryRead(handle, chunk + (ulong)(index & 0xffff) * 24, item, 24, out read) || read != 24 || BitConverter.ToUInt64(item, 8) != widget)
            return "{\"Status\":\"buffer_object_backref_unproven\"}";
        int serial = BitConverter.ToInt32(item, 0x10); if (serial <= 0) return "{\"Status\":\"buffer_serial_unproven\"}";
        ulong weak = (uint)index | ((ulong)(uint)serial << 32);
        byte[] widgetEntry;
        if (!ReadNativeHashEntry(handle, manager + 0x60, weak, NativeWidgetWeakHash((uint)index, (uint)serial), 0x78, 0x70, out widgetEntry, out found, out status))
            return "{\"Status\":\"viewport_widget_lookup_unproven\",\"LookupStatus\":\"" + status + "\"}";
        if (!found)
        {
            // Independent conservative absence check: even free sparse records
            // are inspected. Any matching raw key makes absence unknown, never
            // 'false' based solely on a translated hash bucket calculation.
            byte[] before = new byte[0x50], after = new byte[0x50];
            if (!TryRead(handle, manager + 0x60, before, before.Length, out read) || read != before.Length)
                return "{\"Status\":\"viewport_absence_unreadable\"}";
            int sparseCount = BitConverter.ToInt32(before, 8); ulong entries = BitConverter.ToUInt64(before, 0);
            if (sparseCount < 0 || sparseCount > 4096) return "{\"Status\":\"viewport_absence_bounds_invalid\"}";
            if (sparseCount > 0)
            {
                byte[] raw = new byte[sparseCount * 0x78];
                if (!TryRead(handle, entries, raw, raw.Length, out read) || read != raw.Length)
                    return "{\"Status\":\"viewport_absence_entries_unreadable\"}";
                for (int slot = 0; slot < sparseCount; slot++)
                    if (BitConverter.ToUInt64(raw, slot * 0x78) == weak)
                        return "{\"Status\":\"viewport_hash_absence_not_independently_confirmed\"}";
            }
            if (!TryRead(handle, manager + 0x60, after, after.Length, out read) || read != after.Length || HexBytes(before) != HexBytes(after))
                return "{\"Status\":\"viewport_absence_header_changed\"}";
        }
        int count = 0; ulong sharedObject = 0, reference = 0;
        if (found)
        {
            // Find returns entry+8;49296C0 checks value+50/+58 and ref+8.
            sharedObject = BitConverter.ToUInt64(widgetEntry, 0x58); reference = BitConverter.ToUInt64(widgetEntry, 0x60);
            if (sharedObject != 0 && reference != 0)
            {
                byte[] countBytes = new byte[4];
                if (!TryRead(handle, reference + 8, countBytes, 4, out read) || read != 4) return "{\"Status\":\"viewport_shared_count_unreadable\"}";
                count = BitConverter.ToInt32(countBytes, 0);
            }
        }
        predicate = found && sharedObject != 0 && reference != 0 && count > 0;
        return "{\"Status\":\"native_viewport_predicate_snapshot\",\"Manager\":\"" + Hex(manager) +
            "\",\"WidgetIndex\":" + index + ",\"WidgetSerial\":" + serial + ",\"EntryFound\":" + (found ? "true" : "false") +
            ",\"SharedObject\":\"" + Hex(sharedObject) + "\",\"ReferenceController\":\"" + Hex(reference) +
            "\",\"SharedCount\":" + count + ",\"WouldReturnTrue\":" + (predicate.Value ? "true" : "false") +
            ",\"EntryHex\":\"" + (widgetEntry == null ? "" : HexBytes(widgetEntry)) + "\"}";
    }

    private static string BuildFinalSpeedDependencyEvidence(IntPtr handle, ulong pawn, ulong moduleStart, ulong moduleEnd,
        ulong objectTable, int objectCount)
    {
        byte[] pawnBody, component; int read;
        string pawnIdentity = ReadTypedObjectEvidence(handle, pawn, 0xe4214a0, moduleStart, moduleEnd, objectTable, objectCount, 0x788, out pawnBody);
        if (pawnBody == null) return "{\"Status\":\"speed_dependency_pawn_unproven\"}";
        ulong movement = BitConverter.ToUInt64(pawnBody, 0x330);
        string identity = ReadTypedObjectEvidence(handle, movement, 0xe42c9e0, moduleStart, moduleEnd, objectTable, objectCount, 0x159c, out component);
        if (component == null || BitConverter.ToUInt64(component, 0xa8) != pawn || BitConverter.ToUInt64(component, 0x188) != pawn)
            return "{\"Status\":\"speed_dependency_component_or_owner_unproven\",\"Identity\":" + identity + "}";
        ulong table = BitConverter.ToUInt64(component, 0);
        int[] slots = { 0x4e8, 0xc80, 0xc88, 0xc90 };
        ulong[] targets = { 0x64e4a40, 0x64e3ed0, 0x6821fd0, 0x6828610 };
        byte[] pointer = new byte[8];
        if (table < moduleStart || table > moduleEnd - 0xc98) return "{\"Status\":\"speed_dependency_vtable_bounds_unproven\"}";
        for (int i = 0; i < slots.Length; i++)
            if (!TryRead(handle, table + (ulong)slots[i], pointer, 8, out read) || read != 8 ||
                BitConverter.ToUInt64(pointer, 0) != moduleStart + targets[i])
                return "{\"Status\":\"speed_dependency_virtual_contract_unproven\"}";
        byte[] after, afterPawn;
        string afterIdentity = ReadTypedObjectEvidence(handle, movement, 0xe42c9e0, moduleStart, moduleEnd, objectTable, objectCount, 0x159c, out after);
        string afterPawnIdentity = ReadTypedObjectEvidence(handle, pawn, 0xe4214a0, moduleStart, moduleEnd, objectTable, objectCount, 0x788, out afterPawn);
        if (after == null || afterPawn == null || identity != afterIdentity || pawnIdentity != afterPawnIdentity ||
            BitConverter.ToUInt64(after, 0) != table || BitConverter.ToUInt64(afterPawn, 0x330) != movement ||
            BitConverter.ToUInt64(after, 0xa8) != pawn || BitConverter.ToUInt64(after, 0x188) != pawn)
            return "{\"Status\":\"speed_dependency_identity_or_links_changed\"}";
        int[,] ranges = { { 0xd8, 24 }, { 0x128, 8 }, { 0x241, 2 }, { 0x338, 24 },
            { 0x1010, 0x70 }, { 0x11f0, 8 }, { 0x1208, 8 }, { 0x1220, 8 }, { 0x1238, 8 }, { 0x1590, 12 } };
        for (int i = 0; i < ranges.GetLength(0); i++)
            if (HexBytes(new ArraySegment<byte>(component, ranges[i, 0], ranges[i, 1]).ToArray()) !=
                HexBytes(new ArraySegment<byte>(after, ranges[i, 0], ranges[i, 1]).ToArray()))
                return "{\"Status\":\"speed_dependency_fields_changed\"}";
        // Same canonical component/vtable and sequential stable fields only;
        // no native getter or predicate is invoked and no final speed inferred.
        List<string> floats = new List<string>(), integers = new List<string>(), vectors = new List<string>();
        foreach (int offset in new int[] { 0x1010, 0x1018, 0x103c, 0x1040, 0x1064, 0x11f4, 0x120c, 0x1224, 0x123c, 0x1590, 0x1594, 0x1598 })
            floats.Add("\"" + Hex((ulong)offset) + "\":" + JsonFiniteFloat(BitConverter.ToSingle(component, offset)));
        foreach (int offset in new int[] { 0x1014, 0x11f0, 0x1208, 0x1220, 0x1238 })
            integers.Add("\"" + Hex((ulong)offset) + "\":" + BitConverter.ToInt32(component, offset));
        foreach (int offset in new int[] { 0xd8, 0x338, 0x1020, 0x1068 })
            vectors.Add("\"" + Hex((ulong)offset) + "\":\"" + HexBytes(new ArraySegment<byte>(component, offset, 24).ToArray()) + "\"");
        return "{\"Status\":\"native_final_speed_dependency_snapshot\",\"PawnIdentity\":" + pawnIdentity +
            ",\"ComponentIdentity\":" + identity + ",\"FloatFields\":{" + string.Join(",", floats) +
            "},\"IntegerFields\":{" + string.Join(",", integers) + "},\"VectorFieldsHex\":{" + string.Join(",", vectors) +
            "},\"Mode241\":" + component[0x241] + ",\"CustomMode242\":" + component[0x242] +
            ",\"Byte1060\":" + component[0x1060] + ",\"Object1050\":\"" + Hex(BitConverter.ToUInt64(component, 0x1050)) +
            "\",\"Interface128VirtualTargets\":" + ReadVirtualTargetsEvidence(handle, BitConverter.ToUInt64(component, 0x128), new int[] { 0xd0 }, moduleStart, moduleEnd) +
            ",\"AtomicSnapshot\":false,\"NativeFunctionInvoked\":false,\"FinalMaxSpeedAccepted\":false,\"MovementAccepted\":false}";
    }

    private static string BuildNativeAttributeSetEvidence(IntPtr handle, ulong pawn, ulong moduleStart, ulong moduleEnd,
        ulong objectTable, int objectCount)
    {
        byte[] pointer = new byte[8], asc; int read;
        if (!TryRead(handle, pawn + 0x780, pointer, 8, out read) || read != 8)
            return "{\"Status\":\"attribute_asc_link_unreadable\"}";
        ulong owner = BitConverter.ToUInt64(pointer, 0);
        string ownerIdentity = ReadTypedObjectEvidence(handle, owner, 0xe41d920, moduleStart, moduleEnd, objectTable, objectCount, 0x1090, out asc);
        if (asc == null) return "{\"Status\":\"attribute_asc_identity_unproven\",\"Identity\":" + ownerIdentity + "}";
        ulong data = BitConverter.ToUInt64(asc, 0x1080);
        int count = BitConverter.ToInt32(asc, 0x1088), capacity = BitConverter.ToInt32(asc, 0x108c);
        if (count < 0 || count > 128 || capacity < count || capacity > 1024 || (count > 0 && data < 0x10000))
            return "{\"Status\":\"attribute_array_bounds_unproven\"}";
        byte[] entries = new byte[count * 8], repeatedEntries = new byte[count * 8];
        if (count > 0 && (!TryRead(handle, data, entries, entries.Length, out read) || read != entries.Length))
            return "{\"Status\":\"attribute_array_unreadable\"}";
        List<string> candidates = new List<string>(), values = new List<string>();
        int firstMatch = -1, priorUnproven = 0; ulong selected = 0; byte[] selectedBody = null; string selectedIdentity = null;
        for (int i = 0; i < count; i++)
        {
            ulong address = BitConverter.ToUInt64(entries, i * 8);
            if (address == 0) continue; // Native5B8A330 skips null entries.
            byte[] candidate;
            string identity = ReadTypedObjectEvidence(handle, address, 0xe41f468, moduleStart, moduleEnd, objectTable, objectCount, 0xae0, out candidate);
            candidates.Add("{\"Index\":" + i + ",\"Identity\":" + identity + "}");
            if (candidate == null) { priorUnproven++; continue; }
            firstMatch = i; selected = address; selectedBody = candidate; selectedIdentity = identity; break;
        }
        if (selectedBody != null)
        {
            string[] names = { "MoveSpeed", "MoveSpeedBase", "MoveSpeedMod", "MoveSpeedAdd", "MoveSpeedArmorPenalty", "MoveSpeedArmorPenaltyMod", "MoveSpeedWithModifier", "Rigidity" };
            for (int i = 0; i < names.Length; i++)
            {
                int offset = i == 7 ? 0xad0 : 0x960 + i * 0x10;
                values.Add("{\"Name\":" + JsonName(names[i]) + ",\"BaseValue\":" + JsonFiniteFloat(BitConverter.ToSingle(selectedBody, offset + 8)) +
                    ",\"CurrentValue\":" + JsonFiniteFloat(BitConverter.ToSingle(selectedBody, offset + 12)) + "}");
            }
            byte[] finalSelected;
            string finalIdentity = ReadTypedObjectEvidence(handle, selected, 0xe41f468, moduleStart, moduleEnd, objectTable, objectCount, 0xae0, out finalSelected);
            if (finalSelected == null || finalIdentity != selectedIdentity ||
                HexBytes(new ArraySegment<byte>(selectedBody, 0x960, 0x70).ToArray()) != HexBytes(new ArraySegment<byte>(finalSelected, 0x960, 0x70).ToArray()) ||
                HexBytes(new ArraySegment<byte>(selectedBody, 0xad0, 0x10).ToArray()) != HexBytes(new ArraySegment<byte>(finalSelected, 0xad0, 0x10).ToArray()))
                return "{\"Status\":\"attribute_values_or_identity_changed\"}";
        }
        byte[] finalAsc;
        string finalOwnerIdentity = ReadTypedObjectEvidence(handle, owner, 0xe41d920, moduleStart, moduleEnd, objectTable, objectCount, 0x1090, out finalAsc);
        if (finalAsc == null || finalOwnerIdentity != ownerIdentity ||
            HexBytes(new ArraySegment<byte>(asc, 0x1080, 16).ToArray()) != HexBytes(new ArraySegment<byte>(finalAsc, 0x1080, 16).ToArray()) ||
            (count > 0 && (!TryRead(handle, data, repeatedEntries, repeatedEntries.Length, out read) || read != repeatedEntries.Length || HexBytes(entries) != HexBytes(repeatedEntries))) ||
            !TryRead(handle, pawn + 0x780, pointer, 8, out read) || read != 8 || BitConverter.ToUInt64(pointer, 0) != owner)
            return "{\"Status\":\"attribute_array_or_asc_link_changed\"}";
        return "{\"Status\":\"native_attribute_array_snapshot\",\"AbilitySystemIdentity\":" + ownerIdentity + ",\"ArrayCount\":" + count +
            ",\"FirstObservedTypedMatchIndex\":" + firstMatch + ",\"PriorUnprovenEntries\":" + priorUnproven +
            ",\"NativeFirstMatchObserved\":" + (firstMatch >= 0 && priorUnproven == 0 ? "true" : "false") +
            ",\"Candidates\":[" + string.Join(",", candidates) + "],\"Values\":[" + string.Join(",", values) +
            "],\"AtomicSnapshot\":false,\"FinalMaxSpeedAccepted\":false,\"MovementAccepted\":false}";
    }

    private static uint NativeInputTagHash(ulong key)
    {
        unchecked
        {
            uint folded = (uint)key + (uint)(key >> 32);
            return (((folded << 6) + (uint)key) + ((folded >> 2) + 0x9e3779b9U)) ^ folded;
        }
    }

    // Read-only comparison for the observed Rupture -> action-blocked regression.
    // Sparse records only suggest keys: a live native hash lookup must confirm each.
    private static string BuildPositiveActionTags1706(IntPtr handle, ulong map, ulong moduleStart)
    {
        byte[] header = new byte[0x50]; int read;
        if (!TryRead(handle, map, header, header.Length, out read) || read != header.Length)
            return "{\"Status\":\"header_unreadable\"}";
        int count = BitConverter.ToInt32(header, 8);
        if (count < 0 || count > 256) return "{\"Status\":\"bounded_action_tags_unknown\"}";
        ulong data = BitConverter.ToUInt64(header, 0);
        byte[] candidates = new byte[count * 0x14];
        if (count > 0 && (data < 0x10000 || !TryRead(handle, data, candidates, candidates.Length, out read) || read != candidates.Length))
            return "{\"Status\":\"candidates_unreadable\"}";
        var keys = new HashSet<ulong>(); var rows = new List<string>();
        for (int i = 0; i < count; ++i)
        {
            ulong key = BitConverter.ToUInt64(candidates, i * 0x14);
            if (key == 0 || !keys.Add(key)) continue;
            byte[] entry, again; bool found, foundAgain; string status, repeatStatus;
            if (!ReadNativeHashEntry(handle, map, key, NativeInputTagHash(key), 0x14, 0x0c, out entry, out found, out status, header))
                return "{\"Status\":\"native_lookup_unstable_or_invalid\"}";
            if (!found || BitConverter.ToInt32(entry, 8) <= 0) continue;
            string name;
            if (!TryReadNativeFName(handle, moduleStart, key, out name) ||
                !ReadNativeHashEntry(handle, map, key, NativeInputTagHash(key), 0x14, 0x0c, out again, out foundAgain, out repeatStatus, header) ||
                !foundAgain || HexBytes(entry) != HexBytes(again))
                return "{\"Status\":\"positive_entry_unstable_or_unreadable\"}";
            rows.Add("{\"Name\":" + JsonName(name) + ",\"Count\":" + BitConverter.ToInt32(entry, 8) + "}");
        }
        byte[] after = new byte[0x50];
        if (!TryRead(handle, map, after, after.Length, out read) || read != after.Length || HexBytes(header) != HexBytes(after))
            return "{\"Status\":\"header_changed\"}";
        return "{\"Status\":\"positive_native_tag_counts\",\"Rows\":[" + string.Join(",", rows) +
            "],\"AtomicSnapshot\":false,\"CauseAccepted\":false}";
    }

    private static string BuildSkeletalAnimationInput1732(IntPtr handle, ulong pawn, ulong moduleStart, ulong moduleEnd,
        ulong objectTable, int objectCount)
    {
        byte[] pointer = new byte[8], body; int read;
        if (!TryRead(handle, pawn + 0x328, pointer, 8, out read) || read != 8)
            return "{\"Status\":\"character_mesh_link_unreadable\"}";
        ulong mesh = BitConverter.ToUInt64(pointer, 0);
        // Native descriptor1721: SkinnedMeshComponent enum85C; canonical
        // SkeletalMeshComponent getter1723 -> E27F480, inheriting that input.
        string identity = ReadTypedObjectEvidence(handle, mesh, 0xe27f480, moduleStart, moduleEnd,
            objectTable, objectCount, 0xb10, out body);
        if (body == null) return "{\"Status\":\"skeletal_mesh_type_unproven\",\"Identity\":" + identity + "}";
        if (BitConverter.ToUInt64(body, 0xa8) != pawn || BitConverter.ToUInt64(body, 0x20) != pawn)
            return "{\"Status\":\"skeletal_mesh_owner_unproven\",\"Identity\":" + identity + "}";
        byte[] policy = new byte[1];
        if (!TryRead(handle, pawn + 0x328, pointer, 8, out read) || read != 8 || BitConverter.ToUInt64(pointer, 0) != mesh ||
            !TryRead(handle, mesh + 0x85c, policy, 1, out read) || read != 1 || policy[0] != body[0x85c] || policy[0] > 4)
            return "{\"Status\":\"animation_input_unstable_or_unknown\",\"Identity\":" + identity + "}";
        string[] names = { "AlwaysTickPoseAndRefreshBones", "AlwaysTickPose", "OnlyTickMontagesAndRefreshBonesWhenPlayingMontages",
            "OnlyTickMontagesWhenNotRendered", "OnlyTickPoseWhenRendered" };
        // Exact native descriptor tree1983, only on the typed, owned mesh.
        // Object identity is reported separately from canonical class proof.
        byte[] animationAgain = new byte[0x20], ignored;
        string animation = "{\"Status\":\"animation_links_changed_or_unreadable\"}";
        if (TryRead(handle, mesh + 0x990, animationAgain, animationAgain.Length, out read) && read == animationAgain.Length &&
            HexBytes(animationAgain) == HexBytes(new ArraySegment<byte>(body, 0x990, 0x20).ToArray()))
        {
            ulong animClass = BitConverter.ToUInt64(animationAgain, 0);
            ulong instance = BitConverter.ToUInt64(animationAgain, 8);
            string classIdentity = animClass == 0 ? "null" : ReadTypedObjectEvidence(handle, animClass, 0,
                moduleStart, moduleEnd, objectTable, objectCount, 0x40, out ignored);
            string instanceIdentity = instance == 0 ? "null" : ReadTypedObjectEvidence(handle, instance, 0,
                moduleStart, moduleEnd, objectTable, objectCount, 0x40, out ignored);
            animation = "{\"Status\":\"stable_animation_link_snapshot\",\"AnimClass\":" + classIdentity +
                ",\"AnimInstance\":" + instanceIdentity + ",\"GlobalAnimRateScaleBits\":" +
                BitConverter.ToUInt32(body, 0xb08) +
                ",\"AnimationModeRaw\":" + body[0xb0f] + ",\"NotifyExecutionObserved\":false}";
        }
        return "{\"Status\":\"typed_owned_mesh_animation_input\",\"Identity\":" + identity +
            ",\"VisibilityBasedAnimTickOption\":" + policy[0] + ",\"NativeEnumName\":" + JsonName(names[policy[0]]) +
            ",\"AnimationLinks\":" + animation + ",\"RuntimeWrite\":false,\"CauseAccepted\":false}";
    }

    private static string BuildPrimaryAttackEventMapping1896(IntPtr handle, ulong pawn, ulong asc, ulong moduleStart, ulong moduleEnd, ulong objectTable, int objectCount)
    {
        int read; byte[] pointer = new byte[8], header = new byte[0xb0];
        if (!TryRead(handle, pawn + 0x7a0, pointer, 8, out read) || read != 8) return "null";
        ulong component = BitConverter.ToUInt64(pointer, 0);
        if (component < 0x10000 || !TryRead(handle, component, header, header.Length, out read) || read != header.Length ||
            BitConverter.ToUInt64(header, 0xa8) != pawn || BitConverter.ToUInt64(header, 0) < moduleStart || BitConverter.ToUInt64(header, 0) >= moduleEnd) return "null";
        if (!TryRead(handle, moduleStart + 0xe44c6c0, pointer, 8, out read) || read != 8) return "null";
        ulong action = BitConverter.ToUInt64(pointer, 0); string actionName, eventName, status; byte[] entry, again; bool found, foundAgain;
        if (action == 0 || !TryReadNativeFName(handle, moduleStart, action, out actionName) ||
            !ReadNativeHashEntry(handle, component + 0xd8, action, NativeInputTagHash(action), 24, 16, out entry, out found, out status) || !found ||
            !ReadNativeHashEntry(handle, component + 0xd8, action, NativeInputTagHash(action), 24, 16, out again, out foundAgain, out status) || !foundAgain || HexBytes(entry) != HexBytes(again)) return "null";
        ulong eventTag = BitConverter.ToUInt64(entry, 8);
        if (eventTag == 0 || !TryReadNativeFName(handle, moduleStart, eventTag, out eventName)) return "null";
        // 5C03820's exact-event map. Parent-event subscriptions are outside
        // this snapshot; a missing exact entry never proves no subscriber.
        string handles = "null", specs = "null";
        if (ReadNativeHashEntry(handle, asc + 0x838, eventTag, NativeInputTagHash(eventTag), 32, 24, out entry, out found, out status) && found)
        {
            ulong data = BitConverter.ToUInt64(entry, 8); int count = BitConverter.ToInt32(entry, 16), capacity = BitConverter.ToInt32(entry, 20);
            if (count >= 0 && count <= 32 && capacity >= count && capacity <= 256)
            {
                byte[] values = new byte[count * 4], repeated = new byte[count * 4];
                if (count == 0 || (data >= 0x10000 && TryRead(handle, data, values, values.Length, out read) && read == values.Length &&
                    TryRead(handle, data, repeated, repeated.Length, out read) && read == repeated.Length && HexBytes(values) == HexBytes(repeated)))
                {
                    if (ReadNativeHashEntry(handle, asc + 0x838, eventTag, NativeInputTagHash(eventTag), 32, 24, out again, out foundAgain, out status) && foundAgain && HexBytes(entry) == HexBytes(again))
                    {
                        var rows = new List<string>(); var wanted = new HashSet<int>(); for (int i = 0; i < count; ++i) { int id = BitConverter.ToInt32(values, i * 4); rows.Add(id.ToString()); wanted.Add(id); }
                        handles = "[" + string.Join(",", rows) + "]";
                        byte[] array = new byte[16], arrayAgain = new byte[16];
                        if (TryRead(handle, asc + 0x520, array, 16, out read) && read == 16)
                        {
                            int n = BitConverter.ToInt32(array, 8), cap = BitConverter.ToInt32(array, 12); ulong storage = BitConverter.ToUInt64(array, 0);
                            if (n >= 0 && n <= 256 && cap >= n && cap <= 4096)
                            {
                                var records = new List<string>(); bool valid = true;
                                for (int i = 0; i < n; ++i)
                                {
                                    byte[] spec = new byte[0x108], repeat = new byte[0x108]; ulong address = storage + (ulong)i * 0x108;
                                    if (storage < 0x10000 || !TryRead(handle, address, spec, spec.Length, out read) || read != spec.Length) { valid = false; break; }
                                    int id = BitConverter.ToInt32(spec, 12); if (!wanted.Contains(id)) continue;
                                    if (!TryRead(handle, address, repeat, repeat.Length, out read) || read != repeat.Length || HexBytes(spec) != HexBytes(repeat)) { valid = false; break; }
                                    byte[] abilityBody;
                                    string abilityIdentity = ReadTypedObjectEvidence(handle, BitConverter.ToUInt64(spec, 0x10), 0,
                                        moduleStart, moduleEnd, objectTable, objectCount, 0x199, out abilityBody);
                                    // The native event gate1895 reads this exact byte. Its enum
                                    // meaning is deliberately not guessed from the numeric value.
                                    records.Add("{\"Handle\":" + id + ",\"AbilityIdentity\":" + abilityIdentity +
                                        ",\"NativeEventPolicyByte198\":" + (abilityBody == null ? "null" : abilityBody[0x198].ToString()) + ",\"SpecHex\":" + JsonName(HexBytes(spec)) + "}");
                                }
                                if (valid && TryRead(handle, asc + 0x520, arrayAgain, 16, out read) && read == 16 && HexBytes(array) == HexBytes(arrayAgain)) specs = "[" + string.Join(",", records) + "]";
                            }
                        }
                    }
                }
            }
        }
        if (!TryRead(handle, pawn + 0x7a0, pointer, 8, out read) || read != 8 || BitConverter.ToUInt64(pointer, 0) != component) return "null";
        return "{\"Action\":" + JsonName(actionName) + ",\"Event\":" + JsonName(eventName) + ",\"ExactEventHandles\":" + handles + ",\"SubscribedSpecSnapshots\":" + specs +
            ",\"RuntimeEventObserved\":false,\"ParentSubscriptionsCovered\":false}";
    }

    private static string BuildSkillNotifyContainer2023(IntPtr handle, ulong asc, ulong moduleStart, ulong moduleEnd)
    {
        // Receiver2021 additionally dispatches container delegates at ASC558.
        // Report only filters which can match this exact observed skill event.
        byte[] header = new byte[16], after = new byte[16]; int read;
        if (!TryRead(handle, asc + 0x558, header, 16, out read) || read != 16) return "null";
        ulong data = BitConverter.ToUInt64(header, 0); int count = BitConverter.ToInt32(header, 8), cap = BitConverter.ToInt32(header, 12);
        if (count < 0 || count > 64 || cap < count || cap > 256) return "null";
        byte[] rows = new byte[count * 56], repeated = new byte[count * 56]; var matching = new List<string>();
        if (count > 0 && (data < 0x10000 || !TryRead(handle, data, rows, rows.Length, out read) || read != rows.Length)) return "null";
        const string target = "Event.Skill.Active.Notify";
        for (int i = 0; i < count; i++)
        {
            int off = i * 56, tags = BitConverter.ToInt32(rows, off + 8), tagCap = BitConverter.ToInt32(rows, off + 12);
            ulong tagData = BitConverter.ToUInt64(rows, off); bool candidate = tags == 0; var names = new List<string>();
            if (tags < 0 || tags > 32 || tagCap < tags || tagCap > 128) return "null";
            byte[] values = new byte[tags * 8];
            if (tags > 0 && (tagData < 0x10000 || !TryRead(handle, tagData, values, values.Length, out read) || read != values.Length)) return "null";
            for (int t = 0; t < tags; t++)
            {
                string name; if (!TryReadNativeFName(handle, moduleStart, BitConverter.ToUInt64(values, t * 8), out name)) return "null";
                names.Add(JsonName(name)); if (name == target || target.StartsWith(name + ".", StringComparison.Ordinal)) candidate = true;
            }
            if (!candidate) continue;
            ulong list = BitConverter.ToUInt64(rows, off + 32); int delegates = BitConverter.ToInt32(rows, off + 40), delegateCap = BitConverter.ToInt32(rows, off + 44);
            if (delegates < 0 || delegates > 32 || delegateCap < delegates || delegateCap > 128) return "null";
            byte[] invocation = new byte[delegates * 16]; var subscribers = new List<string>();
            if (delegates > 0 && (list < 0x10000 || !TryRead(handle, list, invocation, invocation.Length, out read) || read != invocation.Length)) return "null";
            for (int n = 0; n < delegates; n++)
            {
                ulong instance = BitConverter.ToUInt64(invocation, n * 16); byte[] body = new byte[0x40];
                if (BitConverter.ToInt32(invocation, n * 16 + 8) <= 0 || instance < 0x10000 || !TryRead(handle, instance, body, body.Length, out read) || read != body.Length) continue;
                subscribers.Add("{\"Instance\":\"" + Hex(instance) + "\",\"BodyHex\":" + JsonName(HexBytes(body)) +
                    ",\"Invoke\":" + ReadVirtualTargetsEvidence(handle, BitConverter.ToUInt64(body, 0), new int[] { 0x50 }, moduleStart, moduleEnd) + "}");
            }
            byte[] invocationAgain = new byte[invocation.Length], tagsAgain = new byte[values.Length];
            if ((invocation.Length > 0 && (!TryRead(handle, list, invocationAgain, invocationAgain.Length, out read) || read != invocationAgain.Length || HexBytes(invocation) != HexBytes(invocationAgain))) ||
                (values.Length > 0 && (!TryRead(handle, tagData, tagsAgain, tagsAgain.Length, out read) || read != tagsAgain.Length || HexBytes(values) != HexBytes(tagsAgain)))) return "null";
            matching.Add("{\"Filters\":[" + string.Join(",", names) + "],\"DelegateCount\":" + delegates + ",\"Subscribers\":[" + string.Join(",", subscribers) + "]}");
        }
        if ((rows.Length > 0 && (!TryRead(handle, data, repeated, repeated.Length, out read) || read != repeated.Length || HexBytes(rows) != HexBytes(repeated))) ||
            !TryRead(handle, asc + 0x558, after, 16, out read) || read != 16 || HexBytes(header) != HexBytes(after)) return "null";
        return "{\"Status\":\"specific_skill_container_candidates\",\"Rows\":[" + string.Join(",", matching) +
            "],\"NativeMatchPredicateExecuted\":false,\"CallbackExecuted\":false,\"HistoricalSubscriptionProven\":false}";
    }

    private static string BuildSkillNotifySubscriber2022(IntPtr handle, ulong asc, ulong moduleStart, ulong moduleEnd)
    {
        // Exact-event delegate map at ASC2C8, proven by receiver2021.
        // Search keys only for the one observed business event. No callbacks run.
        byte[] header = new byte[0x50], after = new byte[0x50]; int read;
        ulong map = asc + 0x2c8;
        if (!TryRead(handle, map, header, header.Length, out read) || read != header.Length) return "null";
        int sparse = BitConverter.ToInt32(header, 8); ulong data = BitConverter.ToUInt64(header, 0);
        if (sparse < 0 || sparse > 256 || (sparse > 0 && data < 0x10000)) return "{\"Status\":\"specific_delegate_map_bounds_unproven\"}";
        byte[] entries = new byte[sparse * 40];
        if (sparse > 0 && (!TryRead(handle, data, entries, entries.Length, out read) || read != entries.Length)) return "null";
        string result = "{\"Status\":\"exact_skill_event_delegate_not_found\",\"HistoricalSubscriptionProven\":false}";
        for (int i = 0; i < sparse; i++)
        {
            ulong tag = BitConverter.ToUInt64(entries, i * 40); string name;
            if (tag == 0 || !TryReadNativeFName(handle, moduleStart, tag, out name) || name != "Event.Skill.Active.Notify") continue;
            byte[] entry, again; bool found, foundAgain; string status;
            if (!ReadNativeHashEntry(handle, map, tag, NativeInputTagHash(tag), 40, 32, out entry, out found, out status, header) || !found) continue;
            ulong list = BitConverter.ToUInt64(entry, 8); int count = BitConverter.ToInt32(entry, 16), capacity = BitConverter.ToInt32(entry, 20);
            if (count < 0 || count > 32 || capacity < count || capacity > 128) return "{\"Status\":\"specific_delegate_list_bounds_unproven\"}";
            byte[] invocation = new byte[count * 16], repeated = new byte[count * 16]; var rows = new List<string>();
            if (count > 0 && (list < 0x10000 || !TryRead(handle, list, invocation, invocation.Length, out read) || read != invocation.Length)) return "null";
            for (int n = 0; n < count; n++)
            {
                ulong instance = BitConverter.ToUInt64(invocation, n * 16); byte[] body = new byte[0x40];
                if (BitConverter.ToInt32(invocation, n * 16 + 8) <= 0 || instance < 0x10000 ||
                    !TryRead(handle, instance, body, body.Length, out read) || read != body.Length) continue;
                rows.Add("{\"DelegateInstance\":\"" + Hex(instance) + "\",\"BodyHex\":" + JsonName(HexBytes(body)) +
                    ",\"InvokeTarget\":" + ReadVirtualTargetsEvidence(handle, BitConverter.ToUInt64(body, 0), new int[] { 0x50 }, moduleStart, moduleEnd) + "}");
            }
            if ((count > 0 && (!TryRead(handle, list, repeated, repeated.Length, out read) || read != repeated.Length || HexBytes(invocation) != HexBytes(repeated))) ||
                !ReadNativeHashEntry(handle, map, tag, NativeInputTagHash(tag), 40, 32, out again, out foundAgain, out status, header) || !foundAgain || HexBytes(entry) != HexBytes(again)) return "{\"Status\":\"specific_delegate_changed\"}";
            result = "{\"Status\":\"specific_skill_event_delegate_snapshot\",\"Count\":" + count + ",\"Rows\":[" + string.Join(",", rows) +
                "],\"CallbackExecuted\":false,\"HistoricalSubscriptionProven\":false}";
            break;
        }
        if (!TryRead(handle, map, after, after.Length, out read) || read != after.Length || HexBytes(header) != HexBytes(after)) return "{\"Status\":\"specific_delegate_map_changed\"}";
        return result;
    }

    private static string BuildLocalSkillMontage1994(IntPtr handle, ulong asc, ulong moduleStart, ulong moduleEnd,
        ulong objectTable, int objectCount)
    {
        // Native ASC owner1993, local montage struct/getter1991-1992.
        // A late snapshot cannot prove playback history or notify delivery.
        byte[] local = new byte[0x28], again = new byte[0x28], montageBody; int read;
        if (!TryRead(handle, asc + 0x810, local, local.Length, out read) || read != local.Length)
            return "{\"Status\":\"local_montage_unreadable\"}";
        ulong montage = BitConverter.ToUInt64(local, 0); string name = null;
        string identity = montage == 0 ? "null" : ReadTypedObjectEvidence(handle, montage, 0,
            moduleStart, moduleEnd, objectTable, objectCount, 0x40, out montageBody);
        byte[] header = new byte[0x20];
        if (montage != 0 && TryRead(handle, montage, header, header.Length, out read) && read == header.Length)
            TryReadNativeFName(handle, moduleStart, BitConverter.ToUInt64(header, 0x18), out name);
        if (!TryRead(handle, asc + 0x810, again, again.Length, out read) || read != again.Length || HexBytes(local) != HexBytes(again))
            return "{\"Status\":\"local_montage_changed\"}";
        return "{\"Status\":\"stable_local_montage_snapshot\",\"Montage\":" + identity +
            ",\"MontageName\":" + JsonName(name) + ",\"PlayInstanceId\":" + local[8] +
            ",\"AnimatingAbilityWeakIndex\":" + BitConverter.ToInt32(local, 0x1c) +
            ",\"AnimatingAbilityWeakSerial\":" + BitConverter.ToInt32(local, 0x20) +
            ",\"PlaybackHistoryProven\":false,\"NotifyExecutionObserved\":false}";
    }

    private static string BuildNativeInputStateEvidence(IntPtr handle, ulong pawn, ulong moduleStart, ulong moduleEnd,
        ulong objectTable, int objectCount, bool includeSpeedTag = false)
    {
        int read; byte[] pointer = new byte[8], body;
        if (!TryRead(handle, pawn + 0x780, pointer, 8, out read) || read != 8)
            return "{\"Status\":\"ability_system_link_unreadable\"}";
        ulong owner = BitConverter.ToUInt64(pointer, 0);
        string identity = ReadTypedObjectEvidence(handle, owner, 0xe41d920, moduleStart, moduleEnd, objectTable, objectCount, 0x168, out body);
        if (body == null) return "{\"Status\":\"ability_system_identity_unproven\",\"Identity\":" + identity + "}";
        ulong table = BitConverter.ToUInt64(body, 0x148);
        byte[] slots = new byte[0x20];
        if (table < moduleStart || table + 0x20 > moduleEnd || !TryRead(handle, table, slots, slots.Length, out read) || read != slots.Length ||
            BitConverter.ToUInt64(slots, 0x18) != moduleStart + 0x5b90130)
            return "{\"Status\":\"ability_system_predicate_unsupported\",\"Identity\":" + identity + "}";
        ulong map = owner + 0xf78; // interfaceThis+E30; interfaceThis=ASC+148.
        List<string> queries = new List<string>();
        // Exact primary-attack early-out token at native 66A9219; resolve its
        // shipped FName rather than guessing a Skill tag from observed counts.
        ulong[] globals = includeSpeedTag ? new ulong[] { 0xe44d5c8, 0xe44d650, 0xe44d5f0, 0xe44e018, 0xe44d618, 0xe44d600 } :
            new ulong[] { 0xe44d5c8, 0xe44d650, 0xe44d5f0 };
        string[] names = includeSpeedTag ? new string[] { "LocalState.Character.InputLocked", "LocalState.UI.Menu", "LocalState.Character.Input.Movement", "State.Character.RigidMax", null, null } :
            new string[] { "LocalState.Character.InputLocked", "LocalState.UI.Menu", "LocalState.Character.Input.Movement" };
        for (int i = 0; i < globals.Length; i++)
        {
            string status = "token_unproven", tokenName = null; bool? result = null; int? matchedCount = null;
            ulong token = 0;
            if (TryRead(handle, moduleStart + globals[i], pointer, 8, out read) && read == 8)
            {
                token = BitConverter.ToUInt64(pointer, 0);
                if (token != 0 && TryReadNativeFName(handle, moduleStart, token, out tokenName) && (names[i] == null || tokenName == names[i]))
                {
                    byte[] entry, lookupHeader = new byte[0x50]; bool found;
                    if (TryRead(handle, map, lookupHeader, lookupHeader.Length, out read) && read == lookupHeader.Length &&
                        ReadNativeHashEntry(handle, map, token, NativeInputTagHash(token), 0x14, 0x0c, out entry, out found, out status, lookupHeader))
                    {
                        if (found)
                        {
                            // Recheck the matching entry: stable headers alone do not freeze a count.
                            byte[] again; bool foundAgain; string repeatStatus;
                            if (ReadNativeHashEntry(handle, map, token, NativeInputTagHash(token), 0x14, 0x0c, out again, out foundAgain, out repeatStatus, lookupHeader) &&
                                foundAgain && HexBytes(entry) == HexBytes(again))
                            { matchedCount = BitConverter.ToInt32(entry, 8); result = matchedCount.Value > 0; status = "native_count_entry_snapshot"; }
                            else status = "tag_entry_changed_or_unreadable";
                        }
                        else
                        {
                            // Independently inspect all bounded sparse keys, including free slots.
                            byte[] header = new byte[0x50], after = new byte[0x50];
                            if (TryRead(handle, map, header, header.Length, out read) && read == header.Length && HexBytes(header) == HexBytes(lookupHeader))
                            {
                                int count = BitConverter.ToInt32(header, 8); ulong data = BitConverter.ToUInt64(header, 0);
                                if (count >= 0 && count <= 4096)
                                {
                                    byte[] entries = new byte[count * 0x14]; bool rawMatch = false;
                                    if (count == 0 || (TryRead(handle, data, entries, entries.Length, out read) && read == entries.Length))
                                    {
                                        for (int n = 0; n < count; n++) if (BitConverter.ToUInt64(entries, n * 0x14) == token) { rawMatch = true; break; }
                                        if (!rawMatch && TryRead(handle, map, after, after.Length, out read) && read == after.Length && HexBytes(header) == HexBytes(after))
                                        { result = false; status = "native_hash_absence_independently_confirmed"; }
                                        else status = "tag_absence_unproven";
                                    }
                                    else status = "tag_entries_unreadable";
                                }
                                else status = "tag_sparse_bounds_invalid";
                            }
                            else status = "tag_header_changed_or_unreadable";
                        }
                    }
                }
            }
            if (result.HasValue && (!TryRead(handle, moduleStart + globals[i], pointer, 8, out read) || read != 8 || BitConverter.ToUInt64(pointer, 0) != token))
            { result = null; matchedCount = null; status = "tag_token_changed_or_unreadable"; }
            queries.Add("{\"Name\":" + JsonName(names[i] ?? tokenName) + ",\"TokenGlobalRva\":" + globals[i] + ",\"Status\":" + JsonName(status) +
                ",\"ObservedCount\":" + (matchedCount.HasValue ? matchedCount.Value.ToString() : "null") +
                ",\"PredicateWouldReturnTrue\":" + (result.HasValue ? (result.Value ? "true" : "false") : "null") + "}");
        }
        string actionTags = includeSpeedTag ? BuildPositiveActionTags1706(handle, map, moduleStart) : "null";
        string attackConditionTags = "null";
        if (includeSpeedTag)
        {
            // Native 66A7110 returns this container to the actual pre-dispatch
            // condition66AC5C0. Read its explicit tags only; do not execute or
            // approximate the interface+28 predicate from a name match.
            byte[] header = new byte[16], after = new byte[16];
            ulong address = moduleStart + 0xe446360;
            if (TryRead(handle, address, header, 16, out read) && read == 16)
            {
                int count = BitConverter.ToInt32(header, 8), capacity = BitConverter.ToInt32(header, 12);
                ulong data = BitConverter.ToUInt64(header, 0);
                if (count >= 0 && count <= 32 && capacity >= count && capacity <= 256)
                {
                    byte[] tags = new byte[count * 8];
                    var tagNames = new List<string>(); bool valid = count == 0 ||
                        (data >= 0x10000 && TryRead(handle, data, tags, tags.Length, out read) && read == tags.Length);
                    if (valid) for (int n = 0; n < count; ++n)
                    {
                        string name;
                        if (!TryReadNativeFName(handle, moduleStart, BitConverter.ToUInt64(tags, n * 8), out name)) { valid = false; break; }
                        tagNames.Add(JsonName(name));
                    }
                    byte[] again = new byte[tags.Length];
                    if (valid && count > 0) valid = TryRead(handle, data, again, again.Length, out read) && read == again.Length && HexBytes(tags) == HexBytes(again);
                    if (valid && TryRead(handle, address, after, 16, out read) && read == 16 && HexBytes(header) == HexBytes(after))
                        attackConditionTags = "{\"ExplicitTags\":[" + string.Join(",", tagNames) + "],\"PredicateExecuted\":false,\"RejectionAccepted\":false}";
                }
            }
        }
        string animationInput = includeSpeedTag ? BuildSkeletalAnimationInput1732(handle, pawn, moduleStart, moduleEnd, objectTable, objectCount) : "null";
        byte[] stableBody;
        string stableIdentity = ReadTypedObjectEvidence(handle, owner, 0xe41d920, moduleStart, moduleEnd, objectTable, objectCount, 0x168, out stableBody);
        if (stableBody == null || stableIdentity != identity || HexBytes(body) != HexBytes(stableBody) ||
            !TryRead(handle, pawn + 0x780, pointer, 8, out read) || read != 8 || BitConverter.ToUInt64(pointer, 0) != owner)
            return "{\"Status\":\"ability_system_identity_or_link_changed\"}";
        return "{\"Status\":\"native_input_tag_count_snapshot\",\"Identity\":" + identity +
            ",\"Queries\":[" + string.Join(",", queries) + "],\"PositiveActionTags\":" + actionTags +
            ",\"PrimaryAttackEventMapping\":" + (includeSpeedTag ? BuildPrimaryAttackEventMapping1896(handle, pawn, owner, moduleStart, moduleEnd, objectTable, objectCount) : "null") + ",\"PrimaryAttackPreDispatchContainer\":" + attackConditionTags +
            ",\"PrimaryAttackGameplayEventDispatch\":" + (includeSpeedTag ? ReadVirtualTargetsEvidence(handle, BitConverter.ToUInt64(body, 0), new int[] { 0x738 }, moduleStart, moduleEnd) : "null") + ",\"SkeletalAnimationInput\":" + animationInput +
            ",\"LocalSkillMontage\":" + (includeSpeedTag ? BuildLocalSkillMontage1994(handle, owner, moduleStart, moduleEnd, objectTable, objectCount) : "null") +
            ",\"SkillNotifySubscriber\":" + (includeSpeedTag ? BuildSkillNotifySubscriber2022(handle, owner, moduleStart, moduleEnd) : "null") +
            ",\"SkillNotifyContainerSubscribers\":" + (includeSpeedTag ? BuildSkillNotifyContainer2023(handle, owner, moduleStart, moduleEnd) : "null") +
            ",\"AtomicSnapshot\":false,\"RuntimeCallbackExecuted\":false,\"MovementAccepted\":false}";
    }

    private static string ReadVirtualTargetsEvidence(IntPtr handle, ulong table, int[] offsets, ulong moduleStart, ulong moduleEnd)
    {
        List<string> fields = new List<string>();
        foreach (int offset in offsets)
        {
            byte[] bytes = new byte[8]; int read; string targetRva = "unknown";
            if (table >= moduleStart && table < moduleEnd && (ulong)offset + 8 <= moduleEnd - table &&
                TryRead(handle, table + (ulong)offset, bytes, 8, out read) && read == 8)
            {
                ulong target = BitConverter.ToUInt64(bytes, 0);
                if (target >= moduleStart && target < moduleEnd) targetRva = Hex(target - moduleStart);
            }
            fields.Add("\"" + Hex((ulong)offset) + "\":\"" + targetRva + "\"");
        }
        return "{" + string.Join(",", fields) + "}";
    }

    private static string BuildPostActionMovementEvidence(IntPtr handle, ulong pawn, ulong moduleStart, ulong moduleEnd)
    {
        // Native64E82E0 writes vector7D8, optionally7C8; no callback is invoked.
        byte[] body = new byte[0x7f0];
        int read;
        if (!TryRead(handle, pawn, body, body.Length, out read) || read != body.Length ||
            BitConverter.ToUInt64(body, 0) < moduleStart || BitConverter.ToUInt64(body, 0) >= moduleEnd)
            return "{\"Status\":\"post_action_pawn_unreadable\"}";
        ulong cachedMovement = BitConverter.ToUInt64(body, 0x328), movement = BitConverter.ToUInt64(body, 0x330);
        ulong stateOwner = BitConverter.ToUInt64(body, 0x780);
        string movementClass = null, stateClass = null, movementHeaderHex = "";
        int flags9A = -1, mode241 = -1, custom242 = -1;
        ulong movementOwner = 0, movementFieldC0 = 0, movementTable = 0;
        string speedFields = "{\"Status\":\"native_speed_layout_unproven\"}";
        byte[] component = new byte[0x250], classHeader = new byte[0x28];
        if (movement >= 0x10000 && TryRead(handle, movement, component, component.Length, out read) && read == component.Length &&
            BitConverter.ToUInt64(component, 0) >= moduleStart && BitConverter.ToUInt64(component, 0) < moduleEnd)
        {
            movementTable = BitConverter.ToUInt64(component, 0);
            movementOwner = BitConverter.ToUInt64(component, 0x188);
            movementFieldC0 = BitConverter.ToUInt64(component, 0xc0);
            byte[] extension = new byte[0x2c], acceleration = new byte[4], speedSlot = new byte[8], accelerationSlot = new byte[8];
            if (movementTable >= moduleStart && movementTable < moduleEnd && 0xc98UL <= moduleEnd - movementTable &&
                TryRead(handle, movementTable + 0x4e8, speedSlot, 8, out read) && read == 8 && BitConverter.ToUInt64(speedSlot, 0) == moduleStart + 0x64e4a40 &&
                TryRead(handle, movementTable + 0x780, accelerationSlot, 8, out read) && read == 8 && BitConverter.ToUInt64(accelerationSlot, 0) == moduleStart + 0x64e49f0 &&
                TryRead(handle, movement + 0x103c, extension, extension.Length, out read) && read == extension.Length &&
                TryRead(handle, movement + 0x29c, acceleration, 4, out read) && read == 4)
            {
                speedFields = "{\"Status\":\"raw_native_speed_fields\",\"OwnerA8\":\"" + Hex(BitConverter.ToUInt64(component, 0xa8)) +
                    "\",\"Float103C\":" + JsonFiniteFloat(BitConverter.ToSingle(extension, 0)) +
                    ",\"Float1040\":" + JsonFiniteFloat(BitConverter.ToSingle(extension, 4)) +
                    ",\"Float29C\":" + JsonFiniteFloat(BitConverter.ToSingle(acceleration, 0)) +
                    ",\"Object1050\":\"" + Hex(BitConverter.ToUInt64(extension, 0x14)) +
                    "\",\"Byte1060\":" + extension[0x24] + ",\"Float1064\":" + JsonFiniteFloat(BitConverter.ToSingle(extension, 0x28)) +
                    ",\"FinalMaxSpeedAccepted\":false}";
            }
            movementHeaderHex = HexBytes(new ArraySegment<byte>(component, 0, 0x28).ToArray());
            flags9A = component[0x9a]; mode241 = component[0x241]; custom242 = component[0x242];
            if (TryRead(handle, BitConverter.ToUInt64(component, 0x10), classHeader, classHeader.Length, out read) && read == classHeader.Length)
                TryReadNativeFName(handle, moduleStart, BitConverter.ToUInt64(classHeader, 0x18), out movementClass);
        }
        byte[] stateHeader = new byte[0x168], pointer = new byte[8];
        ulong statePredicate = 0, stateContainerGetter = 0, pawnStatePredicate = 0, pawnStateContainerGetter = 0;
        ulong pawnStateTable = BitConverter.ToUInt64(body, 0x6d0);
        byte[] interfaceSlots = new byte[0x20];
        if (pawnStateTable >= moduleStart && pawnStateTable + 0x20 <= moduleEnd &&
            TryRead(handle, pawnStateTable, interfaceSlots, interfaceSlots.Length, out read) && read == interfaceSlots.Length)
        {
            pawnStateContainerGetter = BitConverter.ToUInt64(interfaceSlots, 0x10);
            pawnStatePredicate = BitConverter.ToUInt64(interfaceSlots, 0x18);
        }
        if (stateOwner >= 0x10000 && TryRead(handle, stateOwner, stateHeader, stateHeader.Length, out read) && read == stateHeader.Length &&
            BitConverter.ToUInt64(stateHeader, 0) >= moduleStart && BitConverter.ToUInt64(stateHeader, 0) < moduleEnd)
        {
            if (TryRead(handle, BitConverter.ToUInt64(stateHeader, 0x10), classHeader, classHeader.Length, out read) && read == classHeader.Length)
                TryReadNativeFName(handle, moduleStart, BitConverter.ToUInt64(classHeader, 0x18), out stateClass);
            ulong table = BitConverter.ToUInt64(stateHeader, 0x148);
            if (table >= moduleStart && table + 0x20 <= moduleEnd && TryRead(handle, table, interfaceSlots, interfaceSlots.Length, out read) && read == interfaceSlots.Length)
            {
                stateContainerGetter = BitConverter.ToUInt64(interfaceSlots, 0x10);
                statePredicate = BitConverter.ToUInt64(interfaceSlots, 0x18);
            }
        }
        return "{\"Status\":\"post_action_sample\",\"StoredMoveVectorHex\":\"" +
            HexBytes(new ArraySegment<byte>(body, 0x7d8, 16).ToArray()) +
            "\",\"CachedMoveVectorHex\":\"" + HexBytes(new ArraySegment<byte>(body, 0x7c8, 16).ToArray()) +
            "\",\"InputSyncByte7E8\":" + body[0x7e8] +
            ",\"PawnVtableRva\":\"" + Hex(BitConverter.ToUInt64(body, 0) - moduleStart) +
            "\",\"PawnVirtualTargets\":" + ReadVirtualTargetsEvidence(handle, BitConverter.ToUInt64(body, 0), new int[] { 0xa20, 0xa38, 0xa40, 0x738, 0x878, 0x8a0 }, moduleStart, moduleEnd) +
            ",\"MovementOwner188\":\"" + Hex(movementOwner) + "\",\"MovementOwnerMatchesPawn\":" + (movementTable == 0 ? "null" : movementOwner == pawn ? "true" : "false") +
            ",\"MovementFieldC0\":\"" + Hex(movementFieldC0) +
            "\",\"MovementVirtualTargets\":" + ReadVirtualTargetsEvidence(handle, movementTable, new int[] { 0x608, 0x610, 0x618, 0x4e8, 0x780, 0xc80, 0xc88, 0xc90 }, moduleStart, moduleEnd) +
            ",\"NativeSpeedFields\":" + speedFields +
            ",\"LastConsumedInputVectorHex\":\"" + HexBytes(new ArraySegment<byte>(body, 0x308, 24).ToArray()) +
            "\",\"PendingInputVectorHex\":\"" + HexBytes(new ArraySegment<byte>(body, 0x2f0, 24).ToArray()) +
            "\",\"CachedMovement328\":\"" + Hex(cachedMovement) + "\",\"Movement330\":\"" + Hex(movement) +
            "\",\"MovementClassName\":" + JsonName(movementClass) + ",\"MovementHeaderHex\":\"" + movementHeaderHex +
            "\",\"MovementFlagByte9A\":" + flags9A + ",\"MovementModeByte241\":" + mode241 +
            ",\"MovementCustomByte242\":" + custom242 + ",\"StateOwner780\":\"" + Hex(stateOwner) +
            "\",\"StateOwnerClassName\":" + JsonName(stateClass) + ",\"StatePredicateTarget\":\"" + Hex(statePredicate) +
            "\",\"StatePredicateTargetRva\":\"" + (statePredicate >= moduleStart && statePredicate < moduleEnd ? Hex(statePredicate - moduleStart) : "unknown") +
            "\",\"StateContainerGetterRva\":\"" + (stateContainerGetter >= moduleStart && stateContainerGetter < moduleEnd ? Hex(stateContainerGetter - moduleStart) : "unknown") +
            "\",\"PawnStatePredicateRva\":\"" + (pawnStatePredicate >= moduleStart && pawnStatePredicate < moduleEnd ? Hex(pawnStatePredicate - moduleStart) : "unknown") +
            "\",\"PawnStateContainerGetterRva\":\"" + (pawnStateContainerGetter >= moduleStart && pawnStateContainerGetter < moduleEnd ? Hex(pawnStateContainerGetter - moduleStart) : "unknown") +
            "\",\"CallbackExecutionAccepted\":false}";
    }

    public static System.Threading.Tasks.Task<string> SampleMoveActionAndRootAsync(
        int processId, ulong controller, ulong playerInput, ulong pawn, ulong root, ulong action, int milliseconds,
        bool includeInputTagSnapshots = false)
    {
        if (milliseconds < 500 || milliseconds > 2000)
            throw new ArgumentOutOfRangeException("milliseconds");
        if (System.Threading.Interlocked.CompareExchange(ref activeMoveSampler, 1, 0) != 0)
            throw new InvalidOperationException("A move sampler is already active");
        System.Threading.Volatile.Write(ref moveSamplerSamples, 0);
        // Pure observation on a worker thread. No native game functions/input.
        return System.Threading.Tasks.Task.Run(() =>
        {
            IntPtr handle = OpenProcess(0x1010, false, processId);
            try
            {
                if (handle == IntPtr.Zero) throw new System.ComponentModel.Win32Exception(Marshal.GetLastWin32Error());
                ulong moduleStart, moduleEnd;
                using (Process process = Process.GetProcessById(processId))
                {
                    moduleStart = (ulong)process.MainModule.BaseAddress.ToInt64();
                    moduleEnd = moduleStart + (ulong)process.MainModule.ModuleMemorySize;
                }
                List<string> samples = new List<string>(), tagSamples = new List<string>();
                ulong objectTable = 0; int objectCount = 0;
                if (includeInputTagSnapshots)
                {
                    byte[] countBytes = new byte[4]; int countRead;
                    objectTable = ReadUInt64(handle, moduleStart + 0xe230000);
                    if (!TryRead(handle, moduleStart + 0xe230008, countBytes, 4, out countRead) || countRead != 4)
                        throw new InvalidOperationException("Tag sampler object count unreadable");
                    objectCount = BitConverter.ToInt32(countBytes, 0);
                    if (objectTable < 0x10000 || objectCount < 0 || objectCount > 2000000)
                        throw new InvalidOperationException("Tag sampler object table bounds invalid");
                }
                long nextTagAt = 0;
                Stopwatch watch = Stopwatch.StartNew();
                while (watch.ElapsedMilliseconds < milliseconds)
                {
                    byte[] links = new byte[0x428], pawnRoot = new byte[8], location = new byte[24];
                    int read;
                    if (!TryRead(handle, controller, links, links.Length, out read) || read != links.Length ||
                        BitConverter.ToUInt64(links, 0x2e8) != pawn || BitConverter.ToUInt64(links, 0x350) != pawn ||
                        BitConverter.ToUInt64(links, 0x420) != playerInput ||
                        !TryRead(handle, pawn + 0x1b8, pawnRoot, 8, out read) || read != 8 || BitConverter.ToUInt64(pawnRoot, 0) != root ||
                        !TryRead(handle, root + 0x148, location, 24, out read) || read != 24)
                    {
                        samples.Add("{\"ElapsedMs\":" + watch.ElapsedMilliseconds + ",\"Status\":\"owned_graph_changed_or_unreadable\"}");
                        break;
                    }
                    samples.Add("{\"ElapsedMs\":" + watch.ElapsedMilliseconds +
                        ",\"Utc\":\"" + DateTime.UtcNow.ToString("o", CultureInfo.InvariantCulture) +
                        "\",\"RootLocationHex\":\"" + HexBytes(location) +
                        "\",\"CharacterMovement\":" + BuildPostActionMovementEvidence(handle, pawn, moduleStart, moduleEnd) +
                        ",\"ActionInstance\":" + BuildActionInstanceEvidence(handle, playerInput, action) + "}");
                    System.Threading.Interlocked.Increment(ref moveSamplerSamples);
                    if (includeInputTagSnapshots && watch.ElapsedMilliseconds >= nextTagAt)
                    {
                        string beginUtc = DateTime.UtcNow.ToString("o", CultureInfo.InvariantCulture);
                        string tags = BuildNativeInputStateEvidence(handle, pawn, moduleStart, moduleEnd, objectTable, objectCount);
                        tagSamples.Add("{\"BeginUtc\":\"" + beginUtc + "\",\"EndUtc\":\"" + DateTime.UtcNow.ToString("o", CultureInfo.InvariantCulture) +
                            "\",\"Evidence\":" + tags + "}");
                        // Rate limit after completion; no catch-up loop and no per-10ms tag traversal.
                        nextTagAt = watch.ElapsedMilliseconds + 100;
                    }
                    System.Threading.Thread.Sleep(10);
                }
                return "{\"Samples\":[" + string.Join(",", samples) +
                    "],\"InputTagSnapshots\":[" + string.Join(",", tagSamples) +
                    "],\"InputDeliveredBySampler\":false,\"MovementAccepted\":false}";
            }
            finally { if (handle != IntPtr.Zero) CloseHandle(handle); System.Threading.Volatile.Write(ref activeMoveSampler, 0); }
        });
    }

    private static string JsonFiniteFloat(float value)
    {
        return float.IsNaN(value) || float.IsInfinity(value) ? "null" :
            value.ToString("R", System.Globalization.CultureInfo.InvariantCulture);
    }

    private static string BuildActionInstanceEvidence(IntPtr handle, ulong playerInput, ulong action)
    {
        // Native5260E00 hash and52511C0 chain, not a guessed sparse-slot scan.
        ulong map = playerInput + 0x598;
        byte[] header = new byte[0x50];
        int read;
        if (!TryRead(handle, map, header, header.Length, out read) || read != header.Length)
            return "{\"Status\":\"instance_map_unreadable\"}";
        int count = BitConverter.ToInt32(header, 8), capacity = BitConverter.ToInt32(header, 12);
        int free = BitConverter.ToInt32(header, 0x34), hashSize = BitConverter.ToInt32(header, 0x48);
        ulong data = BitConverter.ToUInt64(header, 0), hashData = BitConverter.ToUInt64(header, 0x40);
        if (count < 0 || count > 4096 || capacity < count || capacity > 65536 || free < 0 || free > count)
            return "{\"Status\":\"instance_map_bounds_invalid\"}";
        string status = "instance_not_in_native_hash_chain", record = "";
        if (count != free)
        {
            if (data < 0x10000 || hashSize <= 0 || hashSize > 65536 || (hashSize & (hashSize - 1)) != 0)
                return "{\"Status\":\"instance_hash_bounds_invalid\"}";
            ulong hash;
            uint folded;
            unchecked
            {
                hash = action; hash ^= hash >> 33; hash *= 0xff51afd7ed558ccdUL;
                hash ^= hash >> 33; hash *= 0xc4ceb9fe1a85ec53UL; hash ^= hash >> 33;
                folded = (uint)hash + (uint)(hash >> 32) * 23U;
            }
            if (hashData == 0) hashData = map + 0x38;
            if (hashData < 0x10000 || (hashData == map + 0x38 && hashSize > 2))
                return "{\"Status\":\"instance_hash_storage_unproven\"}";
            byte[] bucket = new byte[4];
            if (!TryRead(handle, hashData + (ulong)(folded & (uint)(hashSize - 1)) * 4, bucket, 4, out read) || read != 4)
                return "{\"Status\":\"instance_hash_bucket_unreadable\"}";
            int index = BitConverter.ToInt32(bucket, 0);
            HashSet<int> visited = new HashSet<int>();
            while (index != -1)
            {
                if (index < 0 || index >= count || !visited.Add(index))
                    return "{\"Status\":\"instance_hash_chain_invalid_or_changed\"}";
                byte[] entry = new byte[0x70];
                if (!TryRead(handle, data + (ulong)index * 0x70, entry, entry.Length, out read) || read != entry.Length)
                    return "{\"Status\":\"instance_hash_entry_unreadable\"}";
                if (BitConverter.ToUInt64(entry, 0) == action)
                {
                    if (BitConverter.ToUInt64(entry, 8) != action)
                        return "{\"Status\":\"instance_source_action_mismatch\"}";
                    status = "native_hash_chain_instance_snapshot";
                    record = ",\"Index\":" + index + ",\"TriggerEventByte\":" + entry[0x1b] +
                        ",\"LastTriggeredWorldTime\":" + JsonFiniteFloat(BitConverter.ToSingle(entry, 0x1c)) +
                        ",\"ElapsedProcessedTime\":" + JsonFiniteFloat(BitConverter.ToSingle(entry, 0x60)) +
                        ",\"ElapsedTriggeredTime\":" + JsonFiniteFloat(BitConverter.ToSingle(entry, 0x64)) +
                        ",\"EntryHex\":\"" + HexBytes(entry) + "\"";
                    break;
                }
                index = BitConverter.ToInt32(entry, 0x68);
            }
        }
        byte[] after = new byte[0x50];
        if (!TryRead(handle, map, after, after.Length, out read) || read != after.Length || HexBytes(after) != HexBytes(header))
            return "{\"Status\":\"instance_map_header_changed\"}";
        return "{\"Status\":\"" + status + "\",\"Action\":\"" + Hex(action) +
            "\",\"RuntimeEventAccepted\":false,\"SparseCount\":" + count + ",\"FreeCount\":" + free +
            ",\"HashSize\":" + hashSize + record + "}";
    }

    private static bool IsClassOrSubclassOf(
        IntPtr handle,
        ulong classPointer,
        ulong baseClass,
        ulong moduleStart,
        ulong moduleEnd,
        int remainingDepth)
    {
        if (classPointer == baseClass) return true;
        if (remainingDepth <= 0 || classPointer < 0x10000 ||
            classPointer >= moduleStart && classPointer < moduleEnd)
        {
            return false;
        }

        byte[] classHeader = new byte[0x40];
        int read;
        if (!TryRead(handle, classPointer, classHeader, classHeader.Length, out read) ||
            read < classHeader.Length)
        {
            return false;
        }
        ulong classVtable = BitConverter.ToUInt64(classHeader, 0);
        if (classVtable < moduleStart || classVtable >= moduleEnd) return false;

        // UStruct::SuperStruct follows UField::Next in this UE build.
        ulong superPointer = BitConverter.ToUInt64(classHeader, 0x30);
        if (superPointer == 0) return false;
        return IsClassOrSubclassOf(
            handle,
            superPointer,
            baseClass,
            moduleStart,
            moduleEnd,
            remainingDepth - 1);
    }

    private static int ScoreChunkItems(
        IntPtr handle,
        byte[] bytes,
        int length,
        int stride,
        ulong moduleStart,
        ulong moduleEnd)
    {
        int score = 0;
        for (int offset = 0; offset <= length - stride; offset += stride)
        {
            ulong objectAddress = BitConverter.ToUInt64(bytes, offset);
            if (objectAddress < 0x10000 ||
                objectAddress >= moduleStart && objectAddress < moduleEnd)
            {
                continue;
            }
            byte[] header = new byte[ObjectHeaderSize];
            int read;
            if (!TryRead(handle, objectAddress, header, header.Length, out read) ||
                read != header.Length)
            {
                continue;
            }
            ulong vtable = BitConverter.ToUInt64(header, 0);
            if (vtable >= moduleStart && vtable < moduleEnd) score++;
        }
        return score;
    }

    private static List<string> BuildObjectEvidenceList(
        IntPtr handle,
        SortedSet<ulong> objects,
        ulong expectedClass,
        ulong moduleStart,
        ulong moduleEnd,
        ulong player)
    {
        List<string> result = new List<string>();
        foreach (ulong item in objects) {
            result.Add(BuildObjectEvidence(handle, item, expectedClass, moduleStart, moduleEnd, player));
        }
        return result;
    }

    private static void CollectObjectCandidates(
        IntPtr handle,
        byte[] bytes,
        int length,
        ulong subsystemClass,
        ulong mappingContextClass,
        ulong moduleStart,
        ulong moduleEnd,
        SortedSet<ulong> subsystemObjects,
        SortedSet<ulong> mappingContextObjects,
        Queue<Tuple<ulong, int, string>> queue,
        int depth)
    {
        for (int offset = 0; offset <= length - 8; offset += 8)
        {
            ulong candidate = BitConverter.ToUInt64(bytes, offset);
            if (candidate < 0x10000 || candidate >= moduleStart && candidate < moduleEnd) continue;

            byte[] header = new byte[ObjectHeaderSize];
            int read;
            if (!TryRead(handle, candidate, header, header.Length, out read) || read != header.Length) continue;
            ulong vtable = BitConverter.ToUInt64(header, 0);
            if (vtable < moduleStart || vtable >= moduleEnd) continue;

            ulong classPointer = BitConverter.ToUInt64(header, 0x10);
            if (classPointer == subsystemClass) {
                subsystemObjects.Add(candidate);
            } else if (classPointer == mappingContextClass) {
                mappingContextObjects.Add(candidate);
            } else if (depth < 2 && queue.Count < 512) {
                queue.Enqueue(Tuple.Create(candidate, depth + 1, "object_pointer_" + offset.ToString("x")));
            }
        }
    }

    private static string BuildObjectEvidence(
        IntPtr handle,
        ulong objectAddress,
        ulong expectedClass,
        ulong moduleStart,
        ulong moduleEnd,
        ulong player)
    {
        byte[] header = new byte[ObjectHeaderSize];
        int read;
        if (!TryRead(handle, objectAddress, header, header.Length, out read) || read != header.Length) {
            return "{\"Address\":\"" + Hex(objectAddress) + "\",\"Readable\":false}";
        }

        ulong vtable = BitConverter.ToUInt64(header, 0);
        ulong classPointer = BitConverter.ToUInt64(header, 0x10);
        ulong name = BitConverter.ToUInt64(header, 0x18);
        ulong outer = BitConverter.ToUInt64(header, 0x20);
        return
            "{\"Address\":\"" + Hex(objectAddress) +
            "\",\"Readable\":true" +
            ",\"Vtable\":\"" + Hex(vtable) +
            "\",\"VtableInModule\":" + (vtable >= moduleStart && vtable < moduleEnd ? "true" : "false") +
            ",\"ClassPointer\":\"" + Hex(classPointer) +
            "\",\"ClassMatches\":" + (classPointer == expectedClass ? "true" : "false") +
            ",\"NameRaw\":\"" + Hex(name) +
            "\",\"NameLow16\":" + (name & 0xffff) +
            ",\"Outer\":\"" + Hex(outer) +
            "\",\"OuterIsPlayer\":" + (outer == player ? "true" : "false") +
            "}";
    }

    private static string BuildInputMappingContextEvidence(
        IntPtr handle,
        ulong objectAddress,
        ulong moduleStart,
        ulong moduleEnd)
    {
        byte[] body = new byte[0x400];
        int read;
        if (!TryRead(handle, objectAddress, body, body.Length, out read) || read < ObjectHeaderSize)
        {
            return "{\"Address\":\"" + Hex(objectAddress) + "\",\"Readable\":false}";
        }

        List<string> pointerReferences = new List<string>();
        for (int offset = ObjectHeaderSize; offset <= read - 8; offset += 8)
        {
            ulong candidate = BitConverter.ToUInt64(body, offset);
            if (candidate < 0x10000 ||
                candidate >= moduleStart && candidate < moduleEnd)
            {
                continue;
            }

            byte[] header = new byte[ObjectHeaderSize];
            int headerRead;
            if (!TryRead(handle, candidate, header, header.Length, out headerRead) ||
                headerRead != header.Length)
            {
                continue;
            }
            ulong vtable = BitConverter.ToUInt64(header, 0);
            if (vtable < moduleStart || vtable >= moduleEnd) continue;
            pointerReferences.Add(
                "{\"Offset\":" + offset +
                ",\"Object\":\"" + Hex(candidate) +
                "\",\"ClassPointer\":\"" + Hex(BitConverter.ToUInt64(header, 0x10)) +
                "\",\"NameRaw\":\"" + Hex(BitConverter.ToUInt64(header, 0x18)) +
                "\",\"NameLow32\":" +
                (BitConverter.ToUInt64(header, 0x18) & 0xffffffffUL) +
                ",\"Outer\":\"" + Hex(BitConverter.ToUInt64(header, 0x20)) + "\"}");
        }

        List<string> arrayCandidates = new List<string>();
        for (int offset = ObjectHeaderSize; offset <= read - 16; offset += 8)
        {
            ulong data = BitConverter.ToUInt64(body, offset);
            int count = BitConverter.ToInt32(body, offset + 8);
            int capacity = BitConverter.ToInt32(body, offset + 12);
            if (data < 0x10000 || count < 0 || count > 4096 ||
                capacity < count || capacity > 4096)
            {
                continue;
            }

            byte[] preview = new byte[0x200];
            int previewRead;
            if (!TryRead(handle, data, preview, preview.Length, out previewRead) ||
                previewRead == 0)
            {
                continue;
            }
            arrayCandidates.Add(
                "{\"Offset\":" + offset +
                ",\"Data\":\"" + Hex(data) +
                "\",\"Count\":" + count +
                ",\"Capacity\":" + capacity +
                ",\"PreviewHex\":\"" +
                HexBytes(new ArraySegment<byte>(preview, 0, previewRead).ToArray()) + "\"}");
            if (arrayCandidates.Count >= 8) break;
        }

        return
            "{\"Address\":\"" + Hex(objectAddress) +
            "\",\"ClassPointer\":\"" + Hex(BitConverter.ToUInt64(body, 0x10)) +
            "\",\"NameRaw\":\"" + Hex(BitConverter.ToUInt64(body, 0x18)) +
            "\",\"Outer\":\"" + Hex(BitConverter.ToUInt64(body, 0x20)) +
            "\",\"BodyRead\":" + read +
            ",\"BodyHex\":\"" + HexBytes(body) +
            "\",\"PointerReferences\":[" + string.Join(",", pointerReferences) + "]" +
            ",\"ArrayCandidates\":[" + string.Join(",", arrayCandidates) + "]" +
            ",\"ClassEvidence\":" +
            BuildClassEvidence(
                handle,
                BitConverter.ToUInt64(body, 0x10),
                moduleStart,
                moduleEnd) + "}";
    }

    private static string BuildDefaultKeyMappingEvidence(
        IntPtr handle, ulong objectAddress, byte[] body, ulong moduleStart, ulong moduleEnd, bool effective = false)
    {
        // Native registration trees (093): DefaultKeyMappings+38, record50,
        // Action+20 and Key.KeyName+28. This is not the effective resolved map.
        byte[] canonicalBytes = new byte[8];
        int read;
        if (!effective && (!TryRead(handle, moduleStart + 0xe3ea108, canonicalBytes, 8, out read) || read != 8 ||
            BitConverter.ToUInt64(body, 0x10) != BitConverter.ToUInt64(canonicalBytes, 0)))
            return "{\"Status\":\"mapping_context_class_unproven\"}";
        string contextName, noneName;
        if (!TryReadNativeFName(handle, moduleStart, 0, out noneName) || noneName != "None" ||
            !TryReadNativeFName(handle, moduleStart, BitConverter.ToUInt64(body, 0x18), out contextName))
            return "{\"Status\":\"context_name_unproven\"}";
        int fieldOffset = effective ? 0x6d8 : 0x38;
        ulong data = BitConverter.ToUInt64(body, fieldOffset);
        int count = BitConverter.ToInt32(body, fieldOffset + 8), capacity = BitConverter.ToInt32(body, fieldOffset + 12);
        if (count < 0 || count > (effective ? 512 : 256) || capacity < count || capacity > 4096 || (count > 0 && data < 0x10000))
            return "{\"Status\":\"default_mapping_bounds_invalid\"}";
        List<string> mappings = new List<string>();
        for (int i = 0; i < count; i++)
        {
            byte[] record = new byte[0x50];
            if (!TryRead(handle, data + (ulong)i * 0x50, record, record.Length, out read) || read != record.Length)
                return "{\"Status\":\"default_mapping_unreadable\"}";
            string keyName;
            TryReadNativeFName(handle, moduleStart, BitConverter.ToUInt64(record, 0x28), out keyName);
            mappings.Add("{\"Index\":" + i + ",\"KeyName\":" + JsonName(keyName) +
                ",\"Action\":\"" + Hex(BitConverter.ToUInt64(record, 0x20)) +
                "\",\"TriggerCount\":" + BitConverter.ToInt32(record, 8) +
                ",\"ModifierCount\":" + BitConverter.ToInt32(record, 0x18) +
                ",\"RecordHex\":\"" + HexBytes(record) + "\"}");
        }
        byte[] after = new byte[16];
        if (!TryRead(handle, objectAddress + (ulong)fieldOffset, after, 16, out read) || read != 16 ||
            BitConverter.ToUInt64(after, 0) != data || BitConverter.ToInt32(after, 8) != count ||
            BitConverter.ToInt32(after, 12) != capacity)
            return "{\"Status\":\"default_mapping_container_changed\"}";
        return "{\"Status\":\"" + (effective ? "effective_mapping_candidate_snapshot" : "default_mapping_snapshot") +
            "\",\"SourceField\":\"" + (effective ? "EnhancedActionMappings" : "DefaultKeyMappings") +
            "\",\"ContextName\":" + JsonName(contextName) +
            ",\"Count\":" + count + ",\"Mappings\":[" + string.Join(",", mappings) +
            "],\"EffectiveMappingAccepted\":false}";
    }

    private static string BuildEffectiveMappingEvidence(IntPtr handle, ulong playerInput, ulong moduleStart, ulong moduleEnd)
    {
        byte[] body = new byte[0x6e8], classHeader = new byte[0x28];
        int read;
        string className;
        if (!TryRead(handle, playerInput, body, body.Length, out read) || read != body.Length ||
            BitConverter.ToUInt64(body, 0) < moduleStart || BitConverter.ToUInt64(body, 0) >= moduleEnd ||
            !TryRead(handle, BitConverter.ToUInt64(body, 0x10), classHeader, classHeader.Length, out read) || read != classHeader.Length ||
            !TryReadNativeFName(handle, moduleStart, BitConverter.ToUInt64(classHeader, 0x18), out className) ||
            className != "DCEnhancedPlayerInput")
            return "{\"Status\":\"player_input_identity_unproven\"}";
        // Native EnhancedPlayerInput descriptor+6D8 (108). Keep this a candidate
        // until inheritance/layout and the actual runtime records are reviewed.
        return BuildDefaultKeyMappingEvidence(handle, playerInput, body, moduleStart, moduleEnd, true);
    }

    private static string BuildActiveMappingContextEvidence(
        IntPtr handle,
        ulong objectAddress,
        ulong moduleStart,
        ulong moduleEnd)
    {
        byte[] body = new byte[0x200];
        int read;
        if (!TryRead(handle, objectAddress, body, body.Length, out read) || read < 0x100)
        {
            return "{\"Address\":\"" + Hex(objectAddress) + "\",\"Readable\":false}";
        }

        List<string> arrays = new List<string>();
        for (int offset = ObjectHeaderSize; offset <= read - 16; offset += 8)
        {
            ulong data = BitConverter.ToUInt64(body, offset);
            int count = BitConverter.ToInt32(body, offset + 8);
            int capacity = BitConverter.ToInt32(body, offset + 12);
            if (data < 0x10000 || count < 0 || count > 256 ||
                capacity < count || capacity > 4096)
            {
                continue;
            }

            int requested = Math.Min(0x4000, Math.Max(0x40, Math.Min(capacity, 256) * 0xA0));
            byte[] preview = new byte[requested];
            int previewRead;
            if (!TryRead(handle, data, preview, preview.Length, out previewRead) ||
                previewRead == 0)
            {
                continue;
            }
            arrays.Add(
                "{\"Offset\":" + offset +
                ",\"Data\":\"" + Hex(data) +
                "\",\"Count\":" + count +
                ",\"Capacity\":" + capacity +
                ",\"PreviewHex\":\"" +
                HexBytes(new ArraySegment<byte>(preview, 0, previewRead).ToArray()) + "\"}");
            if (arrays.Count >= 8) break;
        }

        return
            "{\"Address\":\"" + Hex(objectAddress) +
            "\",\"ClassPointer\":\"" + Hex(BitConverter.ToUInt64(body, 0x10)) +
            "\",\"NameRaw\":\"" + Hex(BitConverter.ToUInt64(body, 0x18)) +
            "\",\"Outer\":\"" + Hex(BitConverter.ToUInt64(body, 0x20)) +
            "\",\"BodyHex\":\"" + HexBytes(body) +
            "\",\"DefaultMappingEvidence\":" + BuildDefaultKeyMappingEvidence(handle, objectAddress, body, moduleStart, moduleEnd) +
            ",\"ArrayCandidates\":[" + string.Join(",", arrays) + "]}";
    }

    private static string BuildClassEvidence(
        IntPtr handle,
        ulong classPointer,
        ulong moduleStart,
        ulong moduleEnd)
    {
        if (classPointer < 0x10000 ||
            classPointer >= moduleStart && classPointer < moduleEnd)
        {
            return "null";
        }

        byte[] classBody = new byte[0x100];
        int read;
        if (!TryRead(handle, classPointer, classBody, classBody.Length, out read) ||
            read < 0x80)
        {
            return "{\"Address\":\"" + Hex(classPointer) + "\",\"Readable\":false}";
        }

        ulong superStruct = BitConverter.ToUInt64(classBody, 0x30);
        ulong children = BitConverter.ToUInt64(classBody, 0x38);
        ulong childProperties = BitConverter.ToUInt64(classBody, 0x40);
        return
            "{\"Address\":\"" + Hex(classPointer) +
            "\",\"NameRaw\":\"" + Hex(BitConverter.ToUInt64(classBody, 0x18)) +
            "\",\"Outer\":\"" + Hex(BitConverter.ToUInt64(classBody, 0x20)) +
            "\",\"SuperStruct\":\"" + Hex(superStruct) +
            "\",\"Children\":\"" + Hex(children) +
            "\",\"ChildProperties\":\"" + Hex(childProperties) +
            "\",\"ClassBodyHex\":\"" + HexBytes(classBody) +
            "\",\"UFieldChildren\":" +
            BuildUFieldChain(handle, children, 32) +
            ",\"FFieldProperties\":" +
            BuildFFieldChain(handle, childProperties, 64) + "}";
    }

    private static string BuildUFieldChain(IntPtr handle, ulong first, int limit)
    {
        List<string> nodes = new List<string>();
        SortedSet<ulong> seen = new SortedSet<ulong>();
        ulong current = first;
        while (current >= 0x10000 && nodes.Count < limit && seen.Add(current))
        {
            byte[] body = new byte[0x80];
            int read;
            if (!TryRead(handle, current, body, body.Length, out read) || read < 0x40)
            {
                nodes.Add("{\"Address\":\"" + Hex(current) + "\",\"Readable\":false}");
                break;
            }
            ulong next = BitConverter.ToUInt64(body, 0x28);
            nodes.Add(
                "{\"Address\":\"" + Hex(current) +
                "\",\"Next\":\"" + Hex(next) +
                "\",\"NameRaw\":\"" + Hex(BitConverter.ToUInt64(body, 0x18)) +
                "\",\"ClassPointer\":\"" + Hex(BitConverter.ToUInt64(body, 0x10)) +
                "\",\"BodyHex\":\"" + HexBytes(body) + "\"}");
            current = next;
        }
        return "[" + string.Join(",", nodes) + "]";
    }

    private static string BuildFFieldChain(IntPtr handle, ulong first, int limit)
    {
        List<string> nodes = new List<string>();
        SortedSet<ulong> seen = new SortedSet<ulong>();
        ulong current = first;
        while (current >= 0x10000 && nodes.Count < limit && seen.Add(current))
        {
            byte[] body = new byte[0x80];
            int read;
            if (!TryRead(handle, current, body, body.Length, out read) || read < 0x40)
            {
                nodes.Add("{\"Address\":\"" + Hex(current) + "\",\"Readable\":false}");
                break;
            }
            ulong next = BitConverter.ToUInt64(body, 0x20);
            nodes.Add(
                "{\"Address\":\"" + Hex(current) +
                "\",\"Next\":\"" + Hex(next) +
                "\",\"NameRaw\":\"" + Hex(BitConverter.ToUInt64(body, 0x28)) +
                "\",\"BodyHex\":\"" + HexBytes(body) + "\"}");
            current = next;
        }
        return "[" + string.Join(",", nodes) + "]";
    }

    private static string ExtractJsonString(string json, string property)
    {
        string marker = "\"" + property + "\":\"";
        int start = json.IndexOf(marker, StringComparison.Ordinal);
        if (start < 0) throw new InvalidOperationException("Missing JSON property " + property);
        start += marker.Length;
        int end = json.IndexOf('"', start);
        if (end < 0) throw new InvalidOperationException("Unterminated JSON property " + property);
        return json.Substring(start, end - start);
    }
}

