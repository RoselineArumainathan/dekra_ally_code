import json
import argparse
import requests

# Simplified client: arguments map 1:1 to the /score POST body fields only.
# Required fields: question, query_type, group (repeatable), language, filename
# Optional: chat_history (repeatable plain text turns)
#
# Usage examples:
#   
#python test_score.py --question "Hello file" --query-type 1 --group default --language English --filename "250401_Polpharma_CDA 2.docx"
DEFAULT_URL = "http://127.0.0.1:8000/score"

def main():
    parser = argparse.ArgumentParser(description="Invoke /score with only body field arguments")
    parser.add_argument("--question", required=True, help="Question / document text")
    parser.add_argument("--query-type", type=int, dest="query_type", required=True, help="Query type integer")
    parser.add_argument("--group", action="append", required=True, help="Group identifier (may repeat)")
    parser.add_argument("--language", required=True, help="Language")
    parser.add_argument("--filename", required=True, help="Filename context")
    parser.add_argument("--chat-history", dest="chat_history", action="append", default=[], help="Add a chat history turn (plain text); may repeat")
    parser.add_argument("--url", default=DEFAULT_URL, help="Full /score endpoint URL (optional)")
    parser.add_argument("--output", help="Write output JSON to this file (optional)")
    args = parser.parse_args()

    body = {
        "chat_history": args.chat_history,
        "question": args.question,
        "query_type": args.query_type,
        "group": args.group,
        "language": args.language,
        "filename": args.filename,
    }

    try:
        resp = requests.post(args.url, json=body, timeout=30)
    except requests.RequestException as e:
        raise SystemExit(f"Request failed: {e}")

    if resp.status_code != 200:
        print(f"Error {resp.status_code}: {resp.text}")
        raise SystemExit(1)

    data = resp.json()
    output_json = json.dumps(data, ensure_ascii=False, indent=2)

    if args.output:
        try:
            with open(args.output, "w", encoding="utf-8") as f:
                f.write(output_json)
            print(f"Output written to {args.output}")
        except Exception as e:
            print(f"Failed to write output file: {e}")
            raise SystemExit(1)
    else:
        print(output_json)

    if 'answer' not in data:
        raise SystemExit("Response missing 'answer' field")

if __name__ == "__main__":
    main()
