import groq
from fastapi import APIRouter, HTTPException
from fastapi.concurrency import run_in_threadpool

from app.schemas import AnalyzeRequest
from rag.matcher import JobFitReport, analyze_job_fit

router = APIRouter()


@router.post("/analyze", response_model=JobFitReport)
async def analyze(req: AnalyzeRequest):
    # analyze_job_fit makes blocking LLM/embedding calls; keep them off the event loop.
    try:
        return await run_in_threadpool(analyze_job_fit, req.jd_text)
    except groq.RateLimitError:
        # Raised only after the client has used up all its retries.
        raise HTTPException(status_code=429, detail="Rate limit reached, please retry in a minute")
