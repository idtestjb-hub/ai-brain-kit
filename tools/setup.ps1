<#
.SYNOPSIS
  The menu behind Setup.cmd. Walks a new user through Tailscale, the work folder and the first install,
  joining with an invite code, inviting and accepting machines, and checks. Texts: setup-strings.json.
#>
param([string]$HomeRoot)
. (Join-Path $PSScriptRoot 'brain-common.ps1')
$P = Get-BrainPaths -HomeRoot $HomeRoot
$Ed = $P.Edition
$all = Get-Content -LiteralPath (Join-Path $PSScriptRoot 'setup-strings.json') -Raw -Encoding UTF8 | ConvertFrom-Json
$S = if ($Ed.language -and $all.($Ed.language)) { $all.($Ed.language) } else { $all.en }

function T([string]$Key, [object[]]$Fmt) {
    $t = [string]$S.$Key
    if (-not $t) { $t = [string]$all.en.$Key }
    if ($Fmt) { $t = $t -f $Fmt }
    return $t
}
function Ask([string]$Key, [object[]]$Fmt) { return ([string](Read-Host (T $Key $Fmt))).Trim() }
function IsYes([string]$Answer) { return $Answer -match '^(y|yes|c|co)$' }
function IsQuit([string]$Answer) { return $Answer -match '^q$' }
function ToolArgs([hashtable]$A) { if ($HomeRoot) { $A.HomeRoot = $HomeRoot }; return $A }

function Invoke-Tool([string]$Name, [hashtable]$A = @{}) {
    $A = ToolArgs $A
    try { & (Join-Path $PSScriptRoot $Name) @A | Out-Host; return $true }
    catch {
        Write-Host ''
        Write-Host (T 'failed') -ForegroundColor Red
        Write-Host $_.Exception.Message -ForegroundColor Red
        return $false
    }
}

function Confirm-Tailscale {
    while ($true) {
        try { $ip = Get-TailscaleIp; Write-Host (T 'tsOk' $ip) -ForegroundColor Green; return $true }
        catch {
            if ($_.Exception.Message -match 'not installed') {
                Write-Host (T 'tsMissing') -ForegroundColor Yellow
                if (IsYes (Ask 'tsInstallAsk')) {
                    if (Get-Command winget -ErrorAction SilentlyContinue) {
                        winget install -e --id Tailscale.Tailscale --source winget --accept-package-agreements --accept-source-agreements | Out-Host
                    } else { Write-Host (T 'noWinget'); Start-Process 'https://tailscale.com/download/windows' }
                } else { Start-Process 'https://tailscale.com/download/windows' }
                Write-Host (T 'tsSignIn')
            } else { Write-Host (T 'tsNotConnected') -ForegroundColor Yellow }
            if (IsQuit (Ask 'pressEnter')) { return $false }
        }
    }
}

function Select-WorkFolder {
    Write-Host ''
    Write-Host (T 'workFolderWhy')
    $path = $null
    try {
        Add-Type -AssemblyName System.Windows.Forms
        $owner = New-Object System.Windows.Forms.Form -Property @{ TopMost = $true }
        $d = New-Object System.Windows.Forms.FolderBrowserDialog
        $d.Description = T 'workFolderDialog'
        $d.ShowNewFolderButton = $true
        $d.SelectedPath = [Environment]::GetFolderPath('MyDocuments')
        if ($d.ShowDialog($owner) -eq [System.Windows.Forms.DialogResult]::OK) { $path = $d.SelectedPath }
        $owner.Dispose()
    } catch { $path = $null }
    if (-not $path) { $path = Ask 'workFolderType' }
    if (-not $path) { return $null }
    if (-not (Test-Path -LiteralPath $path -PathType Container)) {
        if (-not (IsYes (Ask 'workFolderCreate' $path))) { return $null }
        New-Item -ItemType Directory -Path $path -Force | Out-Null
    }
    $full = (Resolve-Path -LiteralPath $path).Path
    Write-Host (T 'workFolderPicked' $full) -ForegroundColor Green
    return $full
}

$HasUsageGuard = Test-Path -LiteralPath (Join-Path $PSScriptRoot 'usage-guard.ps1')
function Set-UsageGuard {
    Write-Host ''
    Write-Host (T 'usageWhy')
    $ans = Ask 'usageAsk'
    if (IsYes $ans) {
        $lv = Ask 'usageLevels'
        $a = @{ On = $true }
        if ($lv -match '^\s*(\d+)\D+(\d+)\D+(\d+)\s*$') { $a.Warn = [int]$Matches[1]; $a.Prepare = [int]$Matches[2]; $a.Handoff = [int]$Matches[3] }
        Invoke-Tool 'usage-guard.ps1' $a | Out-Null
    } elseif ($ans -match '^(off|tat)$') { Invoke-Tool 'usage-guard.ps1' @{ Off = $true } | Out-Null }
}

function Show-Peers {
    try {
        Connect-SyncthingApi -StHome $P.StHome -GuiPort ([int](Read-BrainJson $P.BrainJson).guiPort)
        Get-BrainPeers | ForEach-Object { Write-Host "  - $($_.name)" }
    } catch { Write-Host $_.Exception.Message -ForegroundColor Red }
}
function Move-Machine([string]$Step) {
    Write-Host ''; Write-Host (T 'moveWhy'); Write-Host ''
    Show-Peers
    $peer = Ask $(if ($Step -eq 'Export') { 'moveOutName' } else { 'moveInName' })
    if (-not $peer) { return }
    $a = @{ PeerName = $peer; InstallPython = $true }; $a[$Step] = $true
    Write-Host (T 'moveLook')
    if ((Invoke-Tool 'move-machine.ps1' ($a + @{ DryRun = $true })) -and (IsYes (Ask 'moveGo'))) { Invoke-Tool 'move-machine.ps1' $a | Out-Null }
}

function Read-Invite {
    while ($true) {
        $c = Ask 'pasteCode'
        if (-not $c) { return $null }
        try {
            $i = Read-InviteCode -Code $c -KitName $Ed.kitName
            Write-Host (T 'codeOk' $i.PeerIp) -ForegroundColor Green
            return $c
        } catch { Write-Host $_.Exception.Message -ForegroundColor Red }
    }
}

Write-Host ''
Write-Host (T 'title' @($Ed.vaultName, $Ed.version)) -ForegroundColor Cyan
Write-Host ''

if (-not (Test-Path -LiteralPath $P.BrainJson)) {
    Write-Host (T 'menuNew'); Write-Host (T 'optNew'); Write-Host (T 'optJoin'); Write-Host (T 'optQuit')
    $choice = Ask 'choose'
    if ($choice -notin '1', '2') { Write-Host (T 'stopped'); return }
    if (-not (Confirm-Tailscale)) { Write-Host (T 'stopped'); return }
    $code = $null
    if ($choice -eq '2') { $code = Read-Invite; if (-not $code) { Write-Host (T 'stopped'); return } }
    $wf = Select-WorkFolder
    if (-not $wf) { Write-Host (T 'stopped'); return }
    $a = @{ WorkFolder = $wf }
    if ($code) { $a.Invite = $code }
    if (-not (Invoke-Tool 'install.ps1' $a)) { return }
    if ($HasUsageGuard) { Set-UsageGuard }
    if (-not $code -and (IsYes (Ask 'inviteNow'))) { Invoke-Tool 'invite.ps1' | Out-Null }
    Write-Host ''; Write-Host (T 'bye') -ForegroundColor Green
    return
}

while ($true) {
    Write-Host ''
    Write-Host (T 'menuHave')
    'optInvite', 'optAccept', 'optCheck', 'optConnect', 'optHooks', 'optHelpers', 'optSkills' | ForEach-Object { Write-Host (T $_) }
    if ($HasUsageGuard) { Write-Host (T 'optUsage') }
    'optRemove', 'optMoveOut', 'optMoveIn', 'optMoveClean', 'optRetire' | ForEach-Object { Write-Host (T $_) }
    Write-Host (T 'optQuit')
    switch (Ask 'choose') {
        '1' { Invoke-Tool 'invite.ps1' | Out-Null }
        '2' { Write-Host (T 'acceptWait'); Invoke-Tool 'accept.ps1' @{ WaitSeconds = 120 } | Out-Null }
        '3' { Invoke-Tool 'check.ps1' | Out-Null }
        '4' { Invoke-Tool 'connect-clients.ps1' | Out-Null }
        '5' { Invoke-Tool 'register-hooks.ps1' @{ InstallPython = $true } | Out-Null }
        '6' {
            Invoke-Tool 'optional-hooks.ps1' | Out-Null
            Write-Host ''; Write-Host (T 'helpersWhy')
            $ans = Ask 'helpersAsk'
            if (IsYes $ans) { Invoke-Tool 'optional-hooks.ps1' @{ On = $true; InstallPython = $true } | Out-Null }
            elseif ($ans -match '^(off|tat)$') { Invoke-Tool 'optional-hooks.ps1' @{ Off = $true } | Out-Null }
        }
        '7' { if ((Invoke-Tool 'install-skills.ps1') -and (Test-Path -LiteralPath $P.BrainJson)) { Invoke-Tool 'connect-clients.ps1' | Out-Null } }
        '8' { if ($HasUsageGuard) { Invoke-Tool 'usage-guard.ps1' | Out-Null; Set-UsageGuard } }
        '9' { Invoke-Tool 'remove-peer.ps1' | Out-Null }
        '10' { Move-Machine 'Export' }
        '11' { Move-Machine 'Import' }
        '12' { Invoke-Tool 'move-machine.ps1' @{ Cleanup = $true } | Out-Null }
        '13' { Write-Host ''; Write-Host (T 'retireWhy'); Invoke-Tool 'retire.ps1' | Out-Null }
        default { Write-Host (T 'bye') -ForegroundColor Green; return }
    }
}
