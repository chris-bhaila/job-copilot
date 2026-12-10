from fastapi import APIRouter
from fastapi.concurrency import run_in_threadpool

from app.schemas import AnalyzeRequest
from rag.matcher import JobFitReport, analyze_job_fit

router = APIRouter()


@router.post("/analyze", response_model=JobFitReport)
async def analyze(req: AnalyzeRequest):
    # analyze_job_fit makes blocking LLM/embedding calls; keep them off the event loop.
    return await run_in_threadpool(analyze_job_fit, req.jd_text)
