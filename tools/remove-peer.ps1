<#
.SYNOPSIS
  Takes a machine out of the brain: this machine stops syncing with it. Run it on EVERY machine that stays.
    remove-peer.ps1                      list the paired machines and ask which one to remove
    remove-peer.ps1 -PeerName <name>     or -PeerId <Device ID>
    remove-peer.ps1 -All                 on the machine that leaves: unpair it from all others
  -DryRun shows what would change. -Yes asks nothing.
  Nothing is deleted anywhere: the removed machine keeps its own copy of the files. To clean that copy up,
  first remove the machine on all others, then run retire.ps1 on it. Deleting files on a machine that is
  still paired deletes them on every machine.
#>
param([string]$PeerName, [string]$PeerId, [switch]$All, [switch]$Yes, [switch]$DryRun, [string]$HomeRoot)
. (Join-Path $PSScriptRoot 'brain-common.ps1')
$P = Get-BrainPaths -HomeRoot $HomeRoot
$B = Read-BrainJson $P.BrainJson
if (-not $B) { throw 'This machine has no brain yet.' }
$gui = if ($B.guiPort) { [int]$B.guiPort } else { 8384 }
if (-not (Test-StGui -GuiPort $gui)) { throw 'Syncthing is not running on this machine. Start it with repair-task.ps1, then run this again.' }
Connect-SyncthingApi -StHome $P.StHome -GuiPort $gui

$peers = @(Get-BrainPeers)
if (-not $peers.Count) { Write-Host 'This machine is not paired with any other machine.'; return }
Write-Host 'Paired machines:'
$peers | ForEach-Object { Write-Host "  $($_.name)  $($_.deviceID)" }
if (-not $All -and -not $PeerName -and -not $PeerId) {
    $PeerName = ([string](Read-Host 'Name of the machine to remove (Enter to stop)')).Trim()
    if (-not $PeerName) { Write-Host 'Stopped. Nothing was changed.'; return }
}
$out = @($peers | Where-Object { $All -or $(if ($PeerId) { $_.deviceID -eq $PeerId } else { $_.name -eq $PeerName }) })
if (-not $out.Count) { throw "No paired machine is called '$PeerName$PeerId'." }
if (-not $All -and $out.Count -gt 1) { throw "More than one machine is called '$PeerName'. Use -PeerId." }

foreach ($d in $out) {
    if ($DryRun) { Write-Host "DRY RUN: would stop syncing with $($d.name)"; continue }
    if (-not $Yes -and (Read-Host "Stop syncing with $($d.name)? (y/N)") -notmatch '^(y|yes|c|co)$') { Write-Host 'Skipped.'; continue }
    Remove-BrainPeer -PeerId $d.deviceID
    Write-Host "Removed $($d.name). It keeps its own copy of the files." -ForegroundColor Green
}
if ($DryRun) { return }
$left = @(Get-BrainPeers)
Write-Host ''
if ($All) { Write-Host 'Remove this machine on all the others too (remove-peer.ps1 there). Then retire.ps1 stops sync here.' }
elseif ($left.Count) { Write-Host "Run the same on the machines that stay: $(@($left | ForEach-Object { $_.name }) -join ', ')." }
Write-Host 'The removed machine may show up again under "Accept a new machine" while its Syncthing runs: do not accept it.'
