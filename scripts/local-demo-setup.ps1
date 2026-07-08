# =============================================================================
# local-demo-setup.ps1  --  Local demo helper
#
# Usage (from repo root):
#   .\scripts\local-demo-setup.ps1 seed      # migrate + seed categories + products
#   .\scripts\local-demo-setup.ps1 images    # start local image file server on :9000
#   .\scripts\local-demo-setup.ps1 backup    # backup products.db
#   .\scripts\local-demo-setup.ps1 restore   # restore products.db from backup
#   .\scripts\local-demo-setup.ps1 status    # show DB and backup state
# =============================================================================

param([string]$Command = 'help')

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
$ScriptDir         = Split-Path -Parent $MyInvocation.MyCommand.Path
$ProductServiceDir = (Resolve-Path (Join-Path $ScriptDir '..\backend\product-service')).Path
$DbFile            = Join-Path $ProductServiceDir 'products.db'
$BackupDir         = Join-Path $HOME 'ai-shopping-demo-backup'
$BackupFile        = Join-Path $BackupDir 'products.db'
$ImageAssetsDir    = 'C:\Project\cs-pcs-gcp-cr-10055-ecommerce-poc-assets'

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
function Info    { param($m) Write-Host "[INFO]  $m" -ForegroundColor Cyan }
function OK      { param($m) Write-Host "[OK]    $m" -ForegroundColor Green }
function Fail    { param($m) Write-Host "[ERROR] $m" -ForegroundColor Red; exit 1 }
function Sep     { Write-Host '---------------------------------------------------------------' }

function Get-Python {
    $py = Get-Command python -ErrorAction SilentlyContinue
    if (-not $py) { Fail 'Python not found. Install Python 3 and retry.' }
    return $py.Source
}

# ---------------------------------------------------------------------------
# seed
# ---------------------------------------------------------------------------
function Invoke-Seed {
    Sep
    Info 'Starting local SQLite seed for demo...'
    Sep

    $python = Get-Python
    Push-Location $ProductServiceDir
    try {
        $env:PYTHONPATH              = $ProductServiceDir
        $env:DATABASE_URL            = 'sqlite:///./products.db'
        $env:GCS_SIGNED_URLS_ENABLED = 'false'
        $env:PRODUCT_IMAGE_BASE_URL  = 'http://localhost:9000'

        Info 'Step 1/3 - Running Alembic migrations...'
        & $python -m alembic upgrade head
        if ($LASTEXITCODE -ne 0) { Fail 'Alembic migration failed.' }
        OK 'Migrations applied.'

        Info 'Step 2/3 - Seeding categories...'
        & $python scripts/seed_categories.py
        if ($LASTEXITCODE -ne 0) { Fail 'Category seeding failed.' }
        OK 'Categories seeded.'

        Info 'Step 3/3 - Seeding products...'
        & $python scripts/seed_products.py
        if ($LASTEXITCODE -ne 0) { Fail 'Product seeding failed.' }
        OK 'Products seeded.'

        Sep
        OK "Seed complete. DB: $DbFile"
        Write-Host ''
        Write-Host 'Next: run  .\scripts\local-demo-setup.ps1 backup  to save a copy.'
        Sep
    } finally {
        Pop-Location
    }
}

# ---------------------------------------------------------------------------
# images  -- Start local static file server for product images
# ---------------------------------------------------------------------------
function Invoke-Images {
    Sep
    if (-not (Test-Path $ImageAssetsDir)) {
        Fail "Image assets folder not found: $ImageAssetsDir"
    }
    Info "Starting image file server at http://localhost:9000"
    Info "Serving: $ImageAssetsDir"
    Info "Press Ctrl+C to stop."
    Sep
    $python = Get-Python
    & $python -m http.server 9000 --directory $ImageAssetsDir
}

# ---------------------------------------------------------------------------
# backup
# ---------------------------------------------------------------------------
function Invoke-Backup {
    Sep
    Info "Backing up $DbFile..."
    if (-not (Test-Path $DbFile)) { Fail "products.db not found. Run 'seed' first." }

    if (-not (Test-Path $BackupDir)) { New-Item -ItemType Directory -Path $BackupDir | Out-Null }

    $ts     = Get-Date -Format 'yyyyMMdd_HHmmss'
    $tsFile = Join-Path $BackupDir "products_$ts.db"

    Copy-Item $DbFile $BackupFile -Force
    Copy-Item $DbFile $tsFile    -Force

    OK 'Backup saved:'
    Write-Host "  Latest   : $BackupFile"
    Write-Host "  Snapshot : $tsFile"
    Sep
}

# ---------------------------------------------------------------------------
# restore
# ---------------------------------------------------------------------------
function Invoke-Restore {
    Sep
    Info 'Restoring from backup...'
    if (-not (Test-Path $BackupFile)) { Fail "No backup at $BackupFile. Run 'backup' first." }

    if (Test-Path $DbFile) {
        $pre = "$DbFile.pre-restore"
        Move-Item $DbFile $pre -Force
        Info "Existing DB saved to: $pre"
    }

    Copy-Item $BackupFile $DbFile -Force
    OK "Restored: $BackupFile -> $DbFile"
    Sep
}

# ---------------------------------------------------------------------------
# status
# ---------------------------------------------------------------------------
function Invoke-Status {
    Sep
    Write-Host "  DB file      : $DbFile"
    Write-Host "  DB exists    : $(if (Test-Path $DbFile) { 'YES' } else { 'NO' })"
    if (Test-Path $DbFile) {
        $i = Get-Item $DbFile
        Write-Host "  DB size      : $([math]::Round($i.Length/1KB,1)) KB"
        Write-Host "  DB modified  : $($i.LastWriteTime.ToString('yyyy-MM-dd HH:mm:ss'))"
    }
    Write-Host ''
    Write-Host "  Backup dir   : $BackupDir"
    Write-Host "  Backup exists: $(if (Test-Path $BackupFile) { 'YES' } else { 'NO' })"
    if (Test-Path $BackupFile) {
        $b = Get-Item $BackupFile
        Write-Host "  Backup size  : $([math]::Round($b.Length/1KB,1)) KB"
        Write-Host "  Backup date  : $($b.LastWriteTime.ToString('yyyy-MM-dd HH:mm:ss'))"
    }
    Write-Host ''
    Write-Host "  Image assets : $ImageAssetsDir"
    Write-Host "  Assets exist : $(if (Test-Path $ImageAssetsDir) { 'YES' } else { 'NO' })"
    Sep
}

# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------
switch ($Command.ToLower()) {
    'seed'    { Invoke-Seed }
    'images'  { Invoke-Images }
    'backup'  { Invoke-Backup }
    'restore' { Invoke-Restore }
    'status'  { Invoke-Status }
    default {
        Write-Host ''
        Write-Host 'Usage: .\scripts\local-demo-setup.ps1 COMMAND'
        Write-Host ''
        Write-Host 'Commands:'
        Write-Host '  seed     Run Alembic migrations + seed categories + products into SQLite'
        Write-Host '  images   Start local image file server on http://localhost:9000'
        Write-Host '  backup   Back up products.db to ~/ai-shopping-demo-backup/'
        Write-Host '  restore  Restore products.db from ~/ai-shopping-demo-backup/'
        Write-Host '  status   Show DB, backup and image-assets state'
        Write-Host ''
    }
}
