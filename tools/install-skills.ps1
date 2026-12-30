<#
.SYNOPSIS
  Copies the kit's skills to ~/.claude/skills. A skill you already have under the same name is never touched.
    install-skills.ps1 -DryRun            # list what would be copied
    install-skills.ps1 [-Name tdd,dax]    # all skills, or only these
  Run it from the downloaded kit folder, on the machine where your brain started: skills sync to the others.
  On a machine that joined a brain it stops, unless you add -Force.
  install.ps1 calls it with -OnlyNew: a skill you deleted after an earlier install does not come back by itself.
#>
param([string[]]$Name = @(), [string]$HomeRoot, [switch]$DryRun, [switch]$Force, [switch]$OnlyNew)
. (Join-Path $PSScriptRoot 'brain-common.ps1')
$P = Get-BrainPaths -HomeRoot $HomeRoot
$src = Join-Path (Split-Path $PSScriptRoot -Parent) 'skills'
if (-not (Test-Path -LiteralPath (Join-Path $src 'README.md'))) { throw 'No skills next to these tools. Run this from the downloaded kit folder.' }
$B = Read-BrainJson $P.BrainJson
if ($B -and $B.PSObject.Properties['role'] -and $B.role -eq 'joined' -and -not $Force) {
    Write-Host 'This machine joined a brain, so its skills arrive by sync. Run this on the first machine, or add -Force.' -ForegroundColor Yellow
    return
}
$names = @($Name | ForEach-Object { $_ -split ',' } | ForEach-Object { $_.Trim() } | Where-Object { $_ })
$all = @(Get-ChildItem -LiteralPath $src -Directory)
$unknown = @($names | Where-Object { $all.Name -notcontains $_ })
if ($unknown) { throw "Not in this kit: $($unknown -join ', '). See skills\README.md." }
$offeredFile = Join-Path $P.State 'skills-offered.txt'
$offered = @(if (Test-Path -LiteralPath $offeredFile) { Get-Content -LiteralPath $offeredFile })
if ($OnlyNew) { $all = @($all | Where-Object { $offered -notcontains $_.Name }) }
$dst = Join-Path $P.Config 'skills'
$new = @(); $kept = @()
foreach ($s in $all | Where-Object { -not $names -or $names -contains $_.Name }) {
    $to = Join-Path $dst $s.Name
    # Whole folders only: mixing files into a skill of the same name could break it. -Force also sees broken links.
    if (Get-Item -LiteralPath $to -Force -ErrorAction SilentlyContinue) { $kept += $s.Name; continue }
    if (-not $DryRun) {
        New-Item -ItemType Directory -Path $dst -Force | Out-Null
        # Copy under another name first, so an interrupted copy never looks like a finished skill.
        $tmp = Join-Path $P.State "skill-copy-$($s.Name)"
        if (Test-Path -LiteralPath $tmp) { Remove-Item -LiteralPath $tmp -Recurse -Force }
        New-Item -ItemType Directory -Path $P.State -Force | Out-Null
        Copy-Item -LiteralPath $s.FullName -Destination $tmp -Recurse
        Move-Item -LiteralPath $tmp -Destination $to
    }
    $new += $s.Name
}
Write-Host "  $(if ($DryRun) { 'would add' } else { 'added' }) $($new.Count) skill(s)$(if ($new) { ': ' + ($new -join ', ') })"
if (-not $DryRun) {
    $list = @($offered) + $new + $kept | Where-Object { $_ } | Sort-Object -Unique
    if ($list) { Write-Utf8 $offeredFile ((@($list) -join "`n") + "`n") }
}
if ($kept) { Write-Host "  kept your own: $($kept -join ', ')" -ForegroundColor Yellow }
