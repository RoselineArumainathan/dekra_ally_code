import os
from openai import AzureOpenAI


def create_embedding(text: str) -> list:
    """Create a text embedding using Azure OpenAI settings from environment variables.

    Required env vars:
      - OPENAI_ENDPOINT
      - OPENAI_API_KEY
      - OPENAI_API_VERSION
      - OPENAI_EMBEDDING_DEPLOYMENT  (deployment name for embeddings)
    """
    from kv_config import require_secret
    endpoint = require_secret("OPENAI_ENDPOINT")
    api_key = require_secret("OPENAI_API_KEY")
    api_version = os.getenv("OPENAI_API_VERSION", "2024-12-01-preview")
    deployment = require_secret("OPENAI_EMBEDDING_DEPLOYMENT")
    missing = [n for n, v in [("OPENAI_ENDPOINT", endpoint), ("OPENAI_API_KEY", api_key), ("OPENAI_EMBEDDING_DEPLOYMENT", deployment)] if not v]
    if missing:
        raise RuntimeError(f"Missing required environment variables: {', '.join(missing)}")

    client = AzureOpenAI(azure_endpoint=endpoint, api_key=api_key, api_version=api_version)
    return client.embeddings.create(input=text, model=deployment).data[0].embedding
import os
from openai import AzureOpenAI


def create_embedding(text: str) -> list:
    """Create a text embedding using Azure OpenAI settings from environment variables.

    Required env vars:
      - OPENAI_ENDPOINT
      - OPENAI_API_KEY
      - OPENAI_API_VERSION
      - OPENAI_EMBEDDING_DEPLOYMENT  (deployment name for embeddings)
    """
    endpoint = os.getenv("OPENAI_ENDPOINT")
    api_key = os.getenv("OPENAI_API_KEY")
    api_version = os.getenv("OPENAI_API_VERSION", "2024-12-01-preview")
    deployment = os.getenv("OPENAI_EMBEDDING_DEPLOYMENT")
    missing = [n for n, v in [("OPENAI_ENDPOINT", endpoint), ("OPENAI_API_KEY", api_key), ("OPENAI_EMBEDDING_DEPLOYMENT", deployment)] if not v]
    if missing:
        raise RuntimeError(f"Missing required environment variables: {', '.join(missing)}")

    client = AzureOpenAI(azure_endpoint=endpoint, api_key=api_key, api_version=api_version)
    return client.embeddings.create(input=text, model=deployment).data[0].embedding


