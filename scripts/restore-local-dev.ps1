Param(
    [switch]$SkipDbRestore,
    [switch]$Force
)

$ErrorActionPreference = "Stop"

$repoRoot = Split-Path -Parent $PSScriptRoot
Set-Location $repoRoot

$userEnvTemplate = Join-Path $repoRoot "backend/user-service/.env.local-dev"
$userEnvTarget = Join-Path $repoRoot "backend/user-service/.env"
$productEnvTemplate = Join-Path $repoRoot "backend/product-service/.env.local-dev"
$productEnvTarget = Join-Path $repoRoot "backend/product-service/.env"

$userDbBackup = Join-Path $repoRoot "backups/latest/backend/user-service/users.db"
$userDbTarget = Join-Path $repoRoot "backend/user-service/users.db"
$productDbBackup = Join-Path $repoRoot "backups/latest/backend/product-service/products.db"
$productDbTarget = Join-Path $repoRoot "backend/product-service/products.db"

function Copy-Safely {
    param(
        [Parameter(Mandatory = $true)] [string]$From,
        [Parameter(Mandatory = $true)] [string]$To,
        [Parameter(Mandatory = $true)] [string]$Label
    )

    if (-not (Test-Path $From)) {
        Write-Host "[WARN] Missing $Label source: $From" -ForegroundColor Yellow
        return
    }

    if ((Test-Path $To) -and -not $Force) {
        Write-Host "[INFO] $Label target exists, skipped (use -Force to overwrite): $To" -ForegroundColor Cyan
        return
    }

    Copy-Item -Path $From -Destination $To -Force
    Write-Host "[OK] $Label restored: $To" -ForegroundColor Green
}

Write-Host "Restoring local dev branch assets..." -ForegroundColor White

Copy-Safely -From $userEnvTemplate -To $userEnvTarget -Label "user-service .env"
Copy-Safely -From $productEnvTemplate -To $productEnvTarget -Label "product-service .env"

if (-not $SkipDbRestore) {
    Copy-Safely -From $userDbBackup -To $userDbTarget -Label "user-service users.db"
    Copy-Safely -From $productDbBackup -To $productDbTarget -Label "product-service products.db"
} else {
    Write-Host "[INFO] DB restore skipped by flag -SkipDbRestore" -ForegroundColor Cyan
}

Write-Host "Done. You can now start services:" -ForegroundColor White
Write-Host "  1) cd backend/user-service ; python -m uvicorn app.main:app --host 127.0.0.1 --port 8000"
Write-Host "  2) cd backend/product-service ; python -m uvicorn app.main:app --host 127.0.0.1 --port 8001"
Write-Host "  3) cd frontend ; npx vite --host 127.0.0.1 --port 5175 --strictPort"
