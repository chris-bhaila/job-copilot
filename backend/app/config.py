import os
from dotenv import load_dotenv

load_dotenv(override=True)

GROQ_API_KEY = os.getenv("GROQ_API_KEY")
GROQ_MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")

# The free tier allows 8000 tokens per minute. One analysis makes ~20 sequential calls, so a
# 429 is expected. The Groq SDK honors the retry-after header, so more retries wait out the minute.
GROQ_MAX_RETRIES = 8
GROQ_TIMEOUT_SECONDS = 120

if not GROQ_API_KEY:
    raise RuntimeError(
        "GROQ_API_KEY is not set. Create backend/.env with GROQ_API_KEY=<your key>."
    )