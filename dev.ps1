<#
.SYNOPSIS
Print the supported two-terminal development workflow. This compatibility entry point does not start servers; use dev-backend.ps1 and dev-frontend.ps1 for visible logs.
#>

$ErrorActionPreference = "Stop"

Write-Host ""
Write-Host "ApplyHuddle now uses two VS Code terminals for live logs:" -ForegroundColor Cyan
Write-Host ""
Write-Host "Terminal 1:"
Write-Host "  .\dev-backend.ps1" -ForegroundColor Yellow
Write-Host ""
Write-Host "Terminal 2:"
Write-Host "  .\dev-frontend.ps1" -ForegroundColor Yellow
Write-Host ""
Write-Host "This keeps backend and frontend logs visible in VS Code without opening extra windows."
Write-Host ""
