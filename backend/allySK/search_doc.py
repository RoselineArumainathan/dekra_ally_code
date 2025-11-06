from azure.core.credentials import AzureKeyCredential
from azure.search.documents import SearchClient
from azure.search.documents.models import VectorizedQuery
import os
from kv_config import require_secret

def search_doc_tool(query: str, embedding: list, filename: str) -> object:
    search_endpoint = require_secret("SEARCH_ENDPOINT")
    search_index = require_secret("SEARCH_DOCUMENT_INDEX")
    search_key = require_secret("SEARCH_API_KEY")
    missing = [n for n, v in [("SEARCH_ENDPOINT", search_endpoint), ("SEARCH_DOCUMENT_INDEX", search_index), ("SEARCH_API_KEY", search_key)] if not v]
    if missing:
        raise RuntimeError(f"Missing required environment variables: {', '.join(missing)}")

    vector_query = VectorizedQuery(kind="vector", vector=embedding, k_nearest_neighbors=20, fields="embedding", exhaustive=True)

    search_client = SearchClient(search_endpoint, search_index, AzureKeyCredential(search_key))
    file_filter = f"filename eq '{filename}'"
    filter_expr = f"({file_filter})"

    results = search_client.search(
        search_text=query,
        filter=filter_expr,
        vector_queries=[vector_query],
        select="*",
        top=3,
    )
    doc_list = []
    for result in results:
        doc_list.append({
            "title": result["title"],
            "paragraph": result["paragraph"],
            "keyphrases": result["keyphrases"],
            "summary": result["summary"],
        })

    return doc_list