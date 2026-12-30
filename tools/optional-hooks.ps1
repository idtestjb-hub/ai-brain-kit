<#
.SYNOPSIS
  Optional helper hooks for this machine: on, off or status. They are off until you turn them on.
    optional-hooks.ps1                                  # status only, changes nothing
    optional-hooks.ps1 -On                              # all four
    optional-hooks.ps1 -On context_guard,handoff_guard  # only these
    optional-hooks.ps1 -Off
  context_guard        warns when a session gets long
  handoff_guard        stops a handoff while background work is running
  subagent_turn_guard  stops a sub-agent after 300 tool calls
  py_syntax_check      checks a Python file right after an edit
  The hooks are copied to this machine (they do not sync) and added to ~/.claude/settings.json, after a backup.
#>
param(
    [switch]$On,
    [switch]$Off,
    [Parameter(Position = 0)][string[]]$Name = @(),
    [switch]$InstallPython,
    [string]$HomeRoot,
    [switch]$DryRun
)
. (Join-Path $PSScriptRoot 'brain-common.ps1')
if ($On -and $Off) { throw 'Use -On or -Off, not both.' }
$P = Get-BrainPaths -HomeRoot $HomeRoot
$py = Find-Python
if (-not $py -and $On -and $InstallPython -and -not $DryRun) {
    winget install -e --id Python.Python.3.12 --source winget --scope user --silent --accept-package-agreements --accept-source-agreements --disable-interactivity | Out-Host
    $py = Find-Python
}
if (-not $py) {
    if (-not $On) { Write-Host 'Optional hooks: off (they need Python 3, which is not installed).'; return }
    throw 'No Python found. Install Python 3 (or run again with -InstallPython). Hooks need it.'
}
$a = @('-B', (Join-Path $PSScriptRoot 'optional_hooks.py'), '--config', $P.Config, '--state', $P.State, '--lang', $P.Edition.language)
if ($On -or $Off) { $a += $(if ($On) { '--on' } else { '--off' }); $a += @($Name | Where-Object { $_ }) }
if ($DryRun) { $a += '--dry-run' }
& $py @a
if ($LASTEXITCODE) { throw 'The optional hooks were not changed. The line above says why.' }
