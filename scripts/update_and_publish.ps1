$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $PSScriptRoot
Set-Location $RepoRoot

Write-Host "[1/3] Collecting daily events (07:00 ~ next day 06:59 KST)..."
python scripts/collect_events.py --output-dir docs/data --max-posts 180
if ($LASTEXITCODE -ne 0) {
    throw "Event collection failed with exit code $LASTEXITCODE"
}

Write-Host "[2/3] Checking git status..."
$hasRemote = (git remote) -contains "origin"
git add docs/data

$diff = git diff --cached --name-only
if (-not $diff) {
    Write-Host "[OK] No data changes since last update."
    exit 0
}

$nowKst = [System.TimeZoneInfo]::ConvertTimeBySystemTimeZoneId([DateTime]::UtcNow, "Korea Standard Time").ToString("yyyy-MM-dd HH:mm")
git commit -m "chore(data): daily event update ($nowKst KST)"

if ($hasRemote) {
    Write-Host "[3/3] Syncing and pushing to GitHub Pages..."
    git pull --rebase origin main
    git push origin main
    Write-Host "[OK] Published updated event dashboard to GitHub Pages!"
} else {
    Write-Host "[OK] Committed locally (no git remote configured yet)."
}
