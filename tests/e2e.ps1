<#
.SYNOPSIS
  End-to-end test with two fake machines (A, B) on this computer. Each has its own profile folder,
  its own Syncthing instance and ports, so the real brain is never touched. Needs Tailscale signed in,
  Syncthing installed and Python 3. Tests a built kit: the source repo's dist\ (run build.ps1 first),
  or any kit folder given with -Kit (the kit ships this file in tests\, so -Kit . works from its root).
    pwsh -File tests\e2e.ps1 [-Edition public] [-WorkRoot C:\Temp\kit-e2e] [-Keep]
    pwsh -File tests\e2e.ps1 -Kit . -Shell powershell
#>
param(
    [string]$Edition = 'public',
    [string]$Kit,      # a built kit folder (holds tools\ and templates\); its edition.json sets the edition
    [string]$WorkRoot = 'C:\Temp\kit-e2e',
    [ValidateSet('pwsh', 'powershell')][string]$Shell = 'powershell',   # end users run Windows PowerShell 5.1
    [int]$PortOffset = 0,   # lets two runs share one computer
    [switch]$Keep
)
$ErrorActionPreference = 'Stop'
if ($Kit) {
    $Kit = Join-Path (Resolve-Path -LiteralPath $Kit).Path 'tools'
    $cfg = Get-Content (Join-Path $Kit 'edition.json') -Raw | ConvertFrom-Json
    $Edition = $cfg.id
} else {
    $Root = Split-Path $PSScriptRoot -Parent
    $cfg  = Get-Content (Join-Path $Root "editions\$Edition\edition.json") -Raw | ConvertFrom-Json
    $Kit  = Join-Path $Root "dist\$Edition\$($cfg.kitName)\tools"
}
if (-not (Test-Path $Kit)) { throw "Build first: $Kit missing" }
$T = Join-Path $WorkRoot (Get-Date -Format 'yyyyMMdd-HHmmss')
$A = @{ Name = 'A'; Home = "$T\A"; Gui = 18384 + $PortOffset; Listen = 22101 + $PortOffset }
$B = @{ Name = 'B'; Home = "$T\B"; Gui = 18385 + $PortOffset; Listen = 22102 + $PortOffset }
foreach ($m in $A, $B) { New-Item -ItemType Directory "$($m.Home)\work" -Force | Out-Null }
$env:TEMP = "$WorkRoot\tmp"; $env:TMP = $env:TEMP; New-Item -ItemType Directory $env:TEMP -Force | Out-Null
$ts = (& tailscale ip -4 | Select-Object -First 1).Trim()
$results = [System.Collections.Generic.List[string]]::new()
$fails = 0
$script:lastOut = $null
function Show-LastOutput {
    # On a failure, print what the last kit command said (CI logs show nothing else).
    if ($script:lastOut) { Write-Host '---- output of the last kit command:'; Write-Host $script:lastOut; Write-Host '----'; $script:lastOut = $null }
}
function Ok($cond, $what) {
    $r = if ($cond) { 'PASS' } else { $script:fails++; 'FAIL' }
    $results.Add("$r  $what"); Write-Host "$r  $what" -ForegroundColor $(if ($cond) { 'Green' } else { 'Red' })
    if (-not $cond) { Show-LastOutput }
}
function LinkType($path) { (Get-Item -LiteralPath $path -Force -ErrorAction SilentlyContinue).LinkType }
function Run($script, [hashtable]$a) {
    # Build "-Name value" / "-Switch" arguments: splatting a hashtable to an exe gives "-Name:value",
    # which Windows PowerShell 5.1 -File cannot bind to switches.
    $argv = @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', (Join-Path $Kit $script))
    foreach ($k in $a.Keys) {
        $v = $a[$k]
        if ($v -is [bool]) { if ($v) { $argv += "-$k" } }
        else { $argv += "-$k"; $argv += (@($v) -join ',') }
    }
    $o = & $Shell @argv 2>&1 | Out-String
    $script:lastOut = "[$script exit $LASTEXITCODE]`n$o"
    $o
}
function Api($m, $route, $method = 'GET', $body = $null) {
    $key = ([xml](Get-Content "$($m.Home)\$($cfg.stateDirName)\syncthing\config.xml" -Raw)).configuration.gui.apikey
    $p = @{ Uri = "http://127.0.0.1:$($m.Gui)$route"; Method = $method; Headers = @{ 'X-API-Key' = $key } }
    if ($body) { $p.Body = ($body | ConvertTo-Json -Depth 10); $p.ContentType = 'application/json' }
    $r = Invoke-RestMethod @p; $r
}
function WaitFor([scriptblock]$cond, [int]$sec = 120) {
    $d = (Get-Date).AddSeconds($sec)
    while ((Get-Date) -lt $d) { if (& $cond) { return $true }; Start-Sleep 2 }
    return $false
}
$vault = $cfg.vaultName
$realSync = Test-Path "$env:USERPROFILE\Sync"

try {
    # 0. a vault that something else set up is left alone
    $C = "$T\C"; New-Item -ItemType Directory "$C\work", "$C\$vault\_tools" -Force | Out-Null
    Set-Content "$C\$vault\_tools\mine.ps1" 'TEST DATA'
    $out = Run 'install.ps1' @{ WorkFolder = "$C\work"; HomeRoot = $C; GuiPort = $A.Gui; ListenPort = $A.Listen; NoTask = $true; NoWinget = $true }
    Ok ($out -match 'not set up by this kit' -and -not (Test-Path "$C\.claude") -and @(Get-ChildItem $C -Recurse -File -Force).Count -eq 1) 'C: a vault with other tools is refused, nothing written'

    # 1. first machine, which already has a skill of its own under a kit name
    New-Item -ItemType Directory "$($A.Home)\.claude\skills\tdd" -Force | Out-Null
    Set-Content "$($A.Home)\.claude\skills\tdd\SKILL.md" 'TEST DATA my own tdd skill'
    $ownHash = (Get-FileHash "$($A.Home)\.claude\skills\tdd\SKILL.md").Hash
    $out = Run 'install.ps1' @{ WorkFolder = "$($A.Home)\work"; HomeRoot = $A.Home; GuiPort = $A.Gui; ListenPort = $A.Listen; NoTask = $true; NoWinget = $true }
    Ok (Test-Path "$($A.Home)\$vault\AGENTS.md") 'A: vault created from templates'
    Ok (Test-Path "$($A.Home)\.claude\CLAUDE.md") 'A: CLAUDE.md template laid down'
    Ok (Test-Path "$($A.Home)\$vault\_tools\install.ps1") 'A: tools copied into vault'
    Ok ((LinkType "$($A.Home)\$vault\memory") -eq 'Junction') 'A: vault memory junction'
    $idA = (Api $A '/rest/system/status').myID
    $opt = Api $A '/rest/config/options'
    Ok (-not $opt.relaysEnabled -and -not $opt.globalAnnounceEnabled -and ($opt.listenAddresses -join ',') -eq "tcp://${ts}:$($A.Listen)") 'A: Tailscale-only options'
    Ok (@(Api $A '/rest/config/folders').Count -eq 3) 'A: exactly three folders (no default folder)'

    # 1b. skills
    $kitSkills = @(Get-ChildItem (Join-Path (Split-Path $Kit -Parent) 'skills') -Directory | ForEach-Object Name)
    $skA = "$($A.Home)\.claude\skills"
    Ok ($kitSkills.Count -gt 20 -and -not @($kitSkills | Where-Object { -not (Test-Path "$skA\$_\SKILL.md") })) "A: all $($kitSkills.Count) kit skills are there"
    Ok ($out -match 'kept your own: tdd' -and @(Get-ChildItem "$skA\tdd" -Recurse -File).Count -eq 1 -and (Get-FileHash "$skA\tdd\SKILL.md").Hash -eq $ownHash) 'A: own skill with a kit name is untouched and listed'
    Remove-Item "$skA\research" -Recurse -Force
    Add-Content "$skA\code-review\SKILL.md" 'TEST DATA my change'
    $out = Run 'install.ps1' @{ WorkFolder = "$($A.Home)\work"; HomeRoot = $A.Home; GuiPort = $A.Gui; ListenPort = $A.Listen; NoTask = $true; NoWinget = $true }
    Ok (-not (Test-Path "$skA\research") -and (Get-Content "$skA\code-review\SKILL.md" -Raw) -match 'my change') 'A: a second install keeps edits and does not bring back a deleted skill'
    $out = Run 'install-skills.ps1' @{ HomeRoot = $A.Home; Name = 'research' }
    Ok (Test-Path "$skA\research\SKILL.md") 'A: install-skills.ps1 adds one skill on request'

    # 2. A gives an invite code, the second machine joins with it, then A accepts it
    $out = Run 'invite.ps1' @{ HomeRoot = $A.Home; NoQr = $true; PassThru = $true }
    $code = @($out -split "`r?`n" | Where-Object { $_ -match '^AIB1-' } | Select-Object -Last 1)[0]
    Ok ($code -match '^AIB1-[A-Z2-7]{4}(-[A-Z2-7]{1,4}){16}$') 'A: invite.ps1 prints an invite code'
    New-Item -ItemType Directory "$($B.Home)\.claude\rules" -Force | Out-Null
    Set-Content "$($B.Home)\.claude\CLAUDE.md" 'B own old instructions'
    $out = Run 'install.ps1' @{ WorkFolder = "$($B.Home)\work"; HomeRoot = $B.Home; GuiPort = $B.Gui; ListenPort = $B.Listen; Invite = $code; NoTask = $true; NoWinget = $true; WaitMinutes = 0 }
    Ok ($out -match 'Device ID of this machine' -and (Test-Path "$($B.Home)\$($cfg.stateDirName)\brain.json")) 'B: the join ran to the end'
    Ok (-not (Test-Path "$($B.Home)\.claude\skills\code-review")) 'B: joining does not install skills (they come by sync)'
    $bk = Get-ChildItem "$($B.Home)\$($cfg.stateDirName)-backup" -Directory -ErrorAction SilentlyContinue | Select-Object -First 1
    Ok ($bk -and (Test-Path "$($bk.FullName)\CLAUDE.md")) 'B: own CLAUDE.md moved to backup before join'
    Ok (@(Api $B '/rest/config/devices' | Where-Object { $_.deviceID -eq $idA }).Count -eq 1) 'B: invite code decoded to A''s Device ID'
    $idB = (Api $B '/rest/system/status').myID
    $out = Run 'accept.ps1' @{ HomeRoot = $A.Home; Yes = $true; WaitSeconds = 90; PeerPort = $B.Listen }
    Ok (@(Api $A '/rest/config/devices' | Where-Object { $_.deviceID -eq $idB }).Count -eq 1) 'A: accept.ps1 added the waiting machine'
    $out = Run 'add-peer.ps1' @{ PeerId = $idB; PeerIp = $ts; PeerPort = $B.Listen; PeerName = 'B'; HomeRoot = $A.Home }
    Ok ($out -match 'already known' -and $out -match 'ai-brain already shared') 'A: add-peer.ps1 still works and is idempotent'
    $memB = (Get-Content "$($B.Home)\$($cfg.stateDirName)\brain.json" -Raw | ConvertFrom-Json).memoryDir
    Ok (WaitFor { (Test-Path "$($B.Home)\$vault\AGENTS.md") -and (Test-Path "$($B.Home)\.claude\CLAUDE.md") -and (Test-Path "$memB\MEMORY.md") } 180) 'B: first sync delivered AGENTS.md, CLAUDE.md, MEMORY.md'
    Ok ((Get-Content "$($B.Home)\.claude\CLAUDE.md" -Raw) -notmatch 'B own old') 'B: CLAUDE.md is the shared one, no conflict copy'
    $out = Run 'connect-clients.ps1' @{ HomeRoot = $B.Home }
    Ok ((LinkType "$($B.Home)\$vault\memory") -eq 'Junction') 'B: vault junctions after connect-clients'

    Ok (WaitFor { Test-Path "$($B.Home)\.claude\skills\code-review\SKILL.md" } 120) 'B: skills arrive by sync'
    # the same machine again, without the invite: still a joined machine
    $out = Run 'install.ps1' @{ WorkFolder = "$($B.Home)\work"; HomeRoot = $B.Home; GuiPort = $B.Gui; ListenPort = $B.Listen; NoTask = $true; NoWinget = $true }
    Ok ((Get-Content "$($B.Home)\$($cfg.stateDirName)\brain.json" -Raw | ConvertFrom-Json).role -eq 'joined' -and $out -notmatch 'skill\(s\)' -and -not (Test-Path "$($B.Home)\$($cfg.stateDirName)\skills-offered.txt")) 'B: installing again without the invite adds no skills'
    $out = Run 'install-skills.ps1' @{ HomeRoot = $B.Home }
    Ok ($out -match 'arrive by sync') 'B: install-skills.ps1 explains why it stops on a joined machine'

    # 2b. dry run, GitHub Copilot and Cursor
    New-Item -ItemType Directory "$($B.Home)\.copilot", "$($B.Home)\.cursor", "$($B.Home)\.claude\skills\demo-skill" -Force | Out-Null
    Set-Content "$($B.Home)\.claude\skills\demo-skill\SKILL.md" "---`nname: demo-skill`ndescription: TEST DATA`n---`nTEST DATA"
    $out = Run 'connect-clients.ps1' @{ HomeRoot = $B.Home; DryRun = $true }
    Ok ($out -match 'would\s+write .*copilot-instructions\.md' -and -not (Test-Path "$($B.Home)\.copilot\copilot-instructions.md") -and -not (Test-Path "$($B.Home)\.copilot\skills")) 'B: connect-clients -DryRun lists Copilot changes, writes nothing'
    Ok ($out -match 'note\s+Cursor') 'B: Cursor gets a note (no user-level file to write)'
    $out = Run 'connect-clients.ps1' @{ HomeRoot = $B.Home }
    Ok ((Get-Content "$($B.Home)\.copilot\copilot-instructions.md" -Raw) -match 'generated from the vault') 'B: Copilot instructions written'
    Ok ((LinkType "$($B.Home)\.copilot\skills\demo-skill") -eq 'Junction') 'B: skill linked for Copilot'
    $out = Run 'connect-clients.ps1' @{ HomeRoot = $B.Home }
    Ok ($out -match 'same\s+.*copilot-instructions\.md') 'B: second run leaves the Copilot file unchanged'

    # 3. round trips and exclusions
    Set-Content "$($B.Home)\$vault\knowledge\from-b.md" 'TEST DATA from B'
    Ok (WaitFor { Test-Path "$($A.Home)\$vault\knowledge\from-b.md" } 90) 'B -> A: vault note'
    $memA = (Get-Content "$($A.Home)\$($cfg.stateDirName)\brain.json" -Raw | ConvertFrom-Json).memoryDir
    Set-Content "$memA\note_test.md" 'TEST DATA memory from A'
    Start-Sleep 15; Api $A '/rest/db/scan?folder=ai-memory' 'POST' | Out-Null   # stands in for the 5-minute rescan
    Ok (WaitFor { Test-Path "$memB\note_test.md" } 90) 'A -> B: memory note (different work-folder paths)'
    New-Item -ItemType Directory "$($A.Home)\.claude\hooks\state", "$($A.Home)\.claude\hooks\__pycache__" -Force | Out-Null
    Set-Content "$($A.Home)\.claude\hooks\state\s.json" '{}'; Set-Content "$($A.Home)\.claude\hooks\__pycache__\x.pyc" 'x'
    Set-Content "$($A.Home)\.claude\settings.json" '{"a":1}'
    Set-Content "$($A.Home)\.claude\hooks\py_syntax_check.py" @'
import ast, json, sys
p = json.load(sys.stdin).get("tool_input", {}).get("file_path", "")
try:
    ast.parse(open(p, encoding="utf-8").read())
except SyntaxError as e:
    print(f"Python syntax error in {p}", file=sys.stderr); sys.exit(2)
'@
    Set-Content "$($A.Home)\.claude\hooks\hooks.json" '{"hooks":[{"name":"py_syntax_check","event":"PostToolUse","matcher":"Write|Edit","timeout":15}]}'
    # The watcher can miss new files; the kit's 5-minute rescan covers that. Trigger the rescan now.
    Ok (@(Api $A '/rest/config/folders' | Where-Object { $_.rescanIntervalS -eq 300 }).Count -eq 3) 'A: 5-minute rescan on all folders'
    Api $A '/rest/db/scan?folder=ai-claude' 'POST' | Out-Null
    Ok (WaitFor { Test-Path "$($B.Home)\.claude\hooks\py_syntax_check.py" } 90) 'A -> B: hook file'
    Start-Sleep 5
    Ok (-not (Test-Path "$($B.Home)\.claude\hooks\state\s.json") -and -not (Test-Path "$($B.Home)\.claude\hooks\__pycache__")) 'hook temp files do not sync'
    Ok (-not (Test-Path "$($B.Home)\.claude\settings.json")) 'settings.json does not sync'

    # 4. hooks on B
    $out = Run 'register-hooks.ps1' @{ HomeRoot = $B.Home; PersonalMemory = $true; DryRun = $true }
    Ok ($out -match 'DRY RUN' -and $out -match 'run_shared_hook' -and -not (Test-Path "$($B.Home)\.claude\settings.json")) 'B: register-hooks -DryRun shows hooks, writes nothing'
    $out = Run 'register-hooks.ps1' @{ HomeRoot = $B.Home; PersonalMemory = $true }
    $s = Get-Content "$($B.Home)\.claude\settings.json" -Raw | ConvertFrom-Json
    Ok ($s.hooks.PostToolUse.Count -eq 1 -and $s.hooks.SessionStart.Count -eq 1) 'B: settings.json has shared hook + personal memory'
    $out = Run 'register-hooks.ps1' @{ HomeRoot = $B.Home; PersonalMemory = $true }
    $s = Get-Content "$($B.Home)\.claude\settings.json" -Raw | ConvertFrom-Json
    Ok ($s.hooks.PostToolUse.Count -eq 1 -and $s.hooks.SessionStart.Count -eq 1) 'B: register-hooks run twice adds no duplicates'
    $cmd = $s.hooks.PostToolUse[0].hooks[0].command
    Set-Content "$T\bad.py" 'def x(:'
    $payload = (@{ tool_input = @{ file_path = "$T\bad.py" } } | ConvertTo-Json -Compress)
    $null = $payload | cmd /c $cmd 2>&1; $code = $LASTEXITCODE
    Ok ($code -eq 2) "B: registered hook runs and blocks bad.py (exit $code)"
    Set-Content "$($B.Home)\.claude\personal-memory\MEMORY.md" '- [Home server](x.md) TEST DATA'
    $pm = '{}' | cmd /c $s.hooks.SessionStart[0].hooks[0].command
    Ok ($pm -match 'Home server') 'B: personal memory hook prints the local index'
    Ok (WaitFor { -not (Test-Path "$($A.Home)\.claude\personal-memory") } 5) 'personal memory stays on B'

    # 4a. optional helper hooks: off after install, on for this machine only
    $oh = "$($B.Home)\$($cfg.stateDirName)\optional-hooks"; $sB = "$($B.Home)\.claude\settings.json"
    $out = Run 'check.ps1' @{ HomeRoot = $B.Home }
    Ok ($out -match 'INFO\s+optional hooks\s+off' -and -not (Test-Path $oh)) 'B: optional hooks are off after the install'
    $was = Get-Content $sB -Raw
    $out = Run 'optional-hooks.ps1' @{ HomeRoot = $B.Home; On = $true; DryRun = $true }
    Ok ($out -match 'DRY RUN' -and (Get-Content $sB -Raw) -eq $was -and -not (Test-Path $oh)) 'B: optional-hooks -On -DryRun changes nothing'
    $out = Run 'optional-hooks.ps1' @{ HomeRoot = $B.Home; On = $true }
    $out = Run 'optional-hooks.ps1' @{ HomeRoot = $B.Home; On = $true }
    $s = Get-Content $sB -Raw | ConvertFrom-Json
    Ok ($s.hooks.UserPromptSubmit.Count -eq 2 -and @($s.hooks.PreToolUse).Count -eq 1 -and $s.hooks.PostToolUse.Count -eq 2 -and $s.hooks.SessionStart.Count -eq 1) 'B: optional-hooks -On twice registers four, keeps the shared ones'
    $out = Run 'check.ps1' @{ HomeRoot = $B.Home }
    Ok ($out -match 'INFO\s+optional hooks\s+on: context_guard, handoff_guard, py_syntax_check, subagent_turn_guard' -and $out -match 'PASS\s+hooks registered') 'B: check.ps1 lists the hooks that are on'
    $ohCmd = @($s.hooks.PostToolUse | ForEach-Object { $_.hooks } | Where-Object { $_.command -match 'optional-hooks' })[0].command
    $null = $payload | cmd /c $ohCmd 2>&1
    Ok ($LASTEXITCODE -eq 2) 'B: the registered optional hook runs'
    Ok (-not (Test-Path "$($A.Home)\$($cfg.stateDirName)\optional-hooks") -and -not (Test-Path "$($A.Home)\.claude\hooks\context_guard.py")) 'A: optional hooks stay on B'
    $out = Run 'optional-hooks.ps1' @{ HomeRoot = $B.Home; Off = $true }
    $s = Get-Content $sB -Raw | ConvertFrom-Json
    Ok (-not $s.hooks.PSObject.Properties['UserPromptSubmit'] -and $s.hooks.PostToolUse.Count -eq 1 -and $s.hooks.SessionStart.Count -eq 1) 'B: optional-hooks -Off removes only its own entries'

    # 4b. handoff format in the templates (both editions)
    $agentsA = Get-Content "$($A.Home)\$vault\AGENTS.md" -Raw -Encoding UTF8
    $claudeA = Get-Content "$($A.Home)\.claude\CLAUDE.md" -Raw -Encoding UTF8
    if ($cfg.language -eq 'vi') { $fromRx = 'B\u00e0n giao t\u1eeb: <m\u00e1y>'; $nextRx = '\u0110\u1ec1 xu\u1ea5t l\u00e0m ti\u1ebfp: <tr\u1ee3 l\u00fd>'; $pasteRx = 'Ti\u1ebfp n\u1ed1i phi\u00ean \[D\u1ef1 \u00e1n\] \(t\u1eeb ' }
    else { $fromRx = 'Handed off from: <machine>'; $nextRx = 'Suggested next: <assistant>'; $pasteRx = 'Continue \[Project\] \(from ' }
    Ok ($agentsA -match $fromRx -and $agentsA -match $nextRx -and $agentsA -match $pasteRx) 'templates: AGENTS.md has the handoff source, suggested-next and paste lines'
    Ok ($claudeA -match $fromRx -and $claudeA -match $nextRx -and $claudeA -match $pasteRx) 'templates: CLAUDE.md has the handoff source, suggested-next and paste lines'

    # 4c. optional plan-usage warnings (public edition only)
    $ugTool = Join-Path $Kit 'usage-guard.ps1'
    $ugDir = "$($B.Home)\$($cfg.stateDirName)\usage-guard"
    $sPath = "$($B.Home)\.claude\settings.json"
    $ugKey = 'CLAUDE_CODE_PLUGIN_DIRS'
    if ($Edition -eq 'public') {
        Ok ((Test-Path $ugTool) -and (Test-Path "$Kit\usage-guard\hooks\register.ts") -and (Test-Path "$Kit\usage-guard\.claude-plugin\plugin.json")) 'public: usage-guard tool and mod in the kit'
        $before = Get-Content $sPath -Raw
        $out = Run 'usage-guard.ps1' @{ HomeRoot = $B.Home; On = $true; DryRun = $true }
        Ok ($out -match 'DRY RUN' -and -not (Test-Path $ugDir) -and (Get-Content $sPath -Raw) -eq $before) 'B: usage-guard -On -DryRun changes nothing'
        $out = Run 'usage-guard.ps1' @{ HomeRoot = $B.Home; On = $true; Warn = 90; Prepare = 80 }
        Ok ($out -match 'Levels must rise' -and -not (Test-Path $ugDir)) 'B: usage-guard refuses levels that do not rise'
        $nBak = @(Get-ChildItem "$sPath.bak-*").Count
        $out = Run 'usage-guard.ps1' @{ HomeRoot = $B.Home; On = $true; Warn = 70; Prepare = 85; Handoff = 92 }
        $s = Get-Content $sPath -Raw | ConvertFrom-Json
        $want = ($ugDir -replace '\\', '/')
        Ok ($s.env.$ugKey -eq $want) 'B: usage-guard -On writes the env line'
        Ok ($s.hooks.PostToolUse.Count -eq 1 -and $s.hooks.SessionStart.Count -eq 1) 'B: usage-guard -On keeps the hooks'
        Ok (@(Get-ChildItem "$sPath.bak-*").Count -gt $nBak) 'B: usage-guard backs up settings.json'
        $reg = [IO.File]::ReadAllText("$ugDir\hooks\register.ts", [Text.Encoding]::UTF8)
        Ok ($reg -match 'const WARN = 70, PREPARE = 85, HANDOFF = 92' -and $reg.Contains([string][char]0x00B7)) 'B: mod copied with the chosen levels, UTF-8 intact'
        Ok (-not (Test-Path "$($B.Home)\.claude\hooks\usage-guard")) 'B: mod stays out of the synced config folder'
        $out = Run 'usage-guard.ps1' @{ HomeRoot = $B.Home; On = $true }
        $s = Get-Content $sPath -Raw | ConvertFrom-Json
        Ok (@($s.env.PSObject.Properties).Count -eq 1 -and $s.env.$ugKey -eq $want) 'B: usage-guard -On twice keeps one env line'
        $out = Run 'usage-guard.ps1' @{ HomeRoot = $B.Home }
        Ok ($out -match 'on \(levels 80/90/95%\)') 'B: usage-guard status shows on with levels'
        $out = Run 'check.ps1' @{ HomeRoot = $B.Home }
        Ok ($out -match 'PASS\s+usage warnings' -and $out -match 'All checks passed') 'B: check.ps1 reports usage warnings on'
        # someone else's plugin folder: refuse, leave it
        $s.env.$ugKey = 'X:/other-plugins'; Set-Content $sPath ($s | ConvertTo-Json -Depth 20)
        $out = Run 'usage-guard.ps1' @{ HomeRoot = $B.Home; On = $true }
        Ok ($out -match 'already points to another folder' -and (Get-Content $sPath -Raw | ConvertFrom-Json).env.$ugKey -eq 'X:/other-plugins') 'B: usage-guard -On leaves another plugin folder alone'
        $s.env.$ugKey = $want; Set-Content $sPath ($s | ConvertTo-Json -Depth 20)
        $out = Run 'usage-guard.ps1' @{ HomeRoot = $B.Home; Off = $true }
        $s = Get-Content $sPath -Raw | ConvertFrom-Json
        Ok (-not $s.PSObject.Properties['env'] -and -not (Test-Path $ugDir) -and $s.hooks.PostToolUse.Count -eq 1) 'B: usage-guard -Off removes the env line and the mod, keeps hooks'
        $out = Run 'check.ps1' @{ HomeRoot = $B.Home }
        Ok ($out -match 'INFO\s+usage warnings\s+off' -and $out -match 'All checks passed') 'B: check.ps1 reports usage warnings off'
    } else {
        Ok (-not (Test-Path $ugTool) -and -not (Test-Path "$Kit\usage-guard")) "${Edition}: no usage-guard in this edition"
        $out = Run 'check.ps1' @{ HomeRoot = $B.Home }
        Ok ($out -notmatch 'usage warnings') "${Edition}: check.ps1 does not mention usage warnings"
    }

    # 4d. a call that loses its connection is sent again
    $fl = "$T\flaky.txt"; $py = (Get-Command python).Source
    $srv = Start-Process $py -ArgumentList '-B', "`"$PSScriptRoot\flaky_server.py`"" -RedirectStandardOutput $fl -WindowStyle Hidden -PassThru
    $null = WaitFor { (Test-Path $fl) -and (Get-Content $fl -Raw) } 15
    $port = ([string](Get-Content $fl -Raw)).Trim()
    Set-Content "$T\retry.ps1" ". '$Kit\brain-common.ps1'; `$script:StKey = 'x'; `$script:StGui = 'http://127.0.0.1:$port'; (Invoke-St PATCH '/rest/config/gui' @{ a = 1 }).myID"
    $out = & $Shell -NoProfile -ExecutionPolicy Bypass -File "$T\retry.ps1" 2>&1 | Out-String; $script:lastOut = $out
    Ok ($out.Trim() -eq 'ok') 'a call cut off by a Syncthing restart is sent again'
    if (-not $srv.HasExited) { $srv.Kill() }

    # 5. check
    $out = Run 'check.ps1' @{ HomeRoot = $A.Home }
    Ok ($out -match 'FAIL\s+hooks registered\s+0 of 1') 'A: check.ps1 flags hooks not yet registered on A'
    $out = Run 'register-hooks.ps1' @{ HomeRoot = $A.Home }
    $out = Run 'check.ps1' @{ HomeRoot = $A.Home }; Ok ($out -match 'All checks passed') 'A: check.ps1 passes after register-hooks'
    if ($out -notmatch 'All checks passed') { Write-Host $out }
    $out = Run 'check.ps1' @{ HomeRoot = $B.Home }; Ok ($out -match 'All checks passed') "B: check.ps1 passes"
    if ($out -notmatch 'All checks passed') { Write-Host $out }

    # 5b. the sign-in task, with a throwaway task name (never the real one)
    $tk = "$T\kit-task\tools"; Copy-Item $Kit $tk -Recurse; Copy-Item (Join-Path (Split-Path $Kit) 'templates') "$T\kit-task\templates" -Recurse
    $te = Get-Content "$tk\edition.json" -Raw -Encoding UTF8 | ConvertFrom-Json
    $te.taskName = "Kit test $([guid]::NewGuid().ToString('N').Substring(0, 8))"
    [IO.File]::WriteAllText("$tk\edition.json", ($te | ConvertTo-Json), [Text.UTF8Encoding]::new($false))
    $realKit = $Kit; $Kit = $tk; $script:testTask = $te.taskName
    $out = Run 'check.ps1' @{ HomeRoot = $A.Home }
    Ok ($out -match 'INFO\s+start at sign-in\s+no task') 'A: check.ps1 says there is no sign-in task'
    $stA = "$($A.Home)\$($cfg.stateDirName)\syncthing"
    $gone = New-ScheduledTaskAction -Execute "$T\gone\syncthing.exe" -Argument "serve --home=`"$stA`""
    Register-ScheduledTask -TaskName $te.taskName -Action $gone | Out-Null
    $out = Run 'check.ps1' @{ HomeRoot = $A.Home }
    Ok ($out -match 'FAIL\s+start at sign-in\s+the program it starts is gone') 'A: check.ps1 flags a task whose program is gone'
    Ok ($out -match 'WARN\s+start at sign-in\s+on battery power') 'A: check.ps1 warns about a task that does not run on battery'
    $out = Run 'repair-task.ps1' @{ HomeRoot = $A.Home; DryRun = $true }
    Ok ($out -match 'DRY RUN' -and (Get-ScheduledTask $te.taskName).Actions[0].Execute -like '*gone*') 'A: repair-task -DryRun changes nothing'
    $out = Run 'repair-task.ps1' @{ HomeRoot = $A.Home; NoStart = $true }
    $ta = (Get-ScheduledTask $te.taskName).Actions[0]
    Ok ((Test-Path $ta.Execute) -and $ta.Arguments -match "gui-address=127\.0\.0\.1:$($A.Gui)") 'A: repair-task points the task at the real program'
    function OnBattery { $q = (Get-ScheduledTask $te.taskName).Settings; -not $q.DisallowStartIfOnBatteries -and -not $q.StopIfGoingOnBatteries }
    Ok (OnBattery) 'A: repair-task lets the task run on battery'
    # a task that works but still has Windows' default battery settings: a warning, repaired alone and by a new install
    $dflt = New-ScheduledTaskSettingsSet -ExecutionTimeLimit ([TimeSpan]::FromHours(7))
    Set-ScheduledTask -TaskName $te.taskName -Settings $dflt | Out-Null
    $out = Run 'check.ps1' @{ HomeRoot = $A.Home }
    Ok ($out -match 'WARN\s+start at sign-in' -and $out -match 'PASS\s+start at sign-in' -and $out -match 'All checks passed') 'A: battery alone is a warning, not a failure'
    $out = Run 'repair-task.ps1' @{ HomeRoot = $A.Home; NoStart = $true }
    Ok ((OnBattery) -and (Get-ScheduledTask $te.taskName).Settings.ExecutionTimeLimit -eq 'PT7H') 'A: repair-task fixes battery alone, keeps other settings'
    Set-ScheduledTask -TaskName $te.taskName -Settings (New-ScheduledTaskSettingsSet) | Out-Null
    $out = Run 'install.ps1' @{ WorkFolder = "$($A.Home)\work"; HomeRoot = $A.Home; GuiPort = $A.Gui; ListenPort = $A.Listen; NoWinget = $true; NoSkills = $true }
    Ok ((OnBattery) -and $out -match 'updated task') 'A: running install again fixes the battery settings of an old task'
    $out = Run 'check.ps1' @{ HomeRoot = $A.Home }
    Ok ($out -notmatch 'WARN\s+start at sign-in') 'A: no battery warning after the repair'
    Disable-ScheduledTask $te.taskName | Out-Null
    $out = Run 'check.ps1' @{ HomeRoot = $A.Home }
    Ok ($out -match 'FAIL\s+start at sign-in\s+the task is turned off') 'A: check.ps1 flags a task that is turned off'
    $out = Run 'repair-task.ps1' @{ HomeRoot = $A.Home; NoStart = $true }
    $out = Run 'check.ps1' @{ HomeRoot = $A.Home }
    Ok ($out -match 'PASS\s+start at sign-in') 'A: check.ps1 passes after the repair'
    $out = Run 'repair-task.ps1' @{ HomeRoot = $B.Home; NoStart = $true }
    Ok ($out -match 'starts another brain' -and (Get-ScheduledTask $te.taskName).Actions[0].Arguments -match "$($A.Gui)") "B: repair-task leaves another brain's task alone"
    $Kit = $realKit

    # 6. move B's data to another root, then sync again
    $out = Run 'move-data.ps1' @{ HomeRoot = $B.Home; DataRoot = "$T\B-data"; AppNames = @('no-such-app') }
    Ok ($out -match 'Done\. Old copies') 'B: move-data finished'
    if ($out -notmatch 'Done\. Old copies') { Write-Host $out }
    Ok ((LinkType "$($B.Home)\.claude") -eq 'Junction' -and (LinkType "$($B.Home)\$vault") -eq 'Junction') 'B: move-data left junctions'
    Ok (Test-Path "$T\B-data\.claude\CLAUDE.md") 'B: data at new root'
    Set-Content "$($A.Home)\$vault\knowledge\after-move.md" 'TEST DATA after move'
    Ok (WaitFor { Test-Path "$T\B-data\$vault\knowledge\after-move.md" } 90) 'A -> B after move: still syncing'
    $out = Run 'check.ps1' @{ HomeRoot = $B.Home }; Ok ($out -match 'All checks passed') 'B: check.ps1 passes after move'
    if ($out -notmatch 'All checks passed') { Write-Host $out }

    # 6b. move to a new machine over Syncthing (tests\move_test.py covers what is packed and merged)
    $nameB = @(Api $A '/rest/config/devices' | Where-Object { $_.deviceID -eq $idB })[0].name
    $nameA = @(Api $B '/rest/config/devices' | Where-Object { $_.deviceID -eq $idA })[0].name
    $chatDir = "$($A.Home)\.claude\projects\" + ("$($A.Home)\work\sub" -replace '[^A-Za-z0-9]', '-')
    New-Item -ItemType Directory $chatDir -Force | Out-Null
    [IO.File]::WriteAllText("$chatDir\old-chat.jsonl", (@{ cwd = "$($A.Home)\work\sub"; t = 'TEST DATA' } | ConvertTo-Json -Compress) + "`n")
    $pack = "$($A.Home)\$($cfg.stateDirName)-move"
    $out = Run 'move-machine.ps1' @{ HomeRoot = $A.Home; Export = $true; PeerName = $nameB; DryRun = $true }
    Ok ($out -match 'DRY RUN' -and -not (Test-Path $pack)) 'A: move-machine -Export -DryRun writes nothing'
    $out = Run 'move-machine.ps1' @{ HomeRoot = $A.Home; Export = $true; PeerName = $nameB }
    Ok ((Test-Path "$pack\manifest.json") -and @(Api $A '/rest/config/folders' | Where-Object { $_.id -eq 'ai-move' -and $_.type -eq 'sendonly' }).Count -eq 1) 'A: move-machine -Export packs and shares the package'
    $out = Run 'move-machine.ps1' @{ HomeRoot = $B.Home; Import = $true; PeerName = $nameA; WaitMinutes = 3 }
    $got = @(Get-ChildItem "$T\B-data\.claude\projects" -Recurse -Filter 'old-chat.jsonl')
    Ok ($got.Count -eq 1 -and (Get-Content $got[0].FullName -Raw | ConvertFrom-Json).cwd -eq "$($B.Home)\work\sub") 'B: move-machine -Import receives it over Tailscale and rewrites the paths'
    $out = (Run 'move-machine.ps1' @{ HomeRoot = $B.Home; Cleanup = $true }) + (Run 'move-machine.ps1' @{ HomeRoot = $A.Home; Cleanup = $true })
    # Syncthing may hold the empty folder a little longer (checked again at the end); nothing may be left in it.
    Ok (-not @(Get-ChildItem $pack, "$($B.Home)\$($cfg.stateDirName)-move" -Recurse -Force -ErrorAction SilentlyContinue) -and @(Api $A '/rest/config/folders').Count -eq 3 -and @(Api $B '/rest/config/folders').Count -eq 3) 'A and B: move-machine -Cleanup removes the package and the share'

    # 7. take B out of the brain, then clean B up. Nothing may disappear on A.
    $history = "$($B.Home)\.claude\projects\some-project\chat.jsonl"
    New-Item -ItemType Directory (Split-Path $history) -Force | Out-Null; Set-Content $history '{"TEST":"DATA"}'
    $out = Run 'register-hooks.ps1' @{ HomeRoot = $B.Home }
    function Snap { @(Get-ChildItem "$($A.Home)\$vault", "$($A.Home)\.claude" -Recurse -File -Force | Where-Object { $_.FullName -notmatch '\\\.st(folder|versions)\\' } | ForEach-Object { "$($_.FullName)|$($_.Length)" } | Sort-Object) -join "`n" }
    $snapA = Snap
    $bName = @(Api $A '/rest/config/devices' | Where-Object { $_.deviceID -eq $idB })[0].name
    $out = Run 'remove-peer.ps1' @{ HomeRoot = $A.Home; PeerName = $bName; DryRun = $true }
    Ok ($out -match 'DRY RUN' -and @(Api $A '/rest/config/devices').Count -eq 2) 'A: remove-peer -DryRun changes nothing'
    $out = Run 'remove-peer.ps1' @{ HomeRoot = $A.Home; PeerName = 'no-such-machine'; Yes = $true }
    Ok ($out -match 'No paired machine' -and @(Api $A '/rest/config/devices').Count -eq 2) 'A: remove-peer refuses an unknown name'
    $out = Run 'retire.ps1' @{ HomeRoot = $B.Home; DeleteLocalCopy = $true; Yes = $true }
    Ok ($out -match 'still paired' -and (Test-Path "$T\B-data\$vault\AGENTS.md") -and (Api $B '/rest/system/status').myID) 'B: retire -DeleteLocalCopy refuses while B is paired'
    $out = Run 'remove-peer.ps1' @{ HomeRoot = $A.Home; PeerName = $bName; Yes = $true }
    Ok (@(Api $A '/rest/config/devices').Count -eq 1 -and -not @(Api $A '/rest/config/folders' | Where-Object { @($_.devices).Count -ne 1 })) 'A: remove-peer removes B and unshares all folders'
    # Another program holds B's config.xml for 3 seconds, as a virus scanner can: the change must still be saved.
    $confB = "$($B.Home)\$($cfg.stateDirName)\syncthing\config.xml"
    Set-Content "$T\hold.ps1" "`$f = [IO.File]::Open('$confB', 'Open', 'Read', 'Read'); Set-Content '$T\held.txt' 1; Start-Sleep 3; `$f.Dispose()"
    Start-Process powershell -ArgumentList '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', "`"$T\hold.ps1`"" -WindowStyle Hidden
    Ok (WaitFor { Test-Path "$T\held.txt" } 20) 'B: config.xml is held by another program'
    $out = Run 'remove-peer.ps1' @{ HomeRoot = $B.Home; All = $true; Yes = $true }
    Ok (@(Api $B '/rest/config/devices').Count -eq 1) 'B: remove-peer -All unpairs B'
    $out = Run 'retire.ps1' @{ HomeRoot = $B.Home; DryRun = $true; DeleteLocalCopy = $true }
    Ok ($out -match 'DRY RUN' -and (Test-Path "$T\B-data\$vault\AGENTS.md") -and (Api $B '/rest/system/status').myID) 'B: retire -DryRun changes nothing'
    $Kit = $tk   # the throwaway task belongs to A
    $out = Run 'retire.ps1' @{ HomeRoot = $B.Home; Yes = $true }
    $up = $true; try { $null = Api $B '/rest/system/status' } catch { $up = $false }
    Ok (-not $up -and $out -match 'All files are still here' -and (Test-Path "$T\B-data\$vault\AGENTS.md")) 'B: retire stops Syncthing and keeps the files'
    Ok ([bool](Get-ScheduledTask $te.taskName -ErrorAction SilentlyContinue)) 'B: retire leaves another brain''s task alone'
    $out = Run 'retire.ps1' @{ HomeRoot = $B.Home; DeleteLocalCopy = $true; Yes = $true }
    Ok ($out -match 'Deleted this machine' -and -not (Test-Path "$($B.Home)\$vault") -and -not (Test-Path "$T\B-data\$vault") -and -not (Test-Path "$T\B-data\.claude\rules") -and -not (Test-Path $memB) -and -not (Test-Path "$T\B-data\$($cfg.stateDirName)")) 'B: retire -DeleteLocalCopy deletes the copy, moved folders included'
    Ok ((Test-Path $history) -and (Test-Path "$($B.Home)\.claude\settings.json") -and (Get-Content "$($B.Home)\.claude\settings.json" -Raw) -notmatch 'run_shared_hook') 'B: history and settings stay, the kit''s hooks are out of settings.json'
    Api $A '/rest/db/scan' 'POST' | Out-Null; Start-Sleep 8
    Ok ((Snap) -eq $snapA) 'A: every file is still there after B was deleted'
    $out = Run 'retire.ps1' @{ HomeRoot = $A.Home; Yes = $true }
    Ok (-not (Get-ScheduledTask $te.taskName -ErrorAction SilentlyContinue) -and (Snap) -eq $snapA) 'A: retire removes its own task, keeps the files'
    $Kit = $realKit
    $out = Run 'move-machine.ps1' @{ HomeRoot = $A.Home; Cleanup = $true }
    Ok (-not (Test-Path $pack)) 'A: no package folder is left once Syncthing has stopped'
}
catch { $fails++; Write-Host "ERROR: $_" -ForegroundColor Red; Write-Host $_.ScriptStackTrace; Show-LastOutput }
finally {
    if ($script:testTask) { Unregister-ScheduledTask -TaskName $script:testTask -Confirm:$false -ErrorAction SilentlyContinue }
    foreach ($m in $A, $B) { try { Api $m '/rest/system/shutdown' 'POST' | Out-Null } catch { } }
    Start-Sleep 3
    Ok ((Test-Path "$env:USERPROFILE\Sync") -eq $realSync) 'no default Sync folder created in the real profile'
    if (-not $Keep) {
        # remove junctions first (never recurse through them), then the test tree
        Get-ChildItem $T -Recurse -Force -Attributes ReparsePoint -ErrorAction SilentlyContinue | Sort-Object { $_.FullName.Length } -Descending |
            ForEach-Object { [IO.Directory]::Delete($_.FullName, $false) }
        Remove-Item $T -Recurse -Force
    }
    Write-Host "`n$($results.Count) checks, $fails failed." -ForegroundColor $(if ($fails) { 'Red' } else { 'Green' })
}
if ($fails) { exit 1 }
