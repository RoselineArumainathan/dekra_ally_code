from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
import os
from dotenv import load_dotenv
from typing import List, Any
import json
 
# Import your tools
from summary_full_doc import summary_tool
from check_index import check_index_tool
from search_doc import search_doc_tool
from ask_result_format import ask_result_tool
from text_embedding import create_embedding
from search_policy import policy_tool
from summary_policy import policy_summary_tool
from all_policies import all_policies_tool
from iteration import iterative_tool
from document_summary import document_summary_tool
 
load_dotenv(".env")
 
app = FastAPI()
 
# Liberal CORS policy
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
 
# Request and Response Models
class ScoreRequest(BaseModel):
    chat_history: List[Any] = Field(default_factory=list)
    question: str
    query_type: int
    group: List[str]
    language: str
    filename: str
 
class ScoreResponse(BaseModel):
    answer: Any
 
# Utility: Convert escaped JSON string to original format
def convert_to_original_format(escaped_json_string):
    try:
        parsed_chunks = json.loads(escaped_json_string)
        return {"answer": parsed_chunks}
    except Exception as e:
        return {"error": f"Failed to convert format: {e}"}
 
@app.get("/")
def read_root():
    return {"message": "Hello, FastAPI!"}
 
@app.post("/score", response_model=ScoreResponse)
def score_endpoint(req: ScoreRequest):
    # query_type 1: summary_tool with conversion
    if req.query_type == 1 and req.filename:
        try:
            summary_data = summary_tool(req.filename,req.language) #language
            converted = convert_to_original_format(json.dumps(summary_data, ensure_ascii=False))
            return ScoreResponse(answer=converted)
        except Exception as e:
            return ScoreResponse(answer={"error": f"Error generating summary for '{req.filename}': {e}"})
 
    # query_type 99: check_index_tool
    if req.query_type == 99 and req.filename:
        try:
            exists = check_index_tool(req.filename)
            return ScoreResponse(answer={"answer": "true" if exists else "false"})
        except Exception as e:
            return ScoreResponse(answer={"error": f"Error checking index for '{req.filename}': {e}"})
 
    # query_type 10: iterative_tool
    if req.query_type == 10 and req.filename and req.language:
        try:
            result = iterative_tool(req.filename, req.language)
            return ScoreResponse(answer={"answer": result})
        except Exception as e:
            return ScoreResponse(answer={"error": f"Error processing query_type 10 for '{req.filename}': {e}"})
 
    # query_type 0: policy_summary_tool
    if req.query_type == 0 and req.question:
        try:
            policies = all_policies_tool()
            summary_obj = policy_summary_tool(req.question, policies)
            return ScoreResponse(answer={"answer": summary_obj})
        except Exception as e:
            return ScoreResponse(answer={"error": f"Error processing query_type 0: {e}"})
 
    # query_type 2: document_summary_tool with conversion
    if req.query_type == 2 and req.question:
        try:
            emb = create_embedding(req.question)
            policies = policy_tool(req.question, emb, req.group, req.language)
            summary_obj = document_summary_tool(req.language, req.question, policies)
 
            converted = convert_to_original_format(json.dumps(summary_obj, ensure_ascii=False))
            return ScoreResponse(answer=converted)
        except Exception as e:
            return ScoreResponse(answer={"error": f"Error processing query_type 2: {e}"})
 
    # query_type 3: search_doc_tool + ask_result_tool
    if req.query_type == 3 and req.question and req.filename:
        try:
            emb = create_embedding(req.question)
            search_results = search_doc_tool(req.question, emb, req.filename)
            answer_obj = ask_result_tool(req.question, search_results, req.language)
            return ScoreResponse(answer={"answer": answer_obj})
        except Exception as e:
            return ScoreResponse(answer={"error": f"Error processing query_type 3 for '{req.filename}': {e}"})
 
    # Default fallback
    synthesized_answer = {
        "answer": f"Processed query_type={req.query_type} for file '{req.filename}' in language '{req.language}'. "
                  f"Groups={len(req.group)}. Question (truncated): {req.question[:120]}..."
    }
    return ScoreResponse(answer=synthesized_answer)
 
 
