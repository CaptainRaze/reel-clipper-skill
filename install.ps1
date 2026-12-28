param(
    [string]$TargetDir = "$HOME\.gemini\config\skills\reel-clipper"
)

$ErrorActionPreference = "Stop"
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path

Write-Host "Installing reel-clipper skill to: $TargetDir" -ForegroundColor Cyan
New-Item -ItemType Directory -Force -Path $TargetDir | Out-Null
Copy-Item -Recurse -Force (Join-Path $ScriptDir "skills\reel-clipper\*") $TargetDir

Write-Host "Skill files copied!" -ForegroundColor Green

$py = Get-Command python -ErrorAction SilentlyContinue
if (-not $py) { $py = Get-Command py -ErrorAction SilentlyContinue }
if ($py) {
    Write-Host "`nChecking environment..." -ForegroundColor Cyan
    & $py.Source (Join-Path $TargetDir "scripts\check_env.py")
} else {
    Write-Host "Note: Python 3.10+ is required to run the video clipping scripts." -ForegroundColor Yellow
}

Write-Host "`nDone! Try asking your AI:" -ForegroundColor Green
Write-Host '  /reel-clipper use this skill to clip this video into reels video link "https://youtube.com/watch?v=..."'
