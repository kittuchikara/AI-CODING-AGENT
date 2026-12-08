from langchain.agents.middleware import (
    ModelCallLimitMiddleware,
    ModelRetryMiddleware,
)
from config.config import MAX_MODEL_CALLS_PER_RUN, hitl_enabled
from middlewares import AuditMiddleware, ProtectionMiddleware, build_hitl_middleware
from models import get_client_and_model
from langchain.agents import create_agent
from prompts import build_system_prompt
from schemas import TurnSummary
from tools import ALL_TOOLS
from langgraph.checkpoint.memory import InMemorySaver
from memory import make_checkpointer


def should_retry(error: Exception) -> bool:
    status_code = getattr(error, "status_code", None)
    message = str(error).lower()

    retry = status_code == 400 and any(
        code in message
        for code in (
            "tool_use_failed",
            "output_parse_failed",
            "failed to parse tool call",
            "tool choice is required",
        )
    )

    if retry:
        print("[ModelRetry] Retrying failed model call...")

    return retry


def build_middleware(enable_hitl: bool) -> list:
    """
    Harness layers, outermost first.

    1. Model-call cap
    2. Model retry
    3. Audit log
    4. Payload guarding
    5. HITL on destructive operations
    """

    layers: list = [
        ModelCallLimitMiddleware(
            run_limit=MAX_MODEL_CALLS_PER_RUN,
            exit_behavior="end"
        ),
        ModelRetryMiddleware(
            max_retries=2,
            retry_on=should_retry,
            backoff_factor=2.0,
            initial_delay=1.0,
            max_delay=10.0,
            jitter=True,
            on_failure="error"
        ),
        AuditMiddleware(),
        ProtectionMiddleware()
    ]

    if enable_hitl:
        layers.append(build_hitl_middleware())

    return layers


def build_agent(
        *,
        checkpointer: InMemorySaver | None = None,
        enable_hitl: bool | None = None,
        extra_guidance: str = "",
):
    model, _provider = get_client_and_model()

    use_hitl = hitl_enabled() if enable_hitl is None else enable_hitl

    middleware = build_middleware(enable_hitl=use_hitl)

    return create_agent(
        model=model,
        tools=ALL_TOOLS,
        system_prompt=build_system_prompt(
            extra_guidance=extra_guidance
        ),
        middleware=middleware,
        name="Coding-Agent",
        checkpointer=checkpointer or make_checkpointer(),
        debug=False
    )


def build_summary_model():
    """
    Create a separate model for structured output.
    No execution tools are attached to this model.
    """

    model, _provider = get_client_and_model()

    return model.with_structured_output(
        TurnSummary,
        method="json_schema"
    )