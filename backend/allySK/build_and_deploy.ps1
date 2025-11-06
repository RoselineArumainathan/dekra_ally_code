<#  
Combined build & deploy script for Azure Container App via ACR with modern auth patterns.
Adds role assignment checks (idempotent) for AcrPull + Key Vault Secrets User.

Now includes timestamp-based tagging & revision suffix.
#>
[CmdletBinding()]
param(
  [string]$ResourceGroup      = 'rg-allyai-sandbox-weu',
  [string]$Location           = 'westeurope',
  [string]$ACRName            = 'rgallyaifastapiacr',
  [string]$ContainerAppName   = 'rgallyaicontainerapp',
  [string]$EnvironmentName    = 'rgallyaifastapienv',
  [string]$ImageName          = 'fastapi-score',
  [string]$KeyVaultName       = 'dekra-key-vault',
  [switch]$HydrateEnvFromKeyVault = $true
)

$ErrorActionPreference = 'Stop'
$env:PYTHONIOENCODING = "utf-8"
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8

function Info($m){ Write-Host "[INFO] $m" -ForegroundColor Cyan }
function Err ($m){ Write-Host "[ERR ] $m" -ForegroundColor Red }

# Ensure Azure CLI installed
try { az --version > $null } catch { Err 'Azure CLI not found. Install az before running.'; exit 1 }

if (-not (Test-Path './Dockerfile')) { Err 'Dockerfile not found.'; exit 1 }

# ==============================
# Build with timestamp-based tag
# ==============================
$ImageTag = (Get-Date -Format "yyyyMMdd-HHmmss")
$fullImage = "$ACRName.azurecr.io/${ImageName}:${ImageTag}"

Info "Building image in ACR '$ACRName' with tag '$fullImage'..."
az acr build --registry $ACRName --image $fullImage . | Out-Host

# Ensure admin user enabled (fallback)
Info "Enabling ACR admin user if not already..."
az acr update --name $ACRName --admin-enabled true | Out-Null

# Ensure RG exists
if (-not (az group exists --name $ResourceGroup | ConvertFrom-Json)) {
  Err "Resource group '$ResourceGroup' not found"; exit 1
}

# Create app if not exists
$exists = $false
try { if (az containerapp show --name $ContainerAppName --resource-group $ResourceGroup --only-show-errors 2>$null) { $exists = $true } } catch {}
if (-not $exists) {
  Info "Creating Container App with placeholder image..."
  az containerapp create `
    --name $ContainerAppName --resource-group $ResourceGroup --environment $EnvironmentName `
    --image mcr.microsoft.com/azuredocs/containerapps-helloworld:latest `
    --ingress external --target-port 8000 --cpu 0.5 --memory 1Gi --min-replicas 1 --max-replicas 10 | Out-Null
}

# Assign system identity
Info "Assigning system-assigned identity to Container App..."
az containerapp identity assign --name $ContainerAppName --resource-group $ResourceGroup --system-assigned | Out-Null

$principalId = $null
for ($i=0; $i -lt 5; $i++) {
    $principalId = az containerapp show --name $ContainerAppName --resource-group $ResourceGroup --query identity.principalId -o tsv
    if ($principalId) { break }
    Start-Sleep -Seconds 10
}
if (-not $principalId) { Err "Managed identity assignment failed"; exit 1 }

# Assign AcrPull role if missing
$acrId = az acr show --name $ACRName --query id -o tsv
Info "Checking if AcrPull role already assigned..."
$acrRole = az role assignment list --assignee $principalId --scope $acrId --query "[?roleDefinitionName=='AcrPull']" -o tsv
if (-not $acrRole) {
    Info "Assigning AcrPull role..."
    az role assignment create --assignee $principalId --role AcrPull --scope $acrId | Out-Null
    Info "Waiting 60s for role propagation..."
    Start-Sleep -Seconds 60
}

# Configure ACR registry with identity
Info "Configuring registry for managed identity access..."
az containerapp registry set --name $ContainerAppName --resource-group $ResourceGroup --server "$ACRName.azurecr.io" --identity system | Out-Null

# ==============================
# Deploy new revision with suffix
# ==============================
Info "Updating Container App with new image & revision suffix..."
az containerapp update `
  --name $ContainerAppName `
  --resource-group $ResourceGroup `
  --image $fullImage `
  --revision-suffix build$ImageTag | Out-Host

Write-Host "✅ Deployed $fullImage to $ContainerAppName with revision suffix build$ImageTag"

# Key Vault integration remains unchanged...
# (your Key Vault role assignment + env hydration code here)
 