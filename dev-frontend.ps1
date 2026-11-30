<#
.SYNOPSIS
Install locked frontend dependencies and run Vite in the current terminal. The script sets the process-local API base for the local launch.
#>

$ErrorActionPreference = "Stop"

$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
$FrontendDir = Join-Path $Root "frontend"
# This process setting overrides env-file routing for the local launch.
$env:VITE_API_BASE_URL = "/api"

# Keep npm output attached to this terminal, with a visible setup/start label.
function Invoke-Step {
    param(
        [string]$Label,
        [scriptblock]$Command
    )

    Write-Host ""
    Write-Host "==> $Label" -ForegroundColor Cyan
    & $Command
}

Invoke-Step "Preparing frontend" {
    Set-Location $FrontendDir
    # Reproduce the lockfile; do not resolve a new dependency tree for startup.
    npm ci
}

Invoke-Step "Starting frontend" {
    Set-Location $FrontendDir
    npm.cmd run dev
}
