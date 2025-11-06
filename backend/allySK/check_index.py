import os
from azure.core.credentials import AzureKeyCredential
from azure.search.documents import SearchClient
from kv_config import require_secret


def check_index_tool(filename: str) -> bool:
    try:
      print("inside try")
      """Return True if any documents match the given filename in the search index.

      Reads settings from environment variables:
        - SEARCH_ENDPOINT
        - SEARCH_DOCUMENT_INDEX
        - SEARCH_API_KEY
      """
      endpoint = require_secret("SEARCH_ENDPOINT")
      index = require_secret("SEARCH_DOCUMENT_INDEX")
      key = require_secret("SEARCH_API_KEY")
      missing = [n for n, v in [("SEARCH_ENDPOINT", endpoint), ("SEARCH_DOCUMENT_INDEX", index), ("SEARCH_API_KEY", key)] if not v]
      if missing:
          raise RuntimeError(f"Missing required environment variables: {', '.join(missing)}")

      client = SearchClient(endpoint, index, AzureKeyCredential(key))
      filter_expr = f"filename eq '{filename}'"
      results = client.search(search_text="*", filter=filter_expr, include_total_count=True)
      print(bool(results.get_count()))
      return bool(results.get_count())
    except:
      print("Failed False")
      return False
