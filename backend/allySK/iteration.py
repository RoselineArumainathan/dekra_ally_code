import logging
import os
from kv_config import require_secret
from azure.search.documents import SearchClient
from azure.core.credentials import AzureKeyCredential
from summary_full_doc import get_policyinfo

def iterative_tool(filename: str, language: str) -> object:
    search_endpoint = require_secret("SEARCH_ENDPOINT")
    search_key = require_secret("SEARCH_API_KEY")
    policy_index = require_secret("SEARCH_POLICY_INDEX")
    document_index = require_secret("SEARCH_DOCUMENT_INDEX")
    missing = [n for n, v in [
        ("SEARCH_ENDPOINT", search_endpoint),
        ("SEARCH_API_KEY", search_key),
        ("SEARCH_POLICY_INDEX", policy_index),
        ("SEARCH_DOCUMENT_INDEX", document_index),
    ] if not v]
    if missing:
        raise RuntimeError(f"Missing required environment variables: {', '.join(missing)}")

    credential = AzureKeyCredential(search_key)

    instruction_client = SearchClient(
        endpoint=search_endpoint,
        index_name=policy_index,
        credential=credential,
    )
    document_client = SearchClient(
        endpoint=search_endpoint,
        index_name=document_index,
        credential=credential,
    )

    # Step 1: Fetch all policy_ids (language filtering optional)
    """
    instruction_results = list(instruction_client.search(search_text="*"))
    # To filter by language, use: 
    # instruction_client.search(search_text="*", filter=f"language eq '{language}'")
    """

    try:
        #logging.info("x35")
        logging.info("language : ")
        logging.info(language)
        instruction_results = list(instruction_client.search(search_text="*", filter=f"language eq '{language}'"))
        #logging.info(instruction_results)  
    except Exception as l35:
        logging.info("Error in lang filter in iterative tool")
        logging.info(l35)
        instruction_results = list(instruction_client.search(search_text="*"))
        #logging.info(instruction_results)
    # To filter by language, use: 
    # instruction_client.search(search_text="*", filter=f"language eq '{language}'")

    document_filter = f"filename eq '{filename}'"
    document_results = document_client.search(search_text="*", filter=document_filter)

    all_policy_ids = set()
    for item in instruction_results:
        if 'PolicyId' in item:
            all_policy_ids.add(item['PolicyId'])

    compliant_set = set()
    non_compliant_set = set()
    for chunk in document_results:
        compliant = chunk.get('CompliantCollection', [])
        non_compliant = chunk.get('NonCompliantCollection', [])
        compliant_set.update(compliant)
        non_compliant_set.update(non_compliant)

    used_policies = compliant_set | non_compliant_set
    unused_policies = all_policy_ids - used_policies

    # Return early if no unused policies
    if not unused_policies:
        return [{
            "Title": "No unused Policies found",
            "summary": "There are no unused policies because all policies are either compliant or non-compliant."
        }]

    # Step 3: Fetch info for unused policies
    result_list = []
    for policy_id in sorted(unused_policies):
        # get_policyinfo(endpoint, policy_index, key) signature is different in our code
        policy_info = get_policyinfo(policy_id, search_endpoint, policy_index, search_key)
        if not policy_info:
            logging.warning(f"No policy info found for ID {policy_id}")
            result_list.append({"Title": f"Policy {policy_id}", "summary": "N/A"})
            continue

        # Try common field names in order of preference
        summary_val = (
            policy_info.get("summary")
            or policy_info.get("Summary")
            or policy_info.get("description")
            or policy_info.get("instruction")  # often present in current index
        )

        if summary_val is None:
            logging.debug(
                "Policy %s missing 'summary'/'Summary'/'description'; keys present: %s",
                policy_id,
                list(policy_info.keys()),
            )

        result_list.append({
            "Title": policy_info.get("title") or policy_info.get("Title", "N/A"),
            "summary": summary_val if summary_val is not None else "N/A",
        })

    return result_list