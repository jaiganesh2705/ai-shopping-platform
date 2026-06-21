$ErrorActionPreference = 'Stop'

function Test-PortListening {
    param(
        [Parameter(Mandatory = $true)]
        [int]$Port
    )

    try {
        $tcpClient = New-Object System.Net.Sockets.TcpClient
        $async = $tcpClient.BeginConnect('127.0.0.1', $Port, $null, $null)
        $wait = $async.AsyncWaitHandle.WaitOne(400)
        if (-not $wait) {
            $tcpClient.Close()
            return $false
        }

        $tcpClient.EndConnect($async)
        $tcpClient.Close()
        return $true
    } catch {
        return $false
    }
}

function Start-ServiceIfNeeded {
    param(
        [Parameter(Mandatory = $true)]
        [string]$Name,

        [Parameter(Mandatory = $true)]
        [string]$WorkingDirectory,

        [Parameter(Mandatory = $true)]
        [string]$Command,

        [Parameter(Mandatory = $true)]
        [int]$Port
    )

    if (Test-PortListening -Port $Port) {
        Write-Host "[SKIP] $Name already running on port $Port"
        return
    }

    Write-Host "[START] $Name on port $Port"
    Start-Process powershell -ArgumentList @(
        '-NoExit',
        '-Command',
        "Set-Location '$WorkingDirectory'; $Command"
    ) | Out-Null

    $maxAttempts = 30
    for ($i = 0; $i -lt $maxAttempts; $i++) {
        Start-Sleep -Seconds 1
        if (Test-PortListening -Port $Port) {
            Write-Host "[OK] $Name is running on port $Port"
            return
        }
    }

    Write-Host "[WARN] $Name launch requested but port $Port not confirmed yet"
}

$repoRoot = Split-Path -Parent $PSScriptRoot

$userServiceDir = Join-Path $repoRoot 'backend/user-service'
$productServiceDir = Join-Path $repoRoot 'backend/product-service'
$frontendDir = Join-Path $repoRoot 'frontend'

Start-ServiceIfNeeded -Name 'user-service' -WorkingDirectory $userServiceDir -Command 'python -m uvicorn app.main:app --host 0.0.0.0 --port 8000' -Port 8000
Start-ServiceIfNeeded -Name 'product-service' -WorkingDirectory $productServiceDir -Command 'python -m uvicorn app.main:app --host 0.0.0.0 --port 8001' -Port 8001
Start-ServiceIfNeeded -Name 'frontend' -WorkingDirectory $frontendDir -Command 'npm run dev -- --host 0.0.0.0 --port 5173' -Port 5173

Write-Host ''
Write-Host 'Service URLs:'
Write-Host '  User service:    http://localhost:8000/api/v1/users/health'
Write-Host '  Product service: http://localhost:8001/api/v1/categories/health'
Write-Host '  Frontend:        http://localhost:5173'
