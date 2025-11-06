param(
  [string]$ImageName = 'fastapi-score',
  [string]$ImageTag  = 'latest',
  [switch]$Run,
  [int]$Port        = 8000,
  [string]$EnvFile  = '.env',
  [string]$KeyVaultUrl = '' ,
  [switch]$NoCache
)

$ErrorActionPreference = 'Stop'
function Info($m){ Write-Host "[INFO] $m" -ForegroundColor Cyan }
function Err ($m){ Write-Host "[ERR ] $m" -ForegroundColor Red }

# Ensure Docker
try { docker --version > $null } catch { Err 'Docker is not installed or not on PATH.'; exit 1 }

# Build
$imageRef = "$ImageName:$ImageTag"
$buildArgs = @('build','-t', $imageRef, '.')
if ($NoCache) { $buildArgs = @('build','--no-cache','-t', $imageRef, '.') }
Info "Building Docker image $imageRef ..."
$null = docker @buildArgs
if ($LASTEXITCODE -ne 0) { Err "Docker build failed."; exit $LASTEXITCODE }
Info "Docker image built: $imageRef"

# Optionally run
if ($Run) {
  $runArgs = @('run','--rm','-p',"$Port:8000")
  if (Test-Path $EnvFile) { $runArgs += @('--env-file', $EnvFile) }
  if ($KeyVaultUrl) { $runArgs += @('-e', "KEYVAULT_URL=$KeyVaultUrl") }
  $runArgs += $imageRef
  Info "Starting container from $imageRef on http://localhost:$Port ..."
  docker @runArgs
}
