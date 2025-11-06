<#
Checks required secrets exist in Azure Key Vault and optionally shows values.

Usage:
  # Provide the Key Vault name directly
  .\scripts\check-keyvault-secrets.ps1 -KeyVaultName "<kvName>"
  .\scripts\check-keyvault-secrets.ps1 -KeyVaultName "<kvName>" -ShowValues
  .\scripts\check-keyvault-secrets.ps1 -KeyVaultName "<kvName>" -OnlyMissing
  .\scripts\check-keyvault-secrets.ps1 -KeyVaultName "<kvName>" -SecretNames OPENAI_ENDPOINT,OPENAI_API_KEY,SEARCH_ENDPOINT

  # OR provide the Key Vault URL (the name will be derived)
  .\scripts\check-keyvault-secrets.ps1 -KeyVaultUrl "https://<kvName>.vault.azure.net/"

  # OR provide a resource group; if exactly one Key Vault exists in the group, it's used
  .\scripts\check-keyvault-secrets.ps1 -ResourceGroup "<rgName>"

Prerequisites:
  az login ; optional: az account set -s "<subscriptionIdOrName>"

Exit codes:
  0 = all required secrets present
  2 = one or more required secrets missing
#>

param(
  [Parameter(Mandatory=$false)][string]$KeyVaultName,
  [Parameter(Mandatory=$false)][string]$KeyVaultUrl,
  [Parameter(Mandatory=$false)][string]$ResourceGroup,
  [string[]]$SecretNames = @(
    # Canonical hyphen-lower names used in Key Vault
    'openai-endpoint',
    'openai-api-key',
    'openai-api-version',
    'openai-deployment',
    'openai-embedding-deployment',
    'search-endpoint',
    'search-api-key',
    'search-document-index',
    'search-policy-index'
  ),
  [switch]$ShowValues,
  [switch]$OnlyMissing
)

$ErrorActionPreference = 'Stop'
function Info($m){ Write-Host "[INFO] $m" -ForegroundColor Cyan }
function Warn($m){ Write-Host "[WARN] $m" -ForegroundColor Yellow }
function Err ($m){ Write-Host "[ERR ] $m" -ForegroundColor Red }

# Normalize to Azure Key Vault-friendly name: lowercase and hyphens instead of underscores
function Normalize-SecretName([string]$name) {
  return ($name -replace '_','-').ToLowerInvariant()
}

# Resolve Key Vault name via provided inputs
function Resolve-KeyVaultName([string]$kvName, [string]$kvUrl, [string]$rg) {
  if ($kvUrl) {
    if ($kvUrl -match '^https?://([^\.]+)\.vault\.azure\.net/?') { return $matches[1] }
    Err "Invalid KeyVaultUrl format: $kvUrl"; exit 1
  }
  if ($kvName) {
    try { az keyvault show -n $kvName > $null; return $kvName } catch {}
    # Not a vault; if looks like RG, fall through to RG resolution
    if (-not $rg) {
      # Heuristic: treat kvName as RG if a resource group with that name exists
      try { $isRg = az group exists --name $kvName | ConvertFrom-Json } catch { $isRg = $false }
      if ($isRg) { $rg = $kvName } else { Err "Key Vault '$kvName' not found."; exit 1 }
    }
  }
  if ($rg) {
    try {
      $kvsJson = az keyvault list -g $rg -o json
      $kvs = @(); if ($kvsJson) { $kvs = $kvsJson | ConvertFrom-Json }
      if ($kvs.Count -eq 1) { return $kvs[0].name }
      if ($kvs.Count -gt 1) {
        Warn "Multiple Key Vaults found in resource group '$rg': $($kvs.name -join ', ')"
        Err  "Please specify -KeyVaultName or -KeyVaultUrl."
        exit 1
      }
      Err "No Key Vaults found in resource group '$rg'."; exit 1
    } catch {
      Err "Failed to enumerate Key Vaults in resource group '$rg': $($_.Exception.Message)"; exit 1
    }
  }
  Err "You must provide -KeyVaultName, -KeyVaultUrl, or -ResourceGroup"; exit 1
}

# Ensure Azure CLI
try { az --version > $null } catch { Err 'Azure CLI not found. Install az before running.'; exit 1 }
# Ensure login
try { az account show > $null } catch { Info 'Please sign in to Azure...'; az login | Out-Null }

# Fetch secrets list
$_resolvedKvName = Resolve-KeyVaultName -kvName $KeyVaultName -kvUrl $KeyVaultUrl -rg $ResourceGroup
Info "Querying secrets in Key Vault '$_resolvedKvName'..."
$secretsJson = az keyvault secret list --vault-name $_resolvedKvName --query "[].{name:name,updated:attributes.updated,enabled:attributes.enabled}" -o json
$secrets = @()
if ($secretsJson) { $secrets = $secretsJson | ConvertFrom-Json }
$present = @{}
foreach ($s in $secrets) { $present[$s.name] = $s }

# Report header
$rows = @()
$missingCount = 0
foreach ($name in $SecretNames) {
  $normalized = Normalize-SecretName $name
  $candidates = @($name, $normalized) | Select-Object -Unique
  $matched = $null
  foreach ($cand in $candidates) { if ($present.ContainsKey($cand)) { $matched = $cand; break } }
  if ($matched) {
    $row = [ordered]@{
      name    = $name
      present = 'yes'
      updated = $present[$matched].updated
      enabled = if ($present[$matched].enabled) { 'yes' } else { 'no' }
      value   = ''
    }
  if ($ShowValues) {
      try {
    $val = az keyvault secret show --vault-name $_resolvedKvName --name $matched --query value -o tsv
        $row.value = $val
      } catch { $row.value = '<error reading>' }
    }
    if (-not $OnlyMissing) { $rows += [pscustomobject]$row }
  } else {
    $missingCount++
    $rows += [pscustomobject]@{ name=$name; present='no'; updated=''; enabled=''; value='' }
  }
}

# Output table
if ($rows.Count -gt 0) {
  if ($ShowValues) {
    $rows | Format-Table -AutoSize name, present, enabled, updated, value
  } else {
    $rows | Format-Table -AutoSize name, present, enabled, updated
  }
}

if ($missingCount -gt 0) {
  Warn "$missingCount required secret(s) missing in Key Vault '$KeyVaultName'"
  exit 2
} else {
  Info 'All required secrets are present.'
}
