from pydantic import BaseModel, Field


class AnalyzeRequest(BaseModel):
    jd_text: str = Field(min_length=20, description="Raw job description text")
