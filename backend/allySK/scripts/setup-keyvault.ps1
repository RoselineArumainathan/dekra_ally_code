<#
Creates/ensures an Azure Key Vault and loads secrets from the repo .env file.

Usage examples:
    # Minimal: create RG + KV and import .env
    .\scripts\setup-keyvault.ps1 -ResourceGroup "my-rg" -Location "swedencentral" -KeyVaultName "my-kv"

    # Also grant a managed identity access to secrets (get,list)
    .\scripts\setup-keyvault.ps1 -ResourceGroup "my-rg" -Location "swedencentral" -KeyVaultName "my-kv" -ManagedIdentityClientId "<clientId-guid>"

Notes:
    - Ensure you have a .env file at repo root; keys like OPENAI_*, SEARCH_* are imported.
    - Requires Azure CLI: az login
#>

param(
    [Parameter(Mandatory=$true)][string]$ResourceGroup,
    [Parameter(Mandatory=$true)][string]$Location,
    [Parameter(Mandatory=$true)][string]$KeyVaultName,
    [Parameter(Mandatory=$false)][string]$AcaEnvResourceGroup,
    [Parameter(Mandatory=$false)][string]$ContainerAppName,
    [Parameter(Mandatory=$false)][string]$ManagedIdentityClientId
)

# This script creates or updates an Azure Key Vault and populates it with secrets from the local .env file.
# It can also wire up your Azure Container App to use those secrets via managed identity or by storing secret references.

$ErrorActionPreference = 'Stop'

function Ensure-LoggedIn {
    try {
        az account show | Out-Null
    } catch {
        Write-Host 'Logging into Azure...'
        az login | Out-Null
    }
}

function Ensure-ResourceGroup($rg, $loc) {
    $exists = az group exists --name $rg | ConvertFrom-Json
    if (-not $exists) {
        Write-Host "Creating resource group $rg in $loc"
        az group create --name $rg --location $loc | Out-Null
    } else {
        Write-Host "Resource group $rg exists"
    }
}

function Ensure-KeyVault($rg, $loc, $name) {
    $kv = az keyvault show -g $rg -n $name 2>$null | ConvertFrom-Json
    if (-not $kv) {
        Write-Host "Creating Key Vault $name"
        az keyvault create -g $rg -n $name -l $loc --enable-rbac-authorization false | Out-Null
    } else {
        Write-Host "Key Vault $name exists"
    }
}

function Ensure-CurrentUserAccess($kvName) {
    try {
        $user = az ad signed-in-user show -o json | ConvertFrom-Json
        $objectId = $user.id
        if (-not $objectId) { throw "Could not resolve signed-in user object id" }
        Write-Host "Ensuring current user has secret get/list/set on '$kvName'"
        az keyvault set-policy --name $kvName --object-id $objectId --secret-permissions get list set | Out-Null
    } catch {
        Write-Host "[WARN] Could not set access policy for current user automatically. If you see AccessDenied, run: az keyvault set-policy -n $kvName --object-id <yourObjectId> --secret-permissions get list set" -ForegroundColor Yellow
    }
}

function Get-DotEnv {
    # Build path to repo-root .env (PowerShell 5.1 Join-Path supports only Path + ChildPath)
    $repoRoot = Join-Path $PSScriptRoot '..'
    $path = Join-Path $repoRoot '.env'
    if (-not (Test-Path $path)) {
        throw ".env file not found at $path"
    }
    $vars = @{}
    Get-Content $path | ForEach-Object {
        if (-not $_ -or $_.Trim().StartsWith('#')) { return }
        $parts = $_ -split '=', 2
        if ($parts.Length -eq 2) {
            $key = $parts[0].Trim()
            $val = $parts[1].Trim()
            $vars[$key] = $val
        }
    }
    return $vars
}

function Set-Secrets($kvName, $vars) {
    $secretKeys = @(
        'OPENAI_ENDPOINT','OPENAI_API_KEY','OPENAI_API_VERSION','OPENAI_DEPLOYMENT','OPENAI_MODEL',
        'OPENAI_EMBEDDING_DEPLOYMENT',
        'SEARCH_ENDPOINT','SEARCH_API_KEY','SEARCH_DOCUMENT_INDEX','SEARCH_POLICY_INDEX'
    )
    $hadErrors = $false
    
    function Migrate-SecretName($vaultName, $legacyName, $normalizedName) {
        try {
            $legacyVal = az keyvault secret show --vault-name $vaultName --name $legacyName --query value -o tsv 2>$null
        } catch { $legacyVal = $null }
        if ($legacyVal) {
            # If normalized doesn't exist, create it with legacy value
            $normalizedExists = $false
            try { az keyvault secret show --vault-name $vaultName --name $normalizedName -o none 2>$null; $normalizedExists = $true } catch { $normalizedExists = $false }
            if (-not $normalizedExists) {
                Write-Host "Migrating legacy secret name $legacyName -> $normalizedName"
                try {
                    az keyvault secret set --vault-name $vaultName --name $normalizedName --value $legacyVal | Out-Null
                } catch {
                    Write-Host ("[ERR ] Migration failed for {0}: {1}" -f $legacyName, $_.Exception.Message) -ForegroundColor Red
                }
            }
        }
    }

    foreach ($k in $secretKeys) {
        if ($vars.ContainsKey($k) -and $vars[$k]) {
            # Azure Key Vault secret names cannot contain underscores; use lowercase with hyphens
            $normalizedName = ($k -replace '_','-').ToLowerInvariant()
            # Attempt migration from any legacy underscore name (upper or lower) already present in KV
            Migrate-SecretName -vaultName $kvName -legacyName $k -normalizedName $normalizedName
            $lowerLegacy = $k.ToLowerInvariant()
            if ($lowerLegacy -ne $k) { Migrate-SecretName -vaultName $kvName -legacyName $lowerLegacy -normalizedName $normalizedName }
            Write-Host "Setting secret $k -> $normalizedName"
            try {
                az keyvault secret set --vault-name $kvName --name $normalizedName --value $vars[$k] | Out-Null
            } catch {
                $hadErrors = $true
                Write-Host ("[ERR ] Failed to set secret {0} ({1}): {2}" -f $k, $normalizedName, $_.Exception.Message) -ForegroundColor Red
            }
        }
    }
    if ($hadErrors) {
        Write-Host "One or more secrets failed to set. Ensure you have Key Vault permissions (get/list/set) or re-run after granting access." -ForegroundColor Yellow
    }
}

function Ensure-IdentityAccess($kvName, $clientId) {
    if (-not $clientId) { return }
    Write-Host "Granting 'get' permissions to managed identity $clientId on secrets"
    az keyvault set-policy --name $kvName --spn $clientId --secret-permissions get list | Out-Null
}

# Main
Ensure-LoggedIn
Ensure-ResourceGroup -rg $ResourceGroup -loc $Location
Ensure-KeyVault -rg $ResourceGroup -loc $Location -name $KeyVaultName
Ensure-CurrentUserAccess -kvName $KeyVaultName
$envVars = Get-DotEnv
Set-Secrets -kvName $KeyVaultName -vars $envVars

if ($ManagedIdentityClientId) {
    Ensure-IdentityAccess -kvName $KeyVaultName -clientId $ManagedIdentityClientId
}

Write-Host "Done. Key Vault secrets are populated."
