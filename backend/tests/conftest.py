import os

# config.py refuses to import without a key. Tests never call Groq (the LLM is faked),
# so a dummy value is enough.
os.environ.setdefault("GROQ_API_KEY", "test-key-not-used")
