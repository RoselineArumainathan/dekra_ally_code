from azure.core.credentials import AzureKeyCredential
from azure.search.documents import SearchClient
from azure.search.documents.models import VectorizedQuery
from openai import AzureOpenAI
import os
from typing import List
from kv_config import require_secret

def policy_tool(query: str, embedding: list, groups: List[str], language: str | None = None) -> object:
    """Search policies relevant to the query with a vector + language filter.

    Required env vars:
      - SEARCH_ENDPOINT
      - SEARCH_POLICY_INDEX
      - SEARCH_API_KEY
      - OPENAI_ENDPOINT
      - OPENAI_API_KEY
      - (optional) OPENAI_API_VERSION (default 2024-12-01-preview)
      - OPENAI_DEPLOYMENT or OPENAI_MODEL (chat model for language detection)

    Optional args:
      - language: if provided ('English'|'German' or codes like 'en'|'de'), skips detection.
    """
    search_endpoint = require_secret("SEARCH_ENDPOINT")
    search_index = require_secret("SEARCH_POLICY_INDEX")
    search_key = require_secret("SEARCH_API_KEY")

    endpoint = require_secret("OPENAI_ENDPOINT")
    api_key = require_secret("OPENAI_API_KEY")
    api_version = os.getenv("OPENAI_API_VERSION", "2024-12-01-preview")
    model_deployment = os.getenv("OPENAI_DEPLOYMENT", os.getenv("OPENAI_MODEL"))

    missing = [n for n, v in [
        ("SEARCH_ENDPOINT", search_endpoint),
        ("SEARCH_POLICY_INDEX", search_index),
        ("SEARCH_API_KEY", search_key),
        ("OPENAI_ENDPOINT", endpoint),
        ("OPENAI_API_KEY", api_key),
        ("OPENAI_DEPLOYMENT/OPENAI_MODEL", model_deployment),
    ] if not v]
    if missing:
        raise RuntimeError(f"Missing required environment variables: {', '.join(missing)}")

    # 1. Use provided language if given; otherwise call OpenAI to detect language
    if language:
        lang_lower = language.strip().lower()
        if lang_lower in ("de", "de-de", "german"):
            normalized_lang = "German"
        else:
            normalized_lang = "English"  # default for en, english, etc.
    else:
        client = AzureOpenAI(azure_endpoint=endpoint, api_key=api_key, api_version=api_version)
        prompt = f"""
You are a language detection assistant. Identify the language of the following text and respond with only the language name: 'English' or 'German'. No extra text.

Text:
\"{query}\"
"""
        try:
            openai_response = client.chat.completions.create(
                model=model_deployment,
                messages=[
                    {"role": "system", "content": "You detect the language of the given user input."},
                    {"role": "user", "content": prompt},
                ]
            )
            normalized_lang = (openai_response.choices[0].message.content or "").strip()
            print(f"Detected language: {normalized_lang}")
        except Exception as e:
            print(f"Language detection failed, defaulting to English. Error: {e}")
            normalized_lang = "English"

    # 2. Build language filter
    if normalized_lang == "German":
        language_filter = "language eq 'German'"
    else:
        language_filter = "language eq 'English'"

    # 2b. Optional tags filter from groups
    # tag_filter = None
    # if groups:
    #     # Build an OData filter for collection field 'tags'
    #     # Example: tags/any(t: t eq 'GroupA' or t eq 'GroupB')
    #     tag_clauses = [f"tags/any(t: t eq '{g}')" for g in groups]
    #     tag_filter = "(" + " or ".join(tag_clauses) + ")"

    # # Combine filters
    # combined_filter = language_filter
    # if tag_filter:
        # combined_filter = f"{language_filter} and {tag_filter}"
    combined_filter = language_filter

    vector_query = VectorizedQuery(kind="vector", vector=embedding, k_nearest_neighbors=1, fields="embedding")

    search_client = SearchClient(search_endpoint, search_index, AzureKeyCredential(search_key))
    results = search_client.search(
        search_text=query,
        filter=combined_filter,
        vector_queries=[vector_query],
        select="title,instruction",
        top=7
    )

    policies = []
    for result in results:
        policies.append({
            "title": result["title"],
            "instruction": result["instruction"]
        })
    return policies