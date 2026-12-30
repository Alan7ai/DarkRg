$ErrorActionPreference = 'Stop'
# Same lifetime guard as runtime/Start-Floor3744.ps1. The parent Node process
# owns the input pipe. EOF also releases this lock after an abrupt parent exit.
$mutex = [Threading.Mutex]::new($false, 'Local\DND-Manual-Game-Launcher')
$locked = $false
try {
    try { $locked = $mutex.WaitOne(0) }
    catch [Threading.AbandonedMutexException] { $locked = $true }
    if (-not $locked) { throw 'Another DND controller is active' }
    [Console]::Out.WriteLine('acquired')
    [Console]::Out.Flush()
    $null = [Console]::In.ReadLine()
} finally {
    if ($locked) { $mutex.ReleaseMutex() }
    $mutex.Dispose()
}
