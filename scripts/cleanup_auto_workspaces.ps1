$ErrorActionPreference = "SilentlyContinue"
$orca = if ($env:ORCA_CLI_COMMAND) { $env:ORCA_CLI_COMMAND } else { "C:\Users\jhrhee\AppData\Local\Programs\orca\resources\bin\orca.exe" }

$listJson = & $orca worktree list --json | ConvertFrom-Json
if (-not $listJson -or -not $listJson.ok) { exit 0 }

$currentId = $null
try {
    $curJson = & $orca worktree current --json | ConvertFrom-Json
    if ($curJson -and $curJson.ok) { $currentId = $curJson.result.worktree.id }
} catch {}

# Safety guard: ONLY remove temporary automation workspaces matching auto-7-run-*
$targets = @($listJson.result.worktrees | Where-Object { $_.displayName -match '^auto-7-run-' })

# Remove non-current leftover automation workspaces first
foreach ($wt in $targets | Where-Object { $_.id -ne $currentId }) {
    Write-Host "[cleanup] Removing leftover automation workspace: $($wt.displayName)"
    & $orca worktree rm --worktree "id:$($wt.id)" --json | Out-Null
}

# Finally close the current temporary automation workspace itself
foreach ($wt in $targets | Where-Object { $_.id -eq $currentId }) {
    Write-Host "[cleanup] Closing current automation workspace: $($wt.displayName)"
    & $orca worktree rm --worktree "id:$($wt.id)" --json | Out-Null
}
