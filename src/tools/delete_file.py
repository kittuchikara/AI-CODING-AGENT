from langchain.tools import tool
from pathlib import Path
from config.config import get_work_dir


@tool
def delete_file(path: str) -> str:
    """Delete a specific file inside the workspace.

    Use this tool when the user explicitly requests
    to delete or remove a file. Does not delete directories.

    Args:
        path: Relative path of the file to delete.
    """

    try:
        work_dir = Path(get_work_dir()).resolve()
        target = work_dir / path
        file_path = target.resolve()

        # Ensure the file is inside the workspace
        if not file_path.is_relative_to(work_dir):
            return "Error: Access outside workspace is not allowed."

        # Prevent deletion through symbolic links
        if target.is_symlink():
            return "Error: Symbolic links are not allowed."

        # Check if the file exists
        if not file_path.exists():
            return f"Error: File '{path}' does not exist."

        # Prevent directory deletion
        if not file_path.is_file():
            return f"Error: '{path}' is not a file."

        # Delete the file
        file_path.unlink()

        return f"File '{path}' deleted successfully."

    except Exception as e:
        return f"Error deleting file '{path}': {e}"