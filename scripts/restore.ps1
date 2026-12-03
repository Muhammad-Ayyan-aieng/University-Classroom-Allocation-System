<#
Restore a backup made by backup.ps1. This REPLACES the data in the target database.
Needs Docker Desktop running.

  .\scripts\restore.ps1 -File backups\ucas-2026-12-03-1200.dump -DatabaseUrl "postgresql://..." -Yes

Without -Yes it only prints what it would do.
#>
param(
    [Parameter(Mandatory = $true)][string]$File,
    [string]$DatabaseUrl = $env:UCAS_DATABASE_URL,
    [string]$Network = "",  # optional Docker network, only for a database in a local container
    [switch]$Yes
)
$ErrorActionPreference = "Stop"
if (-not $DatabaseUrl) { throw "Give -DatabaseUrl or set `$env:UCAS_DATABASE_URL." }
$DatabaseUrl = $DatabaseUrl -replace '^postgresql\+psycopg://', 'postgresql://'
if ($DatabaseUrl -match '-pooler\.') { Write-Warning "This is a pooled (-pooler) URL; pg_dump/pg_restore need the direct one." }
$item = Get-Item $File
$hostPart = ([uri]($DatabaseUrl -replace '^postgresql://', 'http://')).Host

if (-not $Yes) {
    Write-Output "Would replace all data on $hostPart with $($item.Name). Run again with -Yes to do it."
    exit 0
}

$env:PGURL = $DatabaseUrl
$net = @()
if ($Network) { $net = @("--network", $Network) }
try {
    docker run --rm @net -e PGURL -v "$($item.DirectoryName):/backup:ro" postgres:18-alpine `
        sh -c "pg_restore --clean --if-exists --no-owner --no-privileges --single-transaction --dbname=`"`$PGURL`" /backup/$($item.Name)"
    if ($LASTEXITCODE -ne 0) { throw "pg_restore failed (exit code $LASTEXITCODE)." }
} finally {
    Remove-Item Env:PGURL -ErrorAction SilentlyContinue
}
Write-Output "Restored $($item.Name) to $hostPart."
