import os
from functools import lru_cache

try:
    from azure.identity import DefaultAzureCredential
    from azure.keyvault.secrets import SecretClient
except Exception:  # optional dependency at runtime
    DefaultAzureCredential = None
    SecretClient = None


# Azure Key Vault URL environment variable name
# Set KEYVAULT_URL to your vault URL, e.g. https://<name>.vault.azure.net/
KV_URL_ENV = "KEYVAULT_URL"

@lru_cache(maxsize=None)
def _get_kv_client():
    kv_url = os.getenv(KV_URL_ENV)
    if not kv_url:
        return None
    if DefaultAzureCredential is None or SecretClient is None:
        raise RuntimeError("azure-identity and azure-keyvault-secrets must be installed to use Key Vault")
    cred = DefaultAzureCredential()
    return SecretClient(vault_url=kv_url, credential=cred)


def get_secret(name: str) -> str | None:
    """Get a secret from Key Vault; fallback to environment variable if KV isn't configured.

    Precedence: Key Vault (if KEYVAULT_URL is set) -> os.environ.get(name)
    """
    client = _get_kv_client()
    if client:
        try:
            # Try exact name first (in case you stored secrets with this casing and hyphens already)
            return client.get_secret(name).value
        except Exception:
            # Try a Key Vault-friendly variant: underscores -> hyphens, lowercased
            try:
                kv_name = name.replace('_', '-').lower()
                if kv_name != name:
                    return client.get_secret(kv_name).value
            except Exception:
                # Fallback to env if secret missing or permission issue
                pass
    return os.getenv(name)


def require_secret(name: str) -> str:
    val = get_secret(name)
    if not val:
        raise RuntimeError(f"Missing required secret '{name}'. Set it in Key Vault or env.")
    return val
