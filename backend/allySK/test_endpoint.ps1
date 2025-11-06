<#
PowerShell script to test the FastAPI container app endpoints.

Usage:
  .\test_endpoint.ps1 [-BaseUrl <url>] [-Question <string>] [-QueryType <int>] [-Group <string[]>] [-Language <string>] [-Filename <string>>]

Example:
  .\test_endpoint.ps1 -BaseUrl "https://score-api.livelywave-b1599846.swedencentral.azurecontainerapps.io" -Question "Hello world" -QueryType 1 -Group "group1","group2" -Language "English" -Filename "250401_Polpharma_CDA 2.docx"
#>
[CmdletBinding()]
param(
    [string]$BaseUrl = 'https://score-api.livelywave-b1599846.swedencentral.azurecontainerapps.io',
    [string]$Question = 'This is a test question',
    [int]$QueryType = 1,
    [string[]]$Group = @('default'),
    [string]$Language = 'en',
    [string]$Filename = 'sample.txt'
)

function Info($msg) { Write-Host "[INFO] $msg" -ForegroundColor Cyan }
function Err($msg) { Write-Host "[ERROR] $msg" -ForegroundColor Red }

# Test root endpoint
Info "Testing GET $BaseUrl/"
try {
    $rootResp = Invoke-RestMethod -Uri "$BaseUrl/" -Method Get
    Info "Root endpoint response:"
    $rootResp | ConvertTo-Json
} catch {
    Err "Failed to call root endpoint: $_"
}

# Test /score endpoint
Info "Testing POST $BaseUrl/score"
$payload = @{
    chat_history = @()
    question     = $Question
    query_type   = $QueryType
    group        = $Group
    language     = $Language
    filename     = $Filename
} | ConvertTo-Json -Depth 4
Info $payload
try {
    $scoreResp = Invoke-RestMethod -Uri "$BaseUrl/score" -Method Post -ContentType 'application/json' -Body $payload
    Info "/score endpoint response:"
    $scoreResp | ConvertTo-Json -Depth 4
} catch {
    Err "Failed to call /score endpoint: $_"
}
Info $payload
