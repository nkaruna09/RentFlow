# Bootstrap a local dev environment: copy env files, build images, run migrations.
# Usage (from the repo root):  .\scripts\bootstrap.ps1 [-Seed]

param([switch]$Seed)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

# Native tools (docker) write progress to stderr; judge them by exit code only.
function Invoke-Native {
    $ErrorActionPreference = 'Continue'
    & $args[0] $args[1..($args.Length - 1)]
    if ($LASTEXITCODE -ne 0) { throw "Command failed ($LASTEXITCODE): $($args -join ' ')" }
}

# 1. Env files. Never overwrite an existing one.
$backendEnv = 'backend/.env'
if (-not (Test-Path $backendEnv)) {
    $bytes = New-Object byte[] 32
    [System.Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($bytes)
    $secret = -join ($bytes | ForEach-Object { $_.ToString('x2') })
    (Get-Content 'backend/.env.example') -replace '^SECRET_KEY=.*$', "SECRET_KEY=$secret" |
        Set-Content -Encoding ascii $backendEnv
    Write-Host "Created $backendEnv with a random SECRET_KEY"
}
if (-not (Test-Path 'frontend/.env.local')) {
    Copy-Item 'frontend/.env.example' 'frontend/.env.local'
    Write-Host 'Created frontend/.env.local'
}

# 2. Build and start. --renew-anon-volumes stops the web container from reusing
#    a stale node_modules volume after package.json changes.
Invoke-Native docker compose up --build --detach --renew-anon-volumes

# 3. Wait for the api (it runs `alembic upgrade head` on start) to report healthy.
Write-Host 'Waiting for the api to become healthy...'
$deadline = (Get-Date).AddMinutes(3)
do {
    Start-Sleep -Seconds 3
    $status = docker compose ps api --format '{{.Health}}' 2>$null
} until ($status -eq 'healthy' -or (Get-Date) -gt $deadline)
if ($status -ne 'healthy') {
    docker compose logs --tail 50 api
    throw 'The api did not become healthy within 3 minutes'
}

if ($Seed) { Invoke-Native docker compose exec -T api python -m scripts.seed }

Write-Host ''
Write-Host 'RentFlow is running:'
$webPort = if ($env:WEB_PORT) { $env:WEB_PORT } else { '3000' }
$apiPort = if ($env:API_PORT) { $env:API_PORT } else { '8000' }
Write-Host "  Web  http://localhost:$webPort"
Write-Host "  API  http://localhost:$apiPort/docs"
