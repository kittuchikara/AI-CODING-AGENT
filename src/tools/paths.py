from fnmatch import fnmatch
from pathlib import Path
from config.config import get_work_dir

BLOCKED_PATH_PATTERNS = [
    # Environment variables and secrets
    ".env",
    ".env.*",
    "*.pem",
    "*.key",
    "*.p12",
    "*.pfx",
    "*credentials*.json",
    "*secrets*.json",

    # Git internal files
    ".git",
    ".git/**",

    # Python virtual environments
    "venv/**",
    ".venv/**",
    "venv3/**",

    # Dependencies and cache
    "node_modules/**",
    "__pycache__/**",
    "*.pyc",

    # SSH and cloud credentials
    ".ssh/**",
    ".aws/**",
    ".azure/**",
    ".kube/**",

    # System directories
    "C:/Windows/**",
    "C:/Program Files/**",
    "/etc/**",
    "/root/**",
    "/sys/**",
    "/proc/**",

    # Parent directory traversal
    "..",
    "../*",
    "**/../**",
]

def normalize_path(path: str) -> str:
    """Normalize a path to a consistent format."""
    normalized = Path(path).as_posix()
    if normalized.startswith("./"):
        normalized = normalized[2:]
    return normalized

def is_path_blocked(path: str) -> bool:
    normalized_path = normalize_path(path)
    return any(fnmatch(normalized_path, pattern) for pattern in BLOCKED_PATH_PATTERNS)

def resolve_work_path(path:str)->Path:
    work_dir=get_work_dir()
    work_dir.mkdir(parents=True, exist_ok=True)
    candidate=(work_dir/path).resolve()
    try:
        candidate.relative_to(work_dir)
    except ValueError:
        raise ValueError(f"Path {candidate} is outside the work directory {work_dir}")  
    return candidate