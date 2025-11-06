# FastAPI Score API

A FastAPI service with Azure OpenAI and Azure Cognitive Search integration, containerized for Azure Container Apps.

## Prerequisites
- Windows PowerShell
- Python 3.11+
- Azure CLI (`az`) if deploying
- Dockerfile present for container builds

## Environment setup

Use the provided reset script to recreate a clean virtual environment and install dependencies.

### Quick reset
```powershell
# From repo root
python .\reset_env.py
```

### Activate the virtual environment
```powershell
.\.venv\Scripts\Activate
```

### Verify Python and pip in venv
```powershell
python --version
python -m pip --version
```

### Run the API locally
```powershell
python -m uvicorn main:app --reload
```

The API will start on http://127.0.0.1:8000

## Configuration (.env)
Copy `.env.example` to `.env` and fill in values:
- OPENAI_API_KEY
- OPENAI_ENDPOINT
- OPENAI_API_VERSION
- OPENAI_DEPLOYMENT (or OPENAI_MODEL)
- OPENAI_EMBEDDING_DEPLOYMENT (embeddings deployment name)
- SEARCH_ENDPOINT
- SEARCH_API_KEY
- SEARCH_DOCUMENT_INDEX
- SEARCH_POLICY_INDEX

### Secure config with Azure Key Vault (recommended)
1. Install deps:
	- `pip install -r requirements.txt`
2. Create a Key Vault and push secrets from your `.env`:
	- `./scripts/setup-keyvault.ps1 -ResourceGroup <rg> -Location <region> -KeyVaultName <kvName>`
3. Set KEYVAULT_URL in your environment or `.env`:
	- `KEYVAULT_URL=https://<kvName>.vault.azure.net/`
4. Authenticate:
	- `az login` locally, or use a managed identity in Azure.

At runtime, the app reads secrets from Key Vault when `KEYVAULT_URL` is set, otherwise it falls back to environment variables.

## Test the deployed endpoint
You can use the helper script to test a deployed Container App:
.\test_endpoint.ps1 -BaseUrl "https://<your-fqdn>" -Question "Hello" -QueryType 1 -Group "default" -Language "en" -Filename "sample.txt"
```

## Build and deploy (optional)
```powershell
.\build_and_deploy.ps1 -ACRName <acrName> -ImageName fastapi-score -ImageTag latest
```

When deploying to Azure Container Apps, ensure:
- The app identity has Key Vault secret get/list permissions.
- An app environment variable `KEYVAULT_URL` is set to your vault URL.

## Troubleshooting
- If activation is blocked:
.\.venv\Scripts\Activate
```
- If `az` is not found, install Azure CLI and reopen the terminal.
- For ACR pull authorization issues, ensure the container app identity has AcrPull on the ACR, or use admin credentials as configured in the script.
