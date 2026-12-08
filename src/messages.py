from typing import Any
from langchain.messages import AIMessage, ToolMessage, SystemMessage, HumanMessage

def user_input(text:str)->dict[str,str]:
    """Function to format user input into a dictionary."""
    return {"role":"user","content":text}

def last_ai_text(messages:list[Any])->str:
    """Function to retrieve the last AI-generated text from a list of messages."""
    for message in reversed(messages):
        if not isinstance(message,AIMessage):
            continue
        if getattr(message,"tool_calls",None):
            continue
        content=message.content
        if isinstance(content,str):
            return content
        if isinstance(content,list):
            parts=[
                block.get("text","") for block in content if isinstance(block,dict) and block.get("type")=="text"
            ]
            return "\n".join(part for part in parts if part)
    return ""

def last_tool_text(messages:list[Any])->str:
    """Function to retrieve the last tool-generated text from a list of messages."""
    for message in reversed(messages):
        if isinstance(message,ToolMessage):
            content=message.content
            return content if isinstance(content,str) else str(content)
    return ""

def describe_message(message)->str:
    """Useful for logging and debugging"""
    role=type(message).__name__.replace("Message","").lower()
    content=message.content
    preview=content if isinstance(content,str) else str(content)
    preview=preview.replace("\n"," ")
    extra=""
    if isinstance(message,AIMessage) and message.tool_calls:
        names=", ".join(call.get("name","?" )for call in message.tool_calls)
        extra=f" tools=[{names}]"
    if isinstance(message,ToolMessage):
        extra=f" tool_call_id={message.tool_call_id}"
    if isinstance(message,SystemMessage):
        extra=" system"
    if isinstance(message,HumanMessage):
        extra=" human"
    return f" {role}{extra}: {preview}"
    