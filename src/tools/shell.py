import re
import subprocess
import sys
import shlex
import os
import time
import shutil  # UPDATED
from pathlib import Path  # UPDATED

from langchain.tools import tool

from config.config import get_work_dir
from tools.jobs import (
    BackgroundJob,
    all_jobs,
    is_alive,
    now_iso,
    read_log_tail,
    register,
    stop_pid,
)


MAX_OUTPUT_CHARS = 8000
DEFAULT_TIMEOUT = 30


BLOCKED_COMMAND_PATTERNS = (
    r"\bsudo\b",
    r"\brm\s+-[a-zA-Z]*r[a-zA-Z]*f\b",
    r"\bmkfs\b",
    r"\bshutdown\b",
    r"\breboot\b",
    r":\(\)\s*\{",
    r"\bdd\s+if=",
    r"curl\s+[^|]*\|\s*(ba)?sh",
    r"wget\s+[^|]*\|\s*(ba)?sh",
    r"\bchmod\s+777\b",
)


SERVER_PATTERNS = (
    r"\bflask(?:\s+--app\s+\S+)?\s+run\b",
    r"\buvicorn\b",
    r"\bgunicorn\b",
    r"\bhypercorn\b",
    r"\bpython[0-9.]*\s+\S*app\.py\b",
    r"\bnpm\s+start\b",
    r"\bnpx\s+(serve|next|vite|nuxt)\b",
    r"\bstreamlit\s+run\b",
)


# Python-specific command patterns

_PIP_PREFIX = re.compile(
    r"^(?:pip[0-9.]*|python[0-9.]*\s+-m\s+pip)\b",
    re.IGNORECASE,
)

_PYTHON_PREFIX = re.compile(
    r"^python[0-9.]*\b",
    re.IGNORECASE,
)

_FLASK_PREFIX = re.compile(
    r"^flask\b",
    re.IGNORECASE,
)


def deny_command(command: str) -> str | None:
    """Return a denial message if a blocked pattern matches."""

    stripped = command.strip()

    if not stripped:
        return "Blocked: command is empty."

    for pattern in BLOCKED_COMMAND_PATTERNS:
        if re.search(pattern, command, flags=re.IGNORECASE):
            return (
                "Blocked: command matched a dangerous "
                f"pattern {pattern!r}"
            )

    return None  # No blocked pattern matched


def looks_like_server(command: str) -> bool:
    """Check whether a command appears to start a server."""

    return any(
        re.search(pattern, command, flags=re.IGNORECASE)
        for pattern in SERVER_PATTERNS
    )


# UPDATED: Support Bash execution on Windows and Linux

def _shell_args(command: str) -> list[str]:
    """Return Bash execution arguments for the host OS."""

    if os.name == "nt":
        bash = r"C:\Program Files\Git\bin\bash.exe"

        if not Path(bash).is_file():
            bash = shutil.which("bash.exe")

        if not bash:
            raise FileNotFoundError("Git Bash not found.")

        return [bash, "-lc", command]

    return ["/bin/bash", "-lc", command]


def rewrite_command(command: str) -> str:
    """Rewrite Python commands to use the current interpreter."""

    # UPDATED: Convert Windows paths into Bash-compatible paths
    exe = shlex.quote(Path(sys.executable).as_posix())

    stripped = command.strip()

    if _PIP_PREFIX.match(stripped):
        return _PIP_PREFIX.sub(
            lambda _: f"{exe} -m pip",
            stripped,
            count=1,
        )

    if _PYTHON_PREFIX.match(stripped):
        return _PYTHON_PREFIX.sub(
            lambda _: exe,
            stripped,
            count=1,
        )

    if _FLASK_PREFIX.match(stripped):
        return _FLASK_PREFIX.sub(
            lambda _: f"{exe} -m flask",
            stripped,
            count=1,
        )

    return stripped


def _clip(text: str) -> str:
    """Limit the amount of output returned to the agent."""

    if len(text) <= MAX_OUTPUT_CHARS:
        return text

    return text[:MAX_OUTPUT_CHARS] + "\n... (truncated)"


def _run_foreground(command: str, timeout: int) -> str:
    """Execute a command and wait for its completion."""

    cwd = get_work_dir()
    cwd.mkdir(parents=True, exist_ok=True)

    env = os.environ.copy()
    env.setdefault("PYTHONUNBUFFERED", "1")

    try:
        completed = subprocess.run(
            _shell_args(command),  # UPDATED
            cwd=cwd,
            env=env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
        )

    except subprocess.TimeoutExpired as e:
        stdout = e.stdout or b""
        stderr = e.stderr or b""

        if isinstance(stdout, bytes):
            stdout = stdout.decode(
                "utf-8", errors="replace"
            )

        if isinstance(stderr, bytes):
            stderr = stderr.decode(
                "utf-8", errors="replace"
            )

        output = stdout + "\n" + stderr

        return (
            f"Timed out after {timeout}s.\n"
            "If this is a server, rerun with "
            "background=true after checking existing processes.\n"
            f"{_clip(output)}"
        )

    except OSError as e:
        return f"Error executing command: {e}"

    # Command finished execution

    chunks = []

    if completed.stdout:
        chunks.append(completed.stdout.rstrip())

    if completed.stderr:
        chunks.append(completed.stderr.rstrip())

    body = "\n".join(chunks) if chunks else "No output."

    return (
        f"exit_code={completed.returncode}\n"
        f"cwd={cwd}\n"
        f"{_clip(body)}"
    )


def _run_background(command: str) -> str:
    """Start a background process and register its details."""

    cwd = get_work_dir()
    cwd.mkdir(parents=True, exist_ok=True)

    env = os.environ.copy()
    env.setdefault("PYTHONUNBUFFERED", "1")

    log_dir = cwd / ".agent_jobs"
    log_dir.mkdir(parents=True, exist_ok=True)

    stamp = now_iso().replace(":", "").replace("+", "")
    tmp_log = log_dir / f"pending-{stamp}.log"

    try:
        with tmp_log.open("w", encoding="utf-8") as log_file:
            proc = subprocess.Popen(
                _shell_args(command),  # UPDATED
                cwd=cwd,
                env=env,
                stdout=log_file,
                stderr=subprocess.STDOUT,
                start_new_session=(os.name != "nt"),  # UPDATED
            )

    except OSError as e:
        return f"Error starting background command: {e}"

    log_path = log_dir / f"{proc.pid}.log"

    try:
        tmp_log.rename(log_path)
    except OSError:
        # Keep using the original log if renaming fails.
        log_path = tmp_log

    register(
        BackgroundJob(
            pid=proc.pid,
            command=command,
            log_path=log_path,
            started_at=now_iso(),
            proc=proc,
        )
    )

    # Wait briefly to detect immediate startup failures.

    time.sleep(1)

    tail = read_log_tail(log_path)

    if proc.poll() is not None:
        stop_pid(proc.pid)

        return (
            f"Background command exited immediately "
            f"(pid={proc.pid}).\n"
            f"exit_code={proc.returncode}\n"
            f"{_clip(tail)}"
        )

    # Extract URLs from the process logs.

    urls = re.findall(r"https?://[^\s]+", tail)

    url_line = (
        f"URL detected in logs: {urls[0]}\n"
        if urls
        else "Server URL not detected yet. Check list_jobs.\n"
    )

    return (
        f"{url_line}\n"
        f"Started background job (pid={proc.pid}).\n"
        f"Log: {log_path}\n"
        f"cwd={cwd}\n"
        "Use list_jobs/stop_job to manage it.\n"
        "------ output so far ------\n"
        f"{_clip(tail) or 'No output yet.'}"
    )


@tool
def stop_job(pid: int) -> str:
    """
    Stop a background job previously started by run_command.

    Args:
        pid: The process ID of the job to stop.
    """

    return stop_pid(pid)


@tool
def run_command(
    command: str,
    background: bool = False,
    timeout_seconds: int = 0,
) -> str:
    """
    Run a Bash command in the working directory
    on the host machine, not in a sandbox.

    Supports:
    - Running Python programs and tests.
    - Compiling and executing source code.
    - Deleting explicitly requested workspace files
      using rm.
    - Installing approved dependencies.
    - Starting and managing development servers.

    Foreground commands wait for completion.
    Server-like commands are automatically backgrounded.

    Args:
        command: Bash command to execute.
        background: Start the process in the background.
        timeout_seconds: Foreground execution timeout.
            Zero uses the default timeout of 30 seconds.
    """

    blocked = deny_command(command)

    if blocked:
        return blocked

    timeout = (
        timeout_seconds
        if timeout_seconds > 0
        else DEFAULT_TIMEOUT
    )

    background = bool(background) or looks_like_server(command)

    command = rewrite_command(command)

    if background:
        return _run_background(command)

    return _run_foreground(command, timeout)


@tool
def list_jobs() -> str:
    """
    List background processes previously started
    by run_command, including their recent logs.
    """

    jobs = all_jobs()

    if not jobs:
        return "No background jobs registered."

    lines = []

    for job in jobs:
        state = "running" if is_alive(job.pid) else "exited"

        lines.append(
            f"pid={job.pid} "
            f"state={state} "
            f"started={job.started_at} "
            f"cmd={job.command}"
        )

        tail = read_log_tail(
            job.log_path,
            max_chars=800,
        )

        if tail:
            lines.append(tail.rstrip())

        lines.append("--------------------------------")

    return "\n".join(lines)