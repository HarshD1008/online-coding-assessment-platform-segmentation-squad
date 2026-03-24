from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel
from typing import List, Dict, Any

from analyzer import normalize_ast, calculate_similarity, check_intra_assessment_collision, detect_llm_heuristics, perform_global_web_search
import database

app = FastAPI()
templates = Jinja2Templates(directory="templates")

class CodeComparisonRequest(BaseModel):
    code_a: str
    code_b: str
    language: str = "python"

# Existing Endpoint kept for backward compatibility
@app.post("/evaluate-similarity")
async def evaluate_similarity(request: CodeComparisonRequest):
    try:
        nodes_a = normalize_ast(request.code_a, request.language)
        nodes_b = normalize_ast(request.code_b, request.language)
    except Exception:
        raise HTTPException(status_code=400, detail="Syntax Error: Cannot evaluate invalid code.")
    
    similarity_score = calculate_similarity(nodes_a, nodes_b)
    return {"similarity_score": similarity_score}


class TelemetryData(BaseModel):
    keystrokes: List[Dict[str, Any]]
    tabSwitches: List[Dict[str, Any]]
    pastes: List[Dict[str, Any]]

class ComprehensiveRequest(BaseModel):
    assessment_id: str
    user_id: str
    code: str
    language: str = "python"
    telemetry: TelemetryData

@app.get("/ui", response_class=HTMLResponse)
async def get_ui(request: Request):
    return templates.TemplateResponse("index.html", {"request": request})

@app.post("/evaluate-comprehensive")
async def evaluate_comprehensive(request: ComprehensiveRequest):
    try:
        nodes = normalize_ast(request.code, request.language)
    except Exception:
        raise HTTPException(status_code=400, detail="Syntax Error: Cannot evaluate invalid code.")
    
    # 1. Intra-assessment similarity
    highest_sim = await check_intra_assessment_collision(request.assessment_id, nodes)
    
    # 2. LLM / Gen AI Heuristics
    ai_score, ai_flags = detect_llm_heuristics(request.telemetry.dict())

    # 3. Web Scraping checks (Real Search API)
    web_matches = perform_global_web_search(request.code)

    report = {
        "assessment_id": request.assessment_id,
        "user_id": request.user_id,
        "similarity_score": highest_sim,
        "ai_probability_score": ai_score,
        "flags": ai_flags,
        "web_matches": web_matches
    }

    # 4. Store submission and telemetry in DB
    # We store the "node list" to make future collisions fast
    await database.submissions_collection.insert_one({
        "assessment_id": request.assessment_id,
        "user_id": request.user_id,
        "code": request.code,
        "ast_nodes": nodes,
        "report": report
    })

    await database.behavior_logs_collection.insert_one({
        "user_id": request.user_id,
        "assessment_id": request.assessment_id,
        "telemetry": request.telemetry.dict()
    })

    return report
