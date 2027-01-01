<#
.SYNOPSIS
  Retires this machine: stops its Syncthing and removes the sign-in task. Deletes nothing by default.
    retire.ps1 [-DryRun]
    retire.ps1 -DeleteLocalCopy [-DryRun]    also delete this machine's copy of the brain
  Before -DeleteLocalCopy: run remove-peer.ps1 for this machine on every other one, then remove-peer.ps1 -All here.
  It refuses while this machine is still paired, because a deletion would then reach every machine.
  Deleted: the vault, the shared memory, the synced items in ~/.claude and the Syncthing state.
  Never deleted: conversation history, settings, sign-ins, backups. Remove those yourself if the PC changes hands.
  -Yes asks nothing.
#>
param([switch]$DeleteLocalCopy, [switch]$DryRun, [switch]$Yes, [string]$HomeRoot)
. (Join-Path $PSScriptRoot 'brain-common.ps1')
$P = Get-BrainPaths -HomeRoot $HomeRoot
$B = Read-BrainJson $P.BrainJson
if (-not $B) { throw 'This machine has no brain.' }
$gui = if ($B.guiPort) { [int]$B.guiPort } else { 8384 }
$name = $P.Edition.taskName
Set-Location $P.Home     # the vault may be the current folder

# ---- which machines is this one still paired with? The config file also answers when Syncthing is stopped.
$me = Get-DeviceIdFromCert -StHome $P.StHome
$conf = ([xml](Get-Content -LiteralPath (Join-Path $P.StHome 'config.xml') -Raw -Encoding UTF8)).configuration
$paired = @($conf.device | Where-Object { $_ -and $_.id -ne $me } | ForEach-Object { $_.name })
if ($DeleteLocalCopy -and $paired.Count) {
    throw "This machine is still paired with: $($paired -join ', '). Nothing was changed. Deleting now could delete the brain on every machine. Remove this machine on each of them (remove-peer.ps1), then run remove-peer.ps1 -All here, then this again."
}

# ---- what would be deleted
$items = @()
if ($DeleteLocalCopy) {
    $mem = [string]$B.memoryDir
    if ($mem -notlike "$($P.Config)\projects\*\memory") { throw "Unexpected memory folder: $mem. Nothing was changed." }
    $items = @($P.Vault, $mem)
    $items += 'CLAUDE.md', 'rules', 'skills', 'agents', 'commands', 'handoffs', 'hooks', 'run_shared_hook.py', '.stfolder', '.stignore', '.stversions' | ForEach-Object { Join-Path $P.Config $_ }
    $items += $P.State
    $items = @($items | Where-Object { Get-Item -LiteralPath $_ -Force -ErrorAction SilentlyContinue })
}

$task = Get-BrainTask $P
Write-Host 'This will:'
Write-Host '  - stop Syncthing on this machine'
if ($task.Ours) { Write-Host "  - remove the sign-in task $name" }
if ($items.Count) { Write-Host '  - DELETE from this machine:' -ForegroundColor Yellow; $items | ForEach-Object { Write-Host "      $_" } }
else { Write-Host '  - keep every file where it is' }
if ($DryRun) { Write-Host 'DRY RUN: nothing was changed.'; return }
if (-not $Yes) {
    if ($items.Count) { $go = (Read-Host 'This cannot be undone. Type DELETE to go on') -ceq 'DELETE' }
    else { $go = (Read-Host 'Go on? (y/N)') -match '^(y|yes|c|co)$' }
    if (-not $go) { Write-Host 'Stopped. Nothing was changed.'; return }
}

# ---- stop
if ($task.Ours) { Unregister-ScheduledTask -TaskName $name -Confirm:$false; Write-Host "Removed the task $name" }
if (Test-StGui -GuiPort $gui) {
    Connect-SyncthingApi -StHome $P.StHome -GuiPort $gui
    $id = try { (Invoke-St GET '/rest/system/status').myID } catch { '' }
    if ($id -ne $me) { throw "The Syncthing on port $gui is not this brain's. Nothing was deleted." }
    Invoke-St POST '/rest/system/shutdown' | Out-Null
    $end = (Get-Date).AddSeconds(30)
    while ((Test-StGui -GuiPort $gui) -and (Get-Date) -lt $end) { Start-Sleep -Milliseconds 500 }
}
if ((Test-StGui -GuiPort $gui) -or -not (Wait-SyncthingLock $P.StHome 60)) { throw 'Syncthing did not stop. Nothing was deleted.' }
Write-Host 'Syncthing is stopped.' -ForegroundColor Green

if (-not $items.Count) {
    if ($paired.Count) { Write-Host "Now remove this machine on: $($paired -join ', ') (remove-peer.ps1 there)." }
    Write-Host 'All files are still here. To use this machine again: repair-task.ps1.'
    return
}

# ---- hooks that start from the deleted folders would fail and block the assistant: take them out of settings.json
$sp = Join-Path $P.Config 'settings.json'
if (Test-Path -LiteralPath $sp) {
    $state = ($P.State -replace '\\', '/')
    $gone = { param($c) $c = ([string]$c) -replace '\\', '/'; $c -match 'run_shared_hook\.py' -or $c.ToLowerInvariant().Contains($state.ToLowerInvariant() + '/') }
    $s = Get-Content -LiteralPath $sp -Raw -Encoding UTF8 | ConvertFrom-Json
    $changed = $false
    if ($s.PSObject.Properties['hooks']) {
        foreach ($ev in @($s.hooks.PSObject.Properties | ForEach-Object { $_.Name })) {
            $keep = @($s.hooks.$ev | Where-Object { -not @($_.hooks | Where-Object { & $gone $_.command }).Count })
            if ($keep.Count -eq @($s.hooks.$ev).Count) { continue }
            $changed = $true
            if ($keep.Count) { $s.hooks.$ev = $keep } else { $s.hooks.PSObject.Properties.Remove($ev) }
        }
    }
    if ($s.PSObject.Properties['env'] -and $s.env.PSObject.Properties['CLAUDE_CODE_PLUGIN_DIRS'] -and (& $gone "$($s.env.CLAUDE_CODE_PLUGIN_DIRS)/")) {
        $s.env.PSObject.Properties.Remove('CLAUDE_CODE_PLUGIN_DIRS'); $changed = $true
    }
    if ($changed) {
        Copy-Item -LiteralPath $sp -Destination "$sp.bak-$(Get-Date -Format 'yyyyMMdd-HHmmss')"
        Write-Utf8 $sp ($s | ConvertTo-Json -Depth 20)
        Write-Host 'Took the kit''s hooks out of settings.json (backup beside it).'
    }
}
# ---- skill links of the other AI tools
$skills = (Join-Path $P.Config 'skills') + '\'
foreach ($d in '.agents\skills', '.gemini\config\skills', '.gemini\antigravity\skills', '.copilot\skills') {
    Get-ChildItem -LiteralPath (Join-Path $P.Home $d) -Directory -Force -ErrorAction SilentlyContinue |
        Where-Object { $_.LinkType -eq 'Junction' -and ([string]@($_.Target)[0]).StartsWith($skills, [StringComparison]::OrdinalIgnoreCase) } |
        ForEach-Object { [IO.Directory]::Delete($_.FullName, $false) }
}

# ---- delete
$left = @()
foreach ($i in $items) {
    $it = Get-Item -LiteralPath $i -Force
    if (-not $it.PSIsContainer) { $it.Attributes = 'Normal'; [IO.File]::Delete($i) }
    else {
        $real = $i
        if ($it.LinkType -eq 'Junction') { $real = @($it.Target)[0]; [IO.Directory]::Delete($i, $false) }   # moved by move-data.ps1
        # rd removes a link inside the folder without touching what it points to, and takes long paths.
        & cmd /d /c rd /s /q "\\?\$real" 2>&1 | Out-Null
        if (Test-Path -LiteralPath $real) { $left += $real }
    }
    if ((Test-Path -LiteralPath $i) -and $left -notcontains $i) { $left += $i }
}
if ($left.Count) { Write-Host "Could not delete all of: $($left -join '; '). Close programs that use it, then delete it by hand; sync is already off." -ForegroundColor Red; exit 1 }
Write-Host "Deleted this machine's copy of the brain." -ForegroundColor Green
Write-Host 'Still here: conversation history and settings in ~/.claude, sign-ins, the app''s data, and any backup folder of this kit.'
Write-Host 'If the PC changes hands, sign out of the apps and delete those too, and remove the PC from Tailscale.'
