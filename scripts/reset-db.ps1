# Drop, recreate and re-migrate the local database, then reseed demo data.
# Usage (from the repo root):  .\scripts\reset-db.ps1 [-NoSeed]
# Only touches the docker-compose database; uploaded files in Azurite are kept.

param([switch]$NoSeed)

$ErrorActionPreference = 'Stop'
Set-Location (Split-Path -Parent $PSScriptRoot)

# Native tools (docker) write progress to stderr; judge them by exit code only.
function Invoke-Native {
    $ErrorActionPreference = 'Continue'
    & $args[0] $args[1..($args.Length - 1)]
    if ($LASTEXITCODE -ne 0) { throw "Command failed ($LASTEXITCODE): $($args -join ' ')" }
}

# Stop the api first so it doesn't hold connections to the database being dropped.
Invoke-Native docker compose stop api
Invoke-Native docker compose exec -T db psql -U rentflow -d postgres -v ON_ERROR_STOP=1 `
    -c 'DROP DATABASE IF EXISTS rentflow WITH (FORCE)' `
    -c 'CREATE DATABASE rentflow'
# Migrate (and seed) in one-off containers before the api restarts, so its own
# startup migration doesn't race this one on the empty database.
Invoke-Native docker compose run --rm --no-deps api alembic upgrade head
if (-not $NoSeed) { Invoke-Native docker compose run --rm --no-deps api python -m scripts.seed }
Invoke-Native docker compose start api
Write-Host 'Local database reset.'
