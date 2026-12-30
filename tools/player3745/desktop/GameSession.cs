using System.Diagnostics;
using System.Globalization;
using System.IO.Pipes;
using System.Runtime.InteropServices;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using Microsoft.Win32.SafeHandles;

internal sealed class GameSession
{
    private static readonly string Root=Path.GetFullPath(Path.Combine(AppContext.BaseDirectory,".."));
    internal static string GamePath => At("Client/DungeonCrawler/Binaries/Win64/DungeonCrawler.exe");
    internal static string RunsRoot => At("Data/runtime/runs");
    private static string UserDirectory => At("Data/runtime/lower-floor-3744/client-profile");
    private static string At(string relative)
    {
        var full = Path.GetFullPath(Path.Combine(Root,relative));
        if (!full.StartsWith(Path.TrimEndingDirectorySeparator(Root)+Path.DirectorySeparatorChar,StringComparison.OrdinalIgnoreCase))
            throw new InvalidDataException();
        return full;
    }
    private static string Token() => Convert.ToHexString(RandomNumberGenerator.GetBytes(32)).ToLowerInvariant();

    [DllImport("kernel32.dll", SetLastError=true)]
    private static extern bool GetNamedPipeClientProcessId(SafePipeHandle pipe, out uint pid);

    private static void CheckPath(string full)
    {
        for(string? s=full; s!=null && !s.Equals(Root,StringComparison.OrdinalIgnoreCase); s=Path.GetDirectoryName(s)) {
            var attrs=File.GetAttributes(s);
            if ((attrs & FileAttributes.ReparsePoint)!=0) throw new PlayerNotice("请把游戏完整解压到一个本地文件夹。");
        }
    }
    private static string Folder(string full)
    {
        Directory.CreateDirectory(full);
        CheckPath(full);
        return full;
    }

    internal void Verify() => Verify(true,CancellationToken.None);
    private static void Verify(bool all,CancellationToken token)
    {
        foreach(var file in Content.Files) {
            token.ThrowIfCancellationRequested();
            string target=At(file.Name);
            var info=new FileInfo(target);
            if (!info.Exists || info.Length!=file.Bytes) throw new PlayerNotice("游戏文件不完整，请重新解压后再试。");
            CheckPath(target);
            if (all || file.Critical) {
                using var stream=new FileStream(target,FileMode.Open,FileAccess.Read,FileShare.Read,1024*128,FileOptions.SequentialScan);
                if(!Convert.ToHexString(SHA256.HashData(stream)).Equals(file.Hash,StringComparison.OrdinalIgnoreCase))
                    throw new PlayerNotice("游戏文件与本版本不一致，请解压到空文件夹。");
            }
        }
        if (Path.Combine(RunsRoot,"InventoryRoundtrip-00000000-000000000","native-current-input.bin").Length>258)
            throw new PlayerNotice("安装路径过长，请将游戏移到离盘符更近的文件夹。");
    }

    private static ProcessStartInfo StartInfo(string executable,string directory)
    {
        var start=new ProcessStartInfo(executable) {UseShellExecute=false,WorkingDirectory=directory};
        foreach(var key in start.Environment.Keys.Where(k=>k.StartsWith("DND_",StringComparison.OrdinalIgnoreCase)||
            k.StartsWith("NODE_",StringComparison.OrdinalIgnoreCase)||k.StartsWith("AGONES_",StringComparison.OrdinalIgnoreCase)||
            k.StartsWith("ADVENTURE_",StringComparison.OrdinalIgnoreCase)).ToList()) start.Environment.Remove(key);
        start.Environment["DND_LOCAL_FLOOR_CANDIDATE"]="3744";
        start.Environment["DND_LOCAL_HIGHROLLER_ENTRY_3713"]="1";
        start.Environment["DND_LOCAL_AFFIX_REWORK_3711"]="1";
        start.Environment["DND_LOCAL_CRAFT_STONES_3712"]="1";
        return start;
    }

    private static async Task<JsonElement> Receive(StreamReader reader,CancellationToken token)
    {
        var line=await reader.ReadLineAsync(token) ?? throw new EndOfStreamException();
        if (line.Length>4*1024*1024) throw new InvalidDataException();
        using var parsed=JsonDocument.Parse(line);
        var value=parsed.RootElement.Clone();
        if (value.GetProperty("command").GetString()=="error")
            throw new PlayerNotice(value.GetProperty("code").GetString() switch {
                "busy" => "已有游戏正在运行，或本地端口正忙。请关闭其他游戏窗口后重试。",
                "storage" => "无法读取本地存档。请检查游戏文件夹的写入权限和可用空间。",
                "game" => "本次冒险未能正常结算，请重新打开游戏检查存档。",
                _ => "本地服务未能启动，请关闭其他游戏窗口后重试。"
            });
        return value;
    }

    private static async Task Loop(Process game,string session,StreamReader input,StreamWriter output,CancellationToken token)
    {
        NativeRound? round=null;
        int next=1;
        while(!game.HasExited) {
            var query=await Receive(input,token);
            if(query.GetProperty("id").GetInt32()!=next) throw new InvalidDataException();
            object result;
            var selecting = query.GetProperty("command").GetString()=="publish";
            try {
                round??=new NativeRound(game,session);
                result=round.Request(query);
            } catch(IOException e) when(selecting && e.Message.Contains("mismatch",StringComparison.OrdinalIgnoreCase)) {
                throw new PlayerNotice("进入大厅前的版本检查未通过。请确认启动器和游戏文件来自同一版本。");
            } catch(Exception e) when(selecting && e is InvalidDataException or ArgumentException or FormatException or KeyNotFoundException or JsonException) {
                throw new PlayerNotice("无法读取角色的装备或技能信息。请关闭窗口后重新打开游戏，无需重新创建角色。");
            } catch(Exception e) when(selecting && e is IOException or UnauthorizedAccessException or System.ComponentModel.Win32Exception) {
                throw new PlayerNotice("角色信息未能传给游戏。请关闭窗口后重新打开游戏，再选择已有角色。");
            }
            await output.WriteLineAsync(JsonSerializer.Serialize(new {id=next,ok=true,result}));
            next++;
        }
    }

    internal async Task Run(Action<string,int> progress,CancellationToken cancellation)
    {
        using var one=new Mutex(false,@"Local\Dark_Solo_Adventure_18080",out bool first);
        if (!first) throw new PlayerNotice("游戏已在运行。");
        progress("正在检查游戏文件",8);
        Verify(false,cancellation);
        progress("正在准备本地存档",29);
        var data=Folder(At("Data"));
        Folder(RunsRoot);
        Folder(UserDirectory);
        var clock=DateTime.UtcNow;
        var sessionName="InventoryRoundtrip-"+clock.ToString("yyyyMMdd-HHmmssfff",CultureInfo.InvariantCulture);
        var worldName="FirewallStartup-"+clock.ToString("yyyyMMdd-HHmmss",CultureInfo.InvariantCulture);
        var session=Path.Combine(RunsRoot,sessionName);
        var world=Path.Combine(RunsRoot,worldName);
        if (Directory.Exists(session)||Directory.Exists(world)) throw new PlayerNotice("本地存档正忙，请稍后重试。");
        Folder(session);Folder(world);
        var key=Token();
        using var channel=new NamedPipeServerStream("Adventure_"+key,PipeDirection.InOut,1,PipeTransmissionMode.Byte,
            PipeOptions.CurrentUserOnly|PipeOptions.Asynchronous,65536,65536);
        using var group=new OwnedJob();
        var launch=StartInfo(At("Core/node.exe"),data);
        launch.Environment["ADVENTURE_SESSION"]=key;
        launch.CreateNoWindow=true;
        launch.RedirectStandardInput=launch.RedirectStandardOutput=launch.RedirectStandardError=true;
        launch.StandardInputEncoding=new UTF8Encoding(false);
        foreach(var flag in GameLibrary.Flags) launch.ArgumentList.Add(flag);
        progress("正在启动本地服务",42);
        cancellation.ThrowIfCancellationRequested();
        using var backend=Process.Start(launch) ?? throw new IOException();
        group.Add(backend);
        var stdout=backend.StandardOutput.BaseStream.CopyToAsync(Stream.Null);
        var stderr=backend.StandardError.BaseStream.CopyToAsync(Stream.Null);
        Process? game=null;
        using var stop=CancellationTokenSource.CreateLinkedTokenSource(cancellation);
        try {
            using var limit=CancellationTokenSource.CreateLinkedTokenSource(cancellation);
            limit.CancelAfter(TimeSpan.FromSeconds(150));
            await backend.StandardInput.WriteAsync(GameLibrary.Reader.AsMemory(),limit.Token);
            backend.StandardInput.Close();
            var open=channel.WaitForConnectionAsync(limit.Token);
            var ended=backend.WaitForExitAsync(stop.Token);
            if(await Task.WhenAny(open,ended)==ended) throw new PlayerNotice("本地服务无法启动，请确认已完整解压。");
            await open;
            if(!GetNamedPipeClientProcessId(channel.SafePipeHandle,out var pid) || pid!=backend.Id) throw new InvalidDataException();
            using var input=new StreamReader(channel,new UTF8Encoding(false,true),false,65536,true);
            using var output=new StreamWriter(channel,new UTF8Encoding(false),65536,true){AutoFlush=true,NewLine="\n"};
            var ready=await Receive(input,limit.Token);
            if(ready.GetProperty("command").GetString()!="ready" || ready.GetProperty("pid").GetInt32()!=backend.Id ||
               ready.GetProperty("port").GetInt32()!=18080 || ready.GetProperty("lobby").GetInt32()!=18081)
                throw new InvalidDataException();
            progress("正在打开游戏",82);
            var start=StartInfo(GamePath,Path.GetDirectoryName(GamePath)!);
            start.Environment["APPDATA"]=Folder(Path.Combine(world,"Roaming"));
            start.Environment["LOCALAPPDATA"]=Folder(Path.Combine(world,"Local"));
            start.Environment["TEMP"]=start.Environment["TMP"]=Folder(Path.Combine(world,"Temp"));
            foreach(var arg in new[]{"-nosplash","-SaveToUserDir","-d3d12","-windowed",
                "-UserDir="+UserDirectory,"-ABSLOG="+Path.Combine(world,"game.log")}) start.ArgumentList.Add(arg);
            cancellation.ThrowIfCancellationRequested();
            game=OwnedGameStart.Start(start,group);
            var startUtc=new DateTimeOffset(game.StartTime.ToUniversalTime()).ToString("o",CultureInfo.InvariantCulture);
            await output.WriteLineAsync(JsonSerializer.Serialize(new {command="bind",pid=game.Id,startUtc,session=sessionName,world=worldName}));
            var bound=await Receive(input,limit.Token);
            if(bound.GetProperty("command").GetString()!="bound") throw new InvalidDataException();
            progress("游戏已启动",100);
            var exited=game.WaitForExitAsync(stop.Token);
            var loop=Loop(game,session,input,output,stop.Token);
            var completed=await Task.WhenAny(exited,ended,loop);
            if(!game.HasExited) {
                if(completed==loop) await loop;
                if(!game.HasExited) throw new PlayerNotice("本地服务已中断，请重新启动游戏。");
            }
            await stop.CancelAsync();
            try {await loop;} catch(Exception) when(game.HasExited) { }
            if (game.ExitCode!=0) throw new PlayerNotice("游戏意外退出，重新启动后将检查存档。");
        } finally {
            await stop.CancelAsync();
            channel.Dispose();
            if(!backend.HasExited) await Task.WhenAny(backend.WaitForExitAsync(),Task.Delay(7000));
            group.Terminate();
            game?.Dispose();
            await Task.WhenAny(Task.WhenAll(stdout,stderr),Task.Delay(1200));
        }
    }
}
