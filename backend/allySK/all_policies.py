from azure.core.credentials import AzureKeyCredential
from azure.search.documents import SearchClient
import os
from kv_config import require_secret


def all_policies_tool() -> object:
    """Return all policies (title, instruction) from the policy index.

    Required env vars:
      - SEARCH_ENDPOINT
      - SEARCH_POLICY_INDEX
      - SEARCH_API_KEY
    """
    search_endpoint = require_secret("SEARCH_ENDPOINT")
    search_index = require_secret("SEARCH_POLICY_INDEX")
    search_key = require_secret("SEARCH_API_KEY")
    missing = [n for n, v in [("SEARCH_ENDPOINT", search_endpoint), ("SEARCH_POLICY_INDEX", search_index), ("SEARCH_API_KEY", search_key)] if not v]
    if missing:
        raise RuntimeError(f"Missing required environment variables: {', '.join(missing)}")

    client = SearchClient(search_endpoint, search_index, AzureKeyCredential(search_key))
    results = client.search(search_text="*", select="title,instruction", top=3)
    policies = []
    for result in results:
        policies.append({"title": result["title"], "instruction": result["instruction"]})
    return policies
