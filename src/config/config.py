import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

GROQ_API_KEY = os.getenv("GROQ_API_KEY")

PROJECT_ROOT=Path(__file__).resolve().parent.parent.parent

PROMPTS_DIR=PROJECT_ROOT/"prompts"

DEFAULT_WORK_DIR=PROJECT_ROOT/"workspace"

AGENT_NAME="Coding Agent"

MAX_MODEL_CALLS_PER_RUN=int(os.getenv("MAX_MODEL_CALLS_PER_RUN", 10))

MAX_READ_BYTES=int(os.getenv("MAX_READ_BYTES", 1000000)) 

def hitl_enabled() -> bool:
    return os.getenv("HITL_ENABLED", "true").lower() in ["true", "1", "yes"]

def get_work_dir() -> Path:
    override=os.getenv("WORK_DIR","").strip()
    if override:
        return Path(override).expanduser().resolve()
    else:
        return DEFAULT_WORK_DIR.resolve()
