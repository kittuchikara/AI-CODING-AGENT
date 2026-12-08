from config.config import get_work_dir
from models import select_provider
from memory import make_checkpointer,thread_config
from agent import build_agent
import uuid
from prompts import build_greeting
from runtime import AgentTurnResult, format_interrupt, start_turn, resume_turn
from typing import Any

def _ask_yes_or_no(name:str)->bool:
    while True:
        answer = input(f"Allow {name}? (y/N): ").strip().lower()
        if answer in {"yes","y"}:
            return True
        if answer in {"no","n"}:
            return False
        print("Please answer with 'y' or 'n'.", flush=True)

def _prompt_decision(pending: dict[str, Any]) -> list[dict]:
    print("\n--- human-in-the-loop ---", flush=True)
    print(format_interrupt(pending), flush=True)

    requests=pending.get("action_requests") or []
    decisions=[]
    for action in requests:
        name=action.get("name","tool")
        approved=_ask_yes_or_no(name)

        if approved:
            decisions.append({
                "type":"approve"
            })
        else:
            decisions.append({
                "type":"reject",
                "messages":(
                    f"User declined {name}. Do not immediately retry the same command"
                    "Explain what failed or ask the user"
                )
            })
    print("--------------------------------\n", flush=True)
    return decisions

def _drain(agent, result: AgentTurnResult, config: dict) -> AgentTurnResult:
    while result.pending_interrupt is not None:
        decision=_prompt_decision(result.pending_interrupt)
        result=resume_turn(agent,decision,config)
    return result


def chat()->None:
    work_dir=get_work_dir()
    work_dir.mkdir(parents=True,exist_ok=True)
    provider=select_provider()
    checkpointer=make_checkpointer()
    agent=build_agent(checkpointer=checkpointer)
    config=thread_config(str(uuid.uuid4()))

    print(build_greeting())
    print(f"Provider: {provider.name},{provider.model}")
    print(f"Working directory: {work_dir}")
    print("Type 'exit', 'quit', 'q' to stop. ")

    while True:
        user_input=input("You: ").strip()

        if user_input.lower() in {"exit","quit","q"}:
            break

        if not user_input:
            continue

        try:
            result = _drain(agent, start_turn(agent, user_input, config), config)
        except RuntimeError as e:
            print(f"LLM: {e}\n")
            continue 
            
        except Exception as e:
            print(f"LLM: {type(e).__name__}: {e}\n")
            continue 

        # print(f"LLM: {result.text or '(no text)'}")

        if result.structured:
            print(f"\nLLM: {result.structured.summary}")
            print(f"Status: {result.structured.status}")
            print(
                f"Files touched: "
                f"{', '.join(result.structured.files_touched) or 'None'}"
            )
        else:
            print(f"\nLLM: {result.text or '(no text)'}")

        print()

if __name__=="__main__":
    chat()

