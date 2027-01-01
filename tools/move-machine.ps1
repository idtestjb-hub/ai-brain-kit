<#
.SYNOPSIS
  Moves to a new PC what the brain does not sync: conversation history, plugins, settings, scheduled tasks and the
  desktop app's session list. The new PC must have joined the brain first. Needs Python 3 (-InstallPython adds it).
  Old PC:  move-machine.ps1 -Export -PeerName <new PC>     pack, and send it over Tailscale
  New PC:  move-machine.ps1 -Import -PeerName <old PC>     receive, check, back up, unpack
  Both:    move-machine.ps1 -Cleanup                       delete the package when all works
  Add -DryRun to -Export or -Import to see what would happen; nothing is changed.
  Close the assistant first, also from the tray. Without -PeerName the package stays in, or is read from, -Folder
  (default: ~\<state folder>-move). -SkipApp leaves the desktop app's data out.
  Not an official feature of the assistant: an update of it can change how its data is stored.
#>
param(
    [switch]$Export, [switch]$Import, [switch]$Cleanup,
    [string]$PeerName, [string]$Folder, [switch]$DryRun, [switch]$SkipApp,
    [int]$WaitMinutes = 240, [switch]$InstallPython, [string]$HomeRoot
)
. (Join-Path $PSScriptRoot 'brain-common.ps1')
if (@($Export, $Import, $Cleanup | Where-Object { $_ }).Count -ne 1) { throw 'Choose one: -Export (old PC), -Import (new PC) or -Cleanup (both).' }
$py = Find-Python
if (-not $py -and $InstallPython) {
    winget install -e --id Python.Python.3.12 --source winget --scope user --silent --accept-package-agreements --accept-source-agreements --disable-interactivity | Out-Host
    $py = Find-Python
}
if (-not $py) { throw 'No Python found. Install Python 3, or run again with -InstallPython.' }

$a = @('-B', (Join-Path $PSScriptRoot 'mac\brain.py'))
if ($Export) { $a += 'move-export' } elseif ($Import) { $a += 'move-import', '--wait-minutes', "$WaitMinutes" } else { $a += 'move-cleanup' }
if ($PeerName -and -not $Cleanup) { $a += '--peer-name', $PeerName }
if ($Folder) { $a += '--folder', $Folder.TrimEnd('\') }
if ($HomeRoot) { $a += '--home-root', $HomeRoot }
if ($DryRun -and -not $Cleanup) { $a += '--dry-run' }
if ($SkipApp -and $Import) { $a += '--skip-app' }
$env:PYTHONIOENCODING = 'utf-8'
try { [Console]::OutputEncoding = [Text.UTF8Encoding]::new($false) } catch { }   # names in any language print correctly
& $py @a
if ($LASTEXITCODE) { throw 'The move did not finish. The message above says why.' }
