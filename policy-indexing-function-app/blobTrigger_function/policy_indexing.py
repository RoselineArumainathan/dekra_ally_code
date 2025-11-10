import os
import re
import uuid
import json
import logging

import langcodes
from langdetect import detect

from docx import Document
import docx2txt

import fitz  # PyMuPDF
from PIL import Image
import pytesseract

from io import BytesIO

import openai
from openai import AzureOpenAI

from azure.core.credentials import AzureKeyCredential
from azure.search.documents import SearchClient
from azure.search.documents.models import QueryType
from azure.search.documents.indexes import SearchIndexClient
from azure.search.documents.indexes.models import (
    SearchIndex,
    SimpleField,
    SearchableField,
    SearchField,
    SearchFieldDataType,
    VectorSearch,
    HnswAlgorithmConfiguration,
    HnswParameters,
    VectorSearchProfile,
    VectorSearchAlgorithmKind,
    VectorSearchAlgorithmMetric,
)


# Azure config
AZURE_SEARCH_ENDPOINT = "Paste search endpoint here"
AZURE_SEARCH_KEY = "Paste search api key here"
INDEX_NAME = "legal-instructions"

AZURE_OPENAI_ENDPOINT = "Paste openai endpoint here"
AZURE_OPENAI_API_KEY = "Paste openai key here"
AZURE_OPENAI_DEPLOYMENT = "gpt-4o"
AZURE_EMBEDDING_DEPLOYMENT = "text-embedding-ada-002"


SYSTEM_PROMPT = """
You are a legal policy extraction assistant. Your job is to extract structured information from policy or compliance text.

IMPORTANT:
- The input text is always in its ORIGINAL LANGUAGE (e.g., German, French, English).
- You MUST NOT translate, paraphrase, or change the language of any part of the text.
- Your output fields (title, instruction, tags) MUST BE IN THE SAME LANGUAGE as the input text.
- Keep the text precise and clear, but preserve the original wording and language.
- Return valid JSON with these exact fields:

{
  "title": "A concise, specific title of the policy clause in the original language",
  "instruction": "A clear and enforceable instruction extracted from the input text, in the original language",
  "tags": ["RelevantTag1", "RelevantTag2"], 
  "severity": 2
}
"""

def detect_language(text):
    try:
        code = detect(text)
        language_name = langcodes.get(code).language_name().title()
        return language_name
    except:
        return "Unknown"

def get_raw_text(path):
    return docx2txt.process(path)


def process_with_gpt(raw_text):

    prompt = f"""
    You are a document analysis assistant. The following text is extracted from a DOCX file.
    Can you please extract the content in a way where you retain all the original text from pargraphs as well as from tables in an arranged manner, 
    so that the tables are converted into paragraphs - with columns or headers distributed correctly as given for each row in structure. 
    According to me, in a table like structure - each row will be a paragraph mostly.
    Include all the headings - for each clause/pargraph - headings like 'Topic, Possible Issue, DEKRA Requirement, Standard Comment, Example Wording, Negotiable, Compromise Proposal / Wording' (if they exist in document )
    Mention which section each topic belongs to - General, NDA-Specific or Optional as the last line of each Topic. 
    Also, preserve the orginal language of the document.
    
    Document content starts below:
    {raw_text}
    """
    # Set environment variables so OpenAI knows you're using Azure
    os.environ["OPENAI_API_TYPE"] = "azure"
    os.environ["OPENAI_API_BASE"] = AZURE_OPENAI_ENDPOINT
    os.environ["OPENAI_API_VERSION"] = "2023-06-01-preview"

    openai.api_key = AZURE_OPENAI_API_KEY
    messages = [
        {"role": "system", "content": "You are a document analysis assistant."},
        {"role": "user", "content": prompt}
    ]
    response = openai.chat.completions.create(
    model="gpt-4o",
    messages=messages,
    temperature=0.2,
    max_tokens=4000)

    result = response.choices[0].message.content
    logging.info("full result")
    logging.info(result)
    return result


def extract_text_from_pdf(path):
    try:
        doc = fitz.open(path)
        text = "".join(page.get_text() for page in doc)
        return text.strip() or ocr_pdf(path)
    except:
        return ocr_pdf(path)


def ocr_pdf(path):
    doc = fitz.open(path)
    texts = []
    for page in doc:
        pix = page.get_pixmap(dpi=300)
        img = Image.open(BytesIO(pix.tobytes()))
        texts.append(pytesseract.image_to_string(img))
    return "\n".join(texts).strip()

def smart_chunk_with_openai(text):
    prompt = """
You are a document processor. Given a long policy text in its original language, split it into coherent policy clauses that can stand alone.

IMPORTANT:
- Keep all output in the ORIGINAL LANGUAGE of the input text.
- Return only a JSON array of clauses. Inside teh content of each clause- keep all the content exactly as it is, don't skip any text even if you think it is irrelevant.
- Do not translate or change the language.

Example output: [
"Clause 1: Topic: Term
Possible Issue: The term and the post-contractual confidentiality obligation together are longer than 10 years.  
DEKRA Requirement: Maximum term of 10 years.  
Standard Comment: A term of over 10 years is not market standard and must be rejected due to group policies. In addition, business secrets nowadays are often not relevant for more than 5 years.  
Example Wording: This Agreement shall enter into force upon signature by both Parties and shall end three (3) years after the end of the exchange of information on the Project (“Term”). The obligation to maintain confidentiality shall remain in force for further three (3) years after the termination of this Agreement.  
Negotiable: Yes (in justifiable individual cases)  
Compromise Proposal / Wording: None  
Section: General",
Clause 2: xxx ]
"""
    client = AzureOpenAI(
        api_key=AZURE_OPENAI_API_KEY,
        api_version="2023-05-15",
        azure_endpoint=AZURE_OPENAI_ENDPOINT
    )
    resp = client.chat.completions.create(
        model=AZURE_OPENAI_DEPLOYMENT,
        messages=[
            {"role": "system", "content": prompt},
            {"role": "user", "content": text}
        ],
        temperature=0.2
    )
    raw = resp.choices[0].message.content
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        match = re.search(r"\[.*\]", raw, re.DOTALL)
        if match:
            return json.loads(match.group())
        raise ValueError(f"Could not parse smart chunks: {raw}")

def analyze_text_with_openai(text):
    client = AzureOpenAI(
        api_key=AZURE_OPENAI_API_KEY,
        api_version="2023-05-15",
        azure_endpoint=AZURE_OPENAI_ENDPOINT
    )
    resp = client.chat.completions.create(
        model=AZURE_OPENAI_DEPLOYMENT,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": text}
        ],
        temperature=0.2
    )
    content = resp.choices[0].message.content
    try:
        return json.loads(content)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", content, re.DOTALL)
        if match:
            return json.loads(match.group())
        raise ValueError(f"Invalid JSON from OpenAI: {content}")

def get_embedding(text):
    client = AzureOpenAI(
        api_key=AZURE_OPENAI_API_KEY,
        api_version="2024-12-01-preview",
        azure_endpoint=AZURE_OPENAI_ENDPOINT
    )
    resp = client.embeddings.create(model=AZURE_EMBEDDING_DEPLOYMENT, input=[text])
    return resp.data[0].embedding

def is_file_indexed(filename):
    client = SearchClient(
        endpoint=AZURE_SEARCH_ENDPOINT,
        index_name=INDEX_NAME,
        credential=AzureKeyCredential(AZURE_SEARCH_KEY)
    )
    try:
        results = client.search("*", filter=f"filename eq '{filename}'", top=1)
        return any(True for _ in results)
    except:
        return False
 
def clause_exists(instruction_text):
    client = SearchClient(
        endpoint=AZURE_SEARCH_ENDPOINT,
        index_name=INDEX_NAME,
        credential=AzureKeyCredential(AZURE_SEARCH_KEY)
    )
    try:
        results = client.search(
            search_text=f'"{instruction_text}"',
            search_fields=["instruction"],
            top=1,
            query_type=QueryType.SIMPLE
        )
        return any(True for _ in results)
    except Exception as e:
        print(f"Failed duplicate check: {e}")
        return False

def upload_to_search(record):
    if clause_exists(record["instruction"]):

        logging.info(f"Duplicate clause: {record['title']}")
        return
    logging.info("chunk uploaded")
    client = SearchClient(
        endpoint=AZURE_SEARCH_ENDPOINT,
        index_name=INDEX_NAME,
        credential=AzureKeyCredential(AZURE_SEARCH_KEY)
    )
    try:
        client.upload_documents(documents=[record])
        print(f"Uploaded: {record['title']} from file: {record['filename']}")
    except Exception as e:
        print(f"Upload failed for '{record['title']}' in file '{record['filename']}': {e}")

def create_index_if_not_exists():
    client = SearchIndexClient(
        endpoint=AZURE_SEARCH_ENDPOINT,
        credential=AzureKeyCredential(AZURE_SEARCH_KEY)
    )
    if INDEX_NAME in [i.name for i in client.list_indexes()]:
        print("Search index already exists.")
        return

    fields = [
        SimpleField(name="id", type=SearchFieldDataType.String, key=True, sortable=True),
        SimpleField(name="PolicyId", type=SearchFieldDataType.String, filterable=True),
        SimpleField(name="filename", type=SearchFieldDataType.String, filterable=True),
        SearchableField(name="title", type=SearchFieldDataType.String),
        SearchableField(name="instruction", type=SearchFieldDataType.String),
        SearchField(name="embedding", type=SearchFieldDataType.Collection(SearchFieldDataType.Single),
                    searchable=True, vector_search_dimensions=1536, vector_search_profile_name="myHnswProfile"),
        SearchField(name="tags", type=SearchFieldDataType.Collection(SearchFieldDataType.String),
                    filterable=True, facetable=True),
        SimpleField(name="locked", type=SearchFieldDataType.Boolean, filterable=True),
        SearchField(name="groups", type=SearchFieldDataType.Collection(SearchFieldDataType.String),
                    filterable=True),
        SimpleField(name="severity", type=SearchFieldDataType.Int32, filterable=True),
        SimpleField(name="language", type=SearchFieldDataType.String, filterable=True),
        SearchableField(name="original_text", type=SearchFieldDataType.String)
    ]

    vector_search = VectorSearch(
        algorithms=[HnswAlgorithmConfiguration(
            name="myHnsw",
            kind=VectorSearchAlgorithmKind.HNSW,
            parameters=HnswParameters(m=5, ef_construction=300, ef_search=400,
                                      metric=VectorSearchAlgorithmMetric.COSINE)
        )],
        profiles=[VectorSearchProfile(name="myHnswProfile", algorithm_configuration_name="myHnsw")]
    )

    index = SearchIndex(name=INDEX_NAME, fields=fields, vector_search=vector_search)
    client.create_index(index)
    print("Created Azure Cognitive Search index.")

def process_blob(filename, filepath): 
    create_index_if_not_exists()
    
    cleaned_filename = filename.strip()
    if not cleaned_filename.endswith((".docx", ".pdf")):
        print(f"Unsupported file: {cleaned_filename}")
        return
    
    if is_file_indexed(cleaned_filename):
        print(f"Skipping file {cleaned_filename} - already indexed")
        return
    
    base_name = os.path.splitext(os.path.basename(cleaned_filename))[0]

    try:
        raw_text = get_raw_text(filepath)
        full_text = process_with_gpt(raw_text)
        #full_text = extract_text_from_docx(filepath) if cleaned_blob_name.endswith(".docx") else extract_text_from_pdf(filepath)
        
        if not full_text:
            print(f"No text found in {cleaned_filename}")
            return

        # Detect language
        detected_language = detect_language(full_text)
        logging.info(f"Detected language: {detected_language}")

    # Smart chunking - keep original language (with explicit instructions)
        clauses = smart_chunk_with_openai(full_text)
        logging.info("Number of chunks :")
        logging.info(len(clauses))
        if not clauses or not isinstance(clauses, list):
            logging.info(f"Chunking failed or no clauses in {filename}, fallback splitting.")
            clauses = re.split(r'\n(?=\d{1,2}\.|\w\.)', full_text)
            clauses = [c.strip() for c in clauses if len(c.strip()) > 30]

        for clause in clauses:
            try:
                structured = analyze_text_with_openai(clause)
                policy_id = f"{base_name}-{uuid.uuid4()}"   # <-- moved here
                title = structured.get("title", "No Title")
                logging.info(f"chunk Start :  {title}")
                instruction = structured.get("instruction", "").strip()
                tags = structured.get("tags", [])
                severity = structured.get("severity", 2)
                if not instruction:
                    print(f"Empty instruction skipped in {filename}")
                    continue
                if severity not in (1, 2):
                    severity = 2

                embedding = get_embedding(instruction)
                if len(embedding) != 1536:
                    print(f"Invalid embedding length for clause in {filename}")
                    continue

                record = {
                    "id": str(uuid.uuid4()),
                    "PolicyId": policy_id,
                    "filename": filename,
                    "title": title,
                    "instruction": instruction,
                    "embedding": embedding,
                    "tags": tags,
                    "locked": True,
                    "groups": [],
                    "severity": severity,
                    "language": detected_language,
                    "original_text": clause
                }

                upload_to_search(record)
                logging.info(f"chunk title processed : {title}")

            except Exception as e:
                logging.info(f"Error processing Policy {policy_id} in {cleaned_filename}: {e}")
                import traceback
                traceback.print_exc()

    except Exception as e:
        logging.info(f"Failed to process file {cleaned_filename}: {e}")
        import traceback
        traceback.print_exc()