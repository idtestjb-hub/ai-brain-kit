<#
.SYNOPSIS
  Repairs the task that starts Syncthing when you sign in. Use it when check.ps1 reports "start at sign-in".
  A Syncthing upgrade can remove the program file the task points at; sync then stops after the next restart.
  It also lets the task run on battery power, which Windows does not do by default.
    repair-task.ps1 -DryRun     # show what would change, change nothing
    repair-task.ps1
#>
param([string]$HomeRoot, [switch]$DryRun, [switch]$NoStart)
. (Join-Path $PSScriptRoot 'brain-common.ps1')
$P = Get-BrainPaths -HomeRoot $HomeRoot
$B = Read-BrainJson $P.BrainJson
if (-not $B) { throw "No $($P.BrainJson). Run install.ps1 first." }
$port = [int]$B.guiPort
$name = $P.Edition.taskName
$exe = Find-Syncthing
if (-not $exe) { throw 'Syncthing is not installed. Run install.ps1 again.' }

$t = Get-BrainTask $P
if ($t.Exists -and -not $t.Ours) { throw "The task $name starts another brain; left as it is." }
if ($t.Exists -and -not $t.Problem -and -not $t.Battery) { Write-Host "The task $name is fine: $($t.Exe)" -ForegroundColor Green }
else {
    $why = @($t.Problem, $(if ($t.Battery) { 'the task does not run on battery power' })) | Where-Object { $_ }
    Write-Host $(if ($t.Exists) { "Problem: $($why -join '; ')" } else { "There is no task $name yet." }) -ForegroundColor Yellow
    if ($DryRun) { Write-Host "DRY RUN: would set the task $name to start $exe, on battery power too"; return }
    try { Write-Host "$(Set-BrainTask $P $exe $port) task $name -> $exe" -ForegroundColor Green }
    catch {
        Write-Host "Windows refused: $($_.Exception.Message)" -ForegroundColor Red
        Write-Host 'Open PowerShell as administrator, signed in as yourself, and run:'
        Write-Host "  powershell -NoProfile -ExecutionPolicy Bypass -File `"$PSCommandPath`""
        exit 1
    }
}
if ($DryRun -or $NoStart) { return }
if (-not (Test-StGui -GuiPort $port)) {
    Start-ScheduledTask -TaskName $name
    for ($i = 0; $i -lt 30 -and -not (Test-StGui -GuiPort $port); $i++) { Start-Sleep 1 }
    if (Test-StGui -GuiPort $port) { Write-Host 'Syncthing is running again.' -ForegroundColor Green }
    else { Write-Host 'Syncthing did not start. Look at the task in Task Scheduler.' -ForegroundColor Red; exit 1 }
}
