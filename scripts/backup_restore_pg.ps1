# Production PostgreSQL Backup & Restore (Windows PowerShell)
# Schedule daily via Windows Task Scheduler (or Linux cron equivalent with pg_dump/psql).
# Set $env:PGPASSWORD and $env:DATABASE_URI before running; never hardcode passwords.

param(
    [Parameter(Mandatory = $true)]
    [ValidateSet("backup", "restore")]
    [string]$Mode,

    [string]$DatabaseUri = $env:DATABASE_URI,
    [string]$BackupDir = ".\backups",
    [string]$BackupFile = "",
    [int]$RetainDays = 14
)

if (-not $DatabaseUri) {
    throw "Set -DatabaseUri or `$env:DATABASE_URI (e.g. postgresql://user@host:5432/aapka_gym)"
}

if ($Mode -eq "backup") {
    New-Item -ItemType Directory -Force -Path $BackupDir | Out-Null
    $stamp = Get-Date -Format "yyyyMMdd_HHmmss"
    $out = Join-Path $BackupDir "aapka_gym_$stamp.dump"
    pg_dump --format=custom --no-owner --no-acl --file="$out" "$DatabaseUri"
    if ($LASTEXITCODE -ne 0) { throw "pg_dump failed" }

    $hash = (Get-FileHash -Algorithm SHA256 -Path $out).Hash.ToLower()
    "$hash  $(Split-Path $out -Leaf)" | Set-Content -Path "$out.sha256"

    # Prune old backups beyond retention window
    Get-ChildItem -Path $BackupDir -Filter "aapka_gym_*.dump*" |
        Where-Object { $_.LastWriteTime -lt (Get-Date).AddDays(-$RetainDays) } |
        Remove-Item -Force

    Write-Output "Backup created: $out"
}
elseif ($Mode -eq "restore") {
    if (-not $BackupFile -or -not (Test-Path $BackupFile)) {
        throw "Provide a valid -BackupFile path"
    }
    $shaPath = "$BackupFile.sha256"
    if (Test-Path $shaPath) {
        $expected = (Get-Content $shaPath).Split(" ")[0].Trim().ToLower()
        $actual = (Get-FileHash -Algorithm SHA256 -Path $BackupFile).Hash.ToLower()
        if ($actual -ne $expected) {
            throw "SHA-256 verification failed!"
        }
    }
    pg_restore --clean --if-exists --no-owner --no-acl --dbname="$DatabaseUri" "$BackupFile"
    if ($LASTEXITCODE -ne 0) { throw "pg_restore failed" }
    Write-Output "Restore completed from $BackupFile"
}
