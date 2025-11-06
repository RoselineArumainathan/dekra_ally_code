import os
import sys
from dotenv import load_dotenv
from azure.search.documents import SearchClient
from azure.core.credentials import AzureKeyCredential

"""Simple script to fetch a few documents from the configured Azure AI Search indexes.
Requires env vars in .env:
  SEARCH_ENDPOINT, SEARCH_API_KEY, SEARCH_DOCUMENT_INDEX, SEARCH_POLICY_INDEX
"""

load_dotenv(".env")

endpoint = os.getenv("SEARCH_ENDPOINT")
api_key = os.getenv("SEARCH_API_KEY")
index_doc = os.getenv("SEARCH_DOCUMENT_INDEX")
index_policy = os.getenv("SEARCH_POLICY_INDEX")

missing = [name for name, val in [
    ("SEARCH_ENDPOINT", endpoint),
    ("SEARCH_API_KEY", api_key),
    ("SEARCH_DOCUMENT_INDEX", index_doc),
    ("SEARCH_POLICY_INDEX", index_policy),
] if not val]
if missing:
    print(f"Missing required environment variables: {', '.join(missing)}", file=sys.stderr)
    sys.exit(1)

credential = AzureKeyCredential(api_key)

def fetch_samples(index_name: str, search_text: str = "*"):
    client = SearchClient(endpoint=endpoint, index_name=index_name, credential=credential)
    # Retrieve top 3 documents (adjust as needed)
    results = client.search(search_text=search_text, top=3, include_total_count=True)
    docs = []
    for r in results:
        docs.append(r)
    return docs, results.get_count()

print("Testing Azure AI Search connectivity...\n")

for label, idx in [("Documents", index_doc), ("Policies", index_policy)]:
    try:
        docs, total = fetch_samples(idx)
        print(f"Index: {idx} ({label}) - totalCount: {total}")
        for i, d in enumerate(docs, 1):
            # Print a few common fields defensively
            snippet = {k: d[k] for k in list(d.keys())[:5]}  # first 5 fields only
            print(f"  {i}. id={d.get('id') or d.get('Id') or d.get('key')} fields={snippet}")
        if not docs:
            print("  No documents returned (index empty or permissions issue)")
    except Exception as e:
        print(f"Error querying index '{idx}': {e}", file=sys.stderr)
    print()

print("Done.")
