param(
    [string]$DatabaseUrl = $env:DATABASE_URL,
    [string]$BackupDir = ".\backups"
)

if (-not $DatabaseUrl) {
    Write-Error "DATABASE_URL is not set. Pass -DatabaseUrl or set the environment variable."
    exit 1
}

New-Item -ItemType Directory -Force -Path $BackupDir | Out-Null
$timestamp = Get-Date -Format "yyyyMMdd_HHmmss"
$outFile = Join-Path $BackupDir "lms_backup_$timestamp.sql"

Write-Host "Creating PostgreSQL backup at $outFile..."
pg_dump $DatabaseUrl -f $outFile
Write-Host "Backup complete: $outFile"
