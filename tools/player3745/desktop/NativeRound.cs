using System.Diagnostics;
using System.Globalization;
using System.Text.Json;

// Use only the client started in this session. A new process ID or game
// revision cannot be adopted even if the previous client has just exited.
internal sealed class NativeRound
{
    private readonly Process game;
    private readonly long ticks;
    private readonly string input;
    private readonly int imageBytes;
    private ulong nonce;

    internal NativeRound(Process owned, string directory)
    {
        game = owned;
        ticks = game.StartTime.ToUniversalTime().Ticks;
        input = Path.Combine(directory, "native-current-input.bin");
        imageBytes = game.MainModule?.ModuleMemorySize ?? throw new IOException();
        if (imageBytes <= 0) throw new IOException();
    }

    internal static byte[] PreparePayload(JsonElement role, ulong nonce)
    {
        var slots = role.GetProperty("equips").EnumerateArray().OrderBy(x => x.GetProperty("index").GetInt32()).ToArray();
        int[] indices = slots.Select(x => x.GetProperty("index").GetInt32()).ToArray();
        string[] ids = slots.Select(x => x.TryGetProperty("equipId",out var id) ? id.GetString() ?? "" : "").ToArray();
        if (slots.Length != 6 || slots.Where((x,i) => indices[i] != i+1 || x.GetProperty("type").GetInt32() != (i<4?1:2)).Any())
            throw new InvalidDataException();
        return SelectedRoleRecord748.LoadoutPayload(nonce, role.GetProperty("gender").GetUInt32(),
            Convert.FromHexString(role.GetProperty("wire44Hex").GetString()!), role.GetProperty("items").GetArrayLength(),
            indices,ids);
    }

    private object Publish(JsonElement value)
    {
        if (nonce != 0 || File.Exists(input)) throw new InvalidOperationException();
        nonce = ulong.Parse(value.GetProperty("nonce").GetString()!, NumberStyles.None, CultureInfo.InvariantCulture);
        var role = value.GetProperty("armed");
        var payload = PreparePayload(role,nonce);
        string[] names = { "accountId","nickname","characterId","classId" };
        string hash=SelectedRoleRecord748.PublishTutorialRouteForStart3053(game.Id,ticks,nonce,
            role.GetProperty("level").GetUInt32(), role.GetProperty("characterRevision").GetUInt64(),
            names.Select(key=>role.GetProperty(key).GetString()!).ToArray(),payload,input);
        return new {hash};
    }

    private object Source(ulong minimum)
    {
        byte[] trace;
        try {trace=SelectedRoleRecord748.ReadTutorialTrace3032(game.Id,ticks);}
        catch(Exception e) when(e.Message.Contains("trace changing",StringComparison.OrdinalIgnoreCase))
        { return new {pending=true}; }
        var status=BitConverter.ToUInt64(trace,32);
        var generation=BitConverter.ToUInt64(trace,88);
        if(status is 2 or 3 or 4 or 5 or 70) throw new InvalidDataException();
        if(generation<minimum || status!=6 || BitConverter.ToUInt64(trace,64)!=1) return new {pending=true};
        var source=TutorialSnapshotReader3035.ReadSource3053(game.Id,ticks,nonce);
        if (Convert.ToUInt64(source["generation"])!=generation) throw new InvalidDataException();
        return source;
    }

    private object Entry()
    {
        var snapshot=TutorialSnapshotReader3035.ReadSnapshot(game.Id,ticks,nonce,false);
        if(!Convert.ToBoolean(snapshot["complete"])) return new {snapshot};
        var initialization=TutorialSnapshotReader3035.ReadInitialization3044(game.Id,ticks,nonce);
        if(!Convert.ToBoolean(initialization["complete"])) return new {snapshot,initialization};
        var pawn=ulong.Parse(((string)snapshot["pawn"]).AsSpan(2),NumberStyles.HexNumber,CultureInfo.InvariantCulture);
        var possessed=(bool)SelectedRoleRecord748.WithTutorialSnapshotReader3032(game.Id,ticks,(h,b)=>
            DndRuntimeInputGraphScanner.CheckLocalController(h,b,checked(b+(ulong)imageBytes),pawn));
        return new {snapshot,initialization,possessed};
    }

    internal object Request(JsonElement request)
    {
        if (game.HasExited) throw new EndOfStreamException();
        return request.GetProperty("command").GetString() switch
        {
            "publish" => Publish(request),
            "source" when nonce != 0 => Source(request.GetProperty("generation").GetUInt64()),
            "entry" when nonce != 0 => Entry(),
            "final" when nonce != 0 => TutorialSnapshotReader3035.ReadSnapshot(game.Id,ticks,nonce,true),
            _ => throw new InvalidDataException()
        };
    }
}
