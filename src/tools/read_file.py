from langchain_core.tools import tool
from tools.paths import resolve_work_path, is_path_blocked
from config.config import get_work_dir

@tool
def read_file(path: str) -> str:
    """Read and return the content of a file within the working directory."""
    try:
        file_path = resolve_work_path(path)

        if is_path_blocked(path) or is_path_blocked(
            file_path.relative_to(get_work_dir()).as_posix()
        ):
            return "Error: Access to this file is blocked."

        if not file_path.exists():
            return f"Error: File '{path}' does not exist."

        if not file_path.is_file():
            return f"Error: '{path}' is not a file."

        return file_path.read_text(encoding="utf-8")

    except Exception as e:
        return f"Error reading file: {str(e)}"