from pydantic import BaseModel
from openai import AzureOpenAI
from typing import List
import json
import os
from kv_config import require_secret, get_secret

class SummaryResponse(BaseModel):  
    class PolicyItem(BaseModel):  
        title: str
        summary: str
        compare: str
        original_text: str
        original_policy: str
        keyItems: List[str]
        iscompliant: str
    PolicyItems: list[PolicyItem]

def policy_summary_tool(input_text: str, policy_list: list) -> object:
    # Read secrets via Key Vault (if configured) with env fallback
    endpoint = require_secret("OPENAI_ENDPOINT")
    api_key = require_secret("OPENAI_API_KEY")
    # Require API version via environment (KV fallback via get_secret)
    api_version = os.getenv("OPENAI_API_VERSION") or get_secret("OPENAI_API_VERSION")
    if not api_version:
        raise RuntimeError("Missing required env 'OPENAI_API_VERSION'. Set it in environment or Key Vault.")
    model_deployment = get_secret("OPENAI_DEPLOYMENT") or get_secret("OPENAI_MODEL")
    if not model_deployment:
        raise RuntimeError("Missing required secret 'OPENAI_DEPLOYMENT' or 'OPENAI_MODEL'. Set it in Key Vault or env.")

    client = AzureOpenAI(azure_endpoint=endpoint, api_key=api_key, api_version=api_version)
    
    # summarize the document provided by the user, the summary will be only on the policy items provided. Return the analysis in the following JSON format, the format is as follows: 
    prompt = '''
    This is the list of steps to follow to summarize the document provided by the user:
    1. The summary should focus only on the policy items listed. Summarize only the text that is relevant for comparison with the policy items.
    2. The compare field should contain a summary that highlights the relevant policy item and compares it with the corresponding content from the document, emphasizing any similarities or discrepancies.
    3. The original_text field should include the original, unedited text extracted from the document.
    4. All content should be in English.
    5. Return the output in the following JSON format, the format is as follows: {"PolicyItems": [
    {"title": "Policy Title", 
     "summary": "Short Policy Summary based on Documnet only", 
     "compare": "Summary of the relevant policy item and the text provided for the comparison and emphasis on the compare", 
     "original_text": "Original text from the document with no changes or eddits",
     "original_policy": "Original policy from the document with no changes or eddits",
     "keyItems":"key Items from the document on this policy, importent key points like numbers, dates, and names", 
     "iscompliant": "yes/no"
     }]}
    6. Compare the document content against the policy items provided. If any policy is violated or not followed, indicate this in the iscompliant field as a "no".
    7. The original_policy field should include the original policy text from the document, with no changes or edits.
    8. The policy items provided in the list are:
            ''' + str(policy_list)
    
    openai_response = client.beta.chat.completions.parse(  
        model=model_deployment,
        messages=[  
            {"role": "system", "content": prompt},  
            {"role": "user", "content": str(input_text)},  
        ],  
        response_format=SummaryResponse,  
    )  
    try:  
        openai_sentiment_response_post_text = openai_response.choices[0].message.parsed  
        response = json.loads(openai_sentiment_response_post_text.model_dump_json(indent=2))
        print(response)
    except Exception as e:  
        print(f"Error converting to JSON sentiment from OpenAI: {e}")
        return  


    return response
