import json 
import re
from datetime import datetime, UTC
from typing import Any, Callable
from langchain.agents.middleware import AgentMiddleware
from langchain.tools.tool_node import ToolCallRequest
from langchain.messages import ToolMessage 
from langgraph.types import Command

from config.config import get_work_dir

from tools.paths import is_path_blocked, resolve_work_path

_FILE_TOOLS = {"read_file", "write_file", "edit_file", "list_files","delete_file"}

BLOCKED_EDIT_PATTERNS = (
    r"\bos\.system\s*\(",
    r"\bsubprocess\b",
    r"\beval\s*\(",
    r"\bexec\s*\(",
    r"__import__\s*\(",
)

def _tool_message(request: ToolCallRequest, reason: str) -> ToolMessage:
    return ToolMessage(
        content=reason,
        name=request.tool_call.get("name"),
        tool_call_id=request.tool_call.get("id")
    )

def deny_reason(tool_name:str,args:dict[str,Any])->str|None:
    """
    Return a denial message or None if the call may proceed.

    """
    if tool_name=="run_command":
        return None
    if tool_name not in _FILE_TOOLS:
        return None
    path=args.get("path","")

    if is_path_blocked(str(path)):
        return (
            f"Blocked by middleware: access to protected path {path} is not allowed."
        )
    try:
        file_path = resolve_work_path(path)

        if is_path_blocked(str(file_path)):
            return "Blocked by middleware: protected path."

        if tool_name=="read_file":
            
            
            if file_path.is_file() and file_path.stat().st_size > 1024 * 1024 * 10: # 10MB
                return (
                    f"Blocked by middleware: file {file_path} is too large to read."
            )
    except (ValueError, OSError) as e:
        return f"Blocked by middleware: {e}"
    payload=""
    if tool_name=="write_file":
        payload=str(args.get("content",""))
    elif tool_name=="edit_file":
        payload=str(args.get("new_str",""))

    if payload:
        for pattern in BLOCKED_EDIT_PATTERNS:
            if re.search(pattern, payload):
                return (
                    f"Blocked by middleware: payload matches blocked pattern {pattern!r}"
                )
    return None

class ProtectionMiddleware(AgentMiddleware):
    """Short circuit tool calls that target secret or dangerous payloads."""

    def wrap_tool_call(
            self,
            request: ToolCallRequest,
            handler: Callable[[ToolCallRequest], ToolMessage|Command]
    )->ToolMessage|Command:
        name=request.tool_call.get("name","")
        arguments=request.tool_call.get("args",{})

        reason=deny_reason(name, arguments)

        if reason is not None:
            return _tool_message(request, reason)
        return handler(request)
