from azure.search.documents import SearchClient
from azure.core.credentials import AzureKeyCredential
from typing import List, Optional
import os
from kv_config import require_secret
import logging
from dotenv import load_dotenv

# Load environment variables (idempotent)
load_dotenv(".env")

# (Optional structure example retained for reference; not used in current logic)
# class SummaryResponse(TypedDict):
#     Summary: str
#     KeyPoints: List[str]
#     Items: List[Dict[str, Any]]


def _load_env_connection() -> tuple[str, str, str, str]:
    """Return (endpoint, document_index, policy_index, key) from environment variables.

    Required env vars:
      SEARCH_ENDPOINT
      SEARCH_DOCUMENT_INDEX
      SEARCH_POLICY_INDEX
      SEARCH_API_KEY
    """
    endpoint = require_secret("SEARCH_ENDPOINT")
    doc_index = require_secret("SEARCH_DOCUMENT_INDEX")
    policy_index = require_secret("SEARCH_POLICY_INDEX")
    key = require_secret("SEARCH_API_KEY")
    missing = [n for n, v in [
        ("SEARCH_ENDPOINT", endpoint),
        ("SEARCH_DOCUMENT_INDEX", doc_index),
        ("SEARCH_POLICY_INDEX", policy_index),
        ("SEARCH_API_KEY", key),
    ] if not v]
    if missing:
        raise RuntimeError(f"Missing required environment variables: {', '.join(missing)}")
    return endpoint, doc_index, policy_index, key


def summary_tool(filename: str) -> List[dict]:
    endpoint, document_index, policy_index, key = _load_env_connection()

    search_client = SearchClient(endpoint, document_index, AzureKeyCredential(key))
    results = search_client.search(
        search_text="*",
        filter=f"filename eq '{filename}'",
        order_by=["ParagraphId"],
    )

    out_list = []
    for result in results:
        entry = {
            "title": result.get("title"),
            "summary": result.get("summary"),
            "paragraph": result.get("paragraph"),
            "keyphrases": result.get("keyphrases", []),
            "isCompliant": result.get("isCompliant", True),
            "CompliantCollection": result.get("CompliantCollection", []),
            "NonCompliantCollection": result.get("NonCompliantCollection", []),
        }

        if not entry["isCompliant"]:
            policylist = []
            for policyid in entry["NonCompliantCollection"]:
                policy = get_policyinfo(policyid, endpoint, policy_index, key)
                if policy is None:
                    logging.warning(f"No policy info found for ID {policyid}")
                    continue
                policylist.append(policy)
            entry["NonCompliantPolicies"] = policylist

        out_list.append(entry)

    return out_list


def get_policyinfo(policyid: int | str, endpoint: str, policy_index: str, key: str) -> Optional[dict]:
    """Lookup a policy document by its identifier.

    Many indexes use 'id' as the key field; some may have a separate 'PolicyId'.
    Try both, and handle numeric vs string forms.
    """
    client = SearchClient(endpoint, policy_index, AzureKeyCredential(key))

    pid_str = str(policyid)
    pid_is_int = False
    try:
        pid_int = int(policyid)
        pid_is_int = True
    except Exception:
        pid_int = None

    filters = [
        f"id eq '{pid_str}'",  # common key field (string)
        f"PolicyId eq '{pid_str}'",  # alternate field name (string)
    ]
    if pid_is_int:
        filters.extend([
            f"id eq {pid_int}",
            f"PolicyId eq {pid_int}",
        ])

    for f in filters:
        try:
            results = client.search(filter=f)
            results_list = [r for r in results]
            if results_list:
                return dict(results_list[0])
        except Exception as e:
            logging.debug("Policy lookup failed with filter %s: %s", f, e)

    logging.warning("No policy found for id=%s using filters %s", policyid, filters)
    return None
