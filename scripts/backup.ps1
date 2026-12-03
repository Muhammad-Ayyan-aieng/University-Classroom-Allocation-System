<#
Back up the database to a file in .\backups (PostgreSQL custom format).
Needs Docker Desktop running. Nothing to install otherwise.

  .\scripts\backup.ps1 -DatabaseUrl "postgresql://user:password@host/db?sslmode=require"

Or set $env:UCAS_DATABASE_URL once in the session and run .\scripts\backup.ps1
Keep the backup files somewhere safe (they contain all data, including password hashes).
#>
param(
    [string]$DatabaseUrl = $env:UCAS_DATABASE_URL,
    [string]$Network = "",  # optional Docker network, only for a database in a local container
    [string]$OutDir = "backups"
)
$ErrorActionPreference = "Stop"
if (-not $DatabaseUrl) { throw "Give -DatabaseUrl or set `$env:UCAS_DATABASE_URL (the DIRECT Neon connection string, not the -pooler one)." }
$DatabaseUrl = $DatabaseUrl -replace '^postgresql\+psycopg://', 'postgresql://'
if ($DatabaseUrl -match '-pooler\.') { Write-Warning "This is a pooled (-pooler) URL; pg_dump/pg_restore need the direct one." }

New-Item -ItemType Directory -Force $OutDir | Out-Null
$dir = (Resolve-Path $OutDir).Path
$name = "ucas-" + (Get-Date -Format "yyyy-MM-dd-HHmm") + ".dump"

# The URL goes in as an environment variable so it does not appear in the command line.
$env:PGURL = $DatabaseUrl
$net = @()
if ($Network) { $net = @("--network", $Network) }
try {
    docker run --rm @net -e PGURL -v "${dir}:/backup" postgres:18-alpine `
        sh -c "pg_dump --format=custom --no-owner --no-privileges --dbname=`"`$PGURL`" --file=/backup/$name"
    if ($LASTEXITCODE -ne 0) { throw "pg_dump failed (exit code $LASTEXITCODE)." }
} finally {
    Remove-Item Env:PGURL -ErrorAction SilentlyContinue
}
$size = [math]::Round((Get-Item (Join-Path $dir $name)).Length / 1KB, 1)
Write-Output "Backup written: $(Join-Path $dir $name) ($size KB)"
