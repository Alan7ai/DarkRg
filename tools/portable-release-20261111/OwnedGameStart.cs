using System.ComponentModel;
using System.Diagnostics;
using System.Runtime.InteropServices;
using System.Text;

internal static class OwnedGameStart
{
    [StructLayout(LayoutKind.Sequential)]
    private struct StartupInfo
    {
        internal uint Size;
        internal IntPtr Reserved, Desktop, Title;
        internal uint X, Y, Width, Height, ConsoleWidth, ConsoleHeight, FillAttribute, Flags;
        internal ushort Show, ReservedCount;
        internal IntPtr ReservedData, Input, Output, Error;
    }

    [StructLayout(LayoutKind.Sequential)]
    private struct ProcessInfo
    {
        internal IntPtr Process, Thread;
        internal int ProcessId, ThreadId;
    }

    [DllImport("kernel32.dll", SetLastError = true, CharSet = CharSet.Unicode)]
    private static extern bool CreateProcessW(string application, StringBuilder command, IntPtr processSecurity,
        IntPtr threadSecurity, bool inheritHandles, uint flags, IntPtr environment, string directory,
        ref StartupInfo startup, out ProcessInfo process);
    [DllImport("kernel32.dll", SetLastError = true)]
    private static extern uint ResumeThread(IntPtr thread);
    [DllImport("kernel32.dll", SetLastError = true)]
    private static extern bool TerminateProcess(IntPtr process, uint exitCode);
    [DllImport("kernel32.dll")]
    private static extern bool CloseHandle(IntPtr handle);

    internal static Process Start(ProcessStartInfo launch, OwnedJob job)
    {
        var args = new StringBuilder(Quote(launch.FileName));
        foreach (string argument in launch.ArgumentList) args.Append(' ').Append(Quote(argument));
        var environment = new StringBuilder();
        foreach (var variable in launch.Environment.OrderBy(pair => pair.Key, StringComparer.OrdinalIgnoreCase))
            environment.Append(variable.Key).Append('=').Append(variable.Value).Append('\0');
        environment.Append('\0');
        IntPtr block = Marshal.StringToHGlobalUni(environment.ToString());
        try
        {
            var startup = new StartupInfo { Size = (uint)Marshal.SizeOf<StartupInfo>() };
            // Use the same inherited launcher token as the reviewed project
            // entry, attaching the game before it can spawn any child.
            if (!CreateProcessW(launch.FileName, args, IntPtr.Zero, IntPtr.Zero, false, 0x404, block,
                launch.WorkingDirectory, ref startup, out var native))
            {
                int code = Marshal.GetLastWin32Error();
                throw new Win32Exception(code, $"无法打开游戏（Windows 错误 {code}）。");
            }
            Process? process = null;
            try
            {
                job.Add(native.Process);
                process = Process.GetProcessById(native.ProcessId);
                if (ResumeThread(native.Thread) == uint.MaxValue)
                    throw new Win32Exception(Marshal.GetLastWin32Error(), "无法继续启动游戏。");
                return process;
            }
            catch
            {
                TerminateProcess(native.Process, 1);
                process?.Dispose();
                throw;
            }
            finally
            {
                CloseHandle(native.Thread);
                CloseHandle(native.Process);
            }
        }
        finally { Marshal.FreeHGlobal(block); }
    }

    private static string Quote(string value)
    {
        // Paths cannot contain quote marks. Preserve trailing backslashes at
        // the terminating Windows command-line quote.
        if (value.Contains('"')) throw new IOException("游戏启动参数包含无效字符。");
        return '"' + value + new string('\\', value.Length - value.TrimEnd('\\').Length) + '"';
    }
}
