import os
import sys
import argparse
from dotenv import load_dotenv
from openai import AzureOpenAI

load_dotenv(".env")

def build_client():
    endpoint = os.getenv("OPENAI_ENDPOINT", "").rstrip('/')
    api_key = os.getenv("OPENAI_API_KEY")
    api_version = os.getenv("OPENAI_API_VERSION", "2024-12-01-preview")
    if not (api_key and endpoint):
        raise RuntimeError("Missing OPENAI_API_KEY or OPENAI_ENDPOINT in environment/.env")
    return AzureOpenAI(api_key=api_key, azure_endpoint=endpoint, api_version=api_version)

def run_chat(prompt: str):
    deployment = os.getenv("OPENAI_DEPLOYMENT") or os.getenv("OPENAI_MODEL")
    if not deployment:
        raise RuntimeError("Set OPENAI_DEPLOYMENT (deployment name) in .env")
    client = build_client()
    resp = client.chat.completions.create(
        model=deployment,
        messages=[
            {"role": "system", "content": "You are a helpful assistant."},
            {"role": "user", "content": prompt}
        ],
        max_tokens=256,
        temperature=0.7,
    )
    return resp.choices[0].message.content

def main():
    parser = argparse.ArgumentParser(description="Test Azure OpenAI chat endpoint")
    parser.add_argument("prompt", nargs="*", default=["Hello, can you tell me a joke?"], help="Prompt to send")
    args = parser.parse_args()
    prompt = " ".join(args.prompt).strip()
    try:
        answer = run_chat(prompt)
        print("Prompt:", prompt)
        print("Response:", answer)
    except Exception as e:
        print("Error while calling OpenAI:", e, file=sys.stderr)
        sys.exit(1)

if __name__ == "__main__":
    main()
