<#
.SYNOPSIS
Prepare and run the local API: start the development database, sync locked Python dependencies, apply migrations, check port 8000, and run Uvicorn. Run from a development checkout; this script performs setup and database migrations.
#>

$ErrorActionPreference = "Stop"

$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
$BackendDir = Join-Path $Root "backend"
$BackendPort = 8000

# Print a labeled step and run its script block in this foreground terminal.
function Invoke-Step {
    param(
        [string]$Label,
        [scriptblock]$Command
    )

    Write-Host ""
    Write-Host "==> $Label" -ForegroundColor Cyan
    & $Command
}

# Successful binding returns without output; two failed probes report listeners
# and throw. Always dispose probes so the check itself does not hold the port.
function Test-PortAvailable {
    param([int]$Port)

    $Probe = [System.Net.Sockets.TcpListener]::new(
        [System.Net.IPAddress]::Loopback,
        $Port
    )
    try {
        $Probe.Start()
        return
    }
    catch {
        $Listeners = @(Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue)
    }
    finally {
        $Probe.Stop()
    }

    # Give a recently stopped listener a brief chance to release its socket.
    Start-Sleep -Milliseconds 500
    $RetryProbe = [System.Net.Sockets.TcpListener]::new(
        [System.Net.IPAddress]::Loopback,
        $Port
    )
    try {
        $RetryProbe.Start()
        return
    }
    catch {
    }
    finally {
        $RetryProbe.Stop()
    }

    Write-Host ""
    Write-Host "Port $Port is already in use." -ForegroundColor Red
    Write-Host "That usually means an old backend server is still running." -ForegroundColor Yellow
    Write-Host ""
    $Listeners | ForEach-Object {
        $Process = Get-Process -Id $_.OwningProcess -ErrorAction SilentlyContinue
        $ProcessName = if ($Process) { $Process.ProcessName } else { "unknown" }
        Write-Host "PID $($_.OwningProcess) ($ProcessName) is listening on port $Port."
    }
    Write-Host ""
    Write-Host "Run .\stop-dev.ps1, then run .\dev-backend.ps1 again." -ForegroundColor Yellow
    throw "Port $Port is already in use."
}

try {
    Invoke-Step "Starting PostgreSQL" {
        Set-Location $Root
        docker compose up -d db
    }

    Invoke-Step "Checking backend port" {
        Test-PortAvailable -Port $BackendPort
    }

    Invoke-Step "Preparing backend" {
        Set-Location $BackendDir
        uv sync --locked
        # Bring the local database schema to the checked-out revision before serving.
        uv run alembic upgrade head
    }

    Invoke-Step "Starting backend" {
        Set-Location $BackendDir
        uv run uvicorn app.main:app --reload --port $BackendPort
    }
}
finally {
    # Return to the repository after Uvicorn exits or setup raises an error.
    Set-Location $Root
}
