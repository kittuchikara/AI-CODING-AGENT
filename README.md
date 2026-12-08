# AI Coding Agent

An AI-powered coding assistant built using Python, LangChain, Groq, and Streamlit, with in-memory checkpointing using LangGraph's InMemorySaver.

The agent understands natural language instructions, manages files, generates and modifies code, executes shell commands, and performs automated testing with human-in-the-loop approval.

The project provides both a command-line interface (CLI) and a Streamlit-based chatbot interface.

## Features

- **Code Generation:** Generates source code based on natural language instructions.
- **File Management:** Creates, reads, edits, deletes, and lists files within the configured workspace.
- **Command Execution:** Executes Bash commands, runs programs, and performs automated testing.
- **Debugging:** Analyzes execution errors and attempts to fix code.
- **Background Process Management:** Starts development servers, lists background jobs, and stops running processes.
- **Human-in-the-Loop (HITL):** Requests user approval before executing configured operations.
- **Conversation Memory:** Maintains conversation context using LangGraph's InMemorySaver.
- **Structured Output:** Generates structured task summaries using Pydantic, including execution status and file-change details.
- **Middleware:** Implements audit logging, operation protection, model call limits, and retry handling.
- **Streamlit UI:** Provides a chatbot interface with conversation history, approval controls, task status, and file-change tracking.

## Tech Stack
Python | LangChain | LangGraph | Groq (GPT-OSS-120B) | Streamlit | Pydantic | Jinja2

## Architecture

The project uses a modular architecture that separates agent configuration, tools, middleware, prompts, runtime execution, and user interfaces.

The agent follows a two-stage execution approach:

1. **Execution Agent:** Processes user requests, invokes tools, handles human approval, and performs coding tasks.
2. **Summary Model:** Generates structured output based on the completed execution and tool results.

### Execution Flow

```text
User Request (CLI / Streamlit)
            |
            v
      Agent Runtime
            |
            v
    LangChain Coding Agent
            |
            v
        Middleware
            |
            v
   Human Approval (if required)
            |
            v
      Tool Execution
            |
            v
       Tool Results
            |
            v
   Agent (continue or finish)
            |
            v
      Summary Model
            |
            v
     Structured Response
```

## Available Tools

| Tool | Description |
|---|---|
| `read_file` | Reads file contents |
| `write_file` | Creates or overwrites files |
| `edit_file` | Performs targeted file modifications |
| `delete_file` | Deletes specified files |
| `list_files` | Lists workspace files and directories |
| `run_command` | Executes Bash commands |
| `list_jobs` | Lists registered background processes |
| `stop_job` | Stops a background process |

## Installation and Setup

### 1. Clone the repository

Clone this repository using its GitHub URL and navigate to the project root.

### 2. Create a virtual environment

```bash
python -m venv venv
```

Activate the virtual environment using Git Bash on Windows:

```bash
source venv/Scripts/activate
```

### 3. Install dependencies

```bash
python -m pip install -r requirements.txt
```
