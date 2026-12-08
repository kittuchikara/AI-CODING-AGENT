import streamlit as st
from uuid import uuid4

from agent import build_agent
from memory import make_checkpointer, thread_config
from runtime import start_turn, resume_turn
from config.config import get_work_dir


st.set_page_config(
    page_title="AI Coding Agent",
    page_icon="🤖",
    layout="wide",
    initial_sidebar_state="expanded"
)


def initialize_session():

    if "chat_history" not in st.session_state:
        st.session_state.chat_history = []

    if "pending_interrupt" not in st.session_state:
        st.session_state.pending_interrupt = None

    if "enable_hitl" not in st.session_state:
        st.session_state.enable_hitl = True

    if "agent" not in st.session_state:

        checkpointer = make_checkpointer()

        st.session_state.agent = build_agent(
            checkpointer=checkpointer,
            enable_hitl=st.session_state.enable_hitl
        )

        st.session_state.config = thread_config(
            str(uuid4())
        )


def reset_chat():

    st.session_state.chat_history = []
    st.session_state.pending_interrupt = None

    st.session_state.pop("agent", None)
    st.session_state.pop("config", None)


def handle_result(result):

    if result.pending_interrupt is not None:

        st.session_state.pending_interrupt = (
            result.pending_interrupt
        )

        return

    st.session_state.pending_interrupt = None

    if result.structured is not None:

        summary = result.structured

        st.session_state.chat_history.append({
            "role": "assistant",
            "content": summary.summary,
            "status": summary.status,
            "files_touched": summary.files_touched
        })

    else:

        st.session_state.chat_history.append({
            "role": "assistant",
            "content": result.text or "No response received."
        })


def handle_error(error):

    st.session_state.chat_history.append({
        "role": "assistant",
        "content": f"Execution error: {error}",
        "status": "failed"
    })


def render_message(message):

    with st.chat_message(message["role"]):

        st.markdown(message["content"])

        status = message.get("status")

        if status == "ok":
            st.success("Task completed")

        elif status == "needs_input":
            st.warning("Additional input required")

        elif status == "failed":
            st.error("Task failed")

        files = message.get("files_touched", [])

        if files:

            with st.expander("Files touched"):

                for file in files:
                    st.code(file, language=None)


def render_approval():

    pending = st.session_state.pending_interrupt

    if pending is None:
        return

    requests = pending.get("action_requests", [])
    review_configs = pending.get("review_configs", [])

    if not requests:
        st.error("No approval actions found.")
        return

    with st.chat_message("assistant"):

        st.warning("Human approval required")

        with st.form("approval_form"):

            decisions = []

            for index, action in enumerate(requests):

                name = action.get("name", "?")
                args = action.get("args", {})
                description = action.get("description", "")

                st.markdown(f"#### {index + 1}. {name}")
                st.caption(description)

                for key, value in args.items():

                    st.markdown(f"**{key}**")

                    if key in {
                        "content",
                        "old_str",
                        "new_str",
                        "command"
                    }:
                        st.code(str(value))

                    else:
                        st.write(value)

                allowed = next(
                    (
                        config.get("allowed_decisions", [])
                        for config in review_configs
                        if config.get("action_name") == name
                    ),
                    []
                )

                options = [
                    decision
                    for decision in ["reject", "approve"]
                    if decision in allowed
                ]

                if not options:
                    st.error(
                        f"No supported approval options for {name}"
                    )
                    return

                choice = st.radio(
                    "Decision",
                    options=options,
                    format_func=str.capitalize,
                    key=f"decision_{index}",
                    horizontal=True
                )

                decision = {"type": choice}

                if choice == "reject":
                    decision["message"] = (
                        "The user rejected this operation."
                    )

                decisions.append(decision)

                st.divider()

            submitted = st.form_submit_button(
                "Submit decisions",
                use_container_width=True,
                type="primary"
            )

        if submitted:

            try:

                with st.spinner("Resuming agent..."):

                    result = resume_turn(
                        st.session_state.agent,
                        decisions,
                        st.session_state.config
                    )

                    handle_result(result)

            except Exception as error:

                handle_error(error)

                st.session_state.pending_interrupt = None

            st.rerun()


# Initialize session

initialize_session()


# Sidebar

with st.sidebar:

    st.title("🤖 Coding Agent")

    st.button(
        "＋ New Chat",
        use_container_width=True,
        on_click=reset_chat,
        disabled=(
            st.session_state.pending_interrupt is not None
        )
    )

    st.divider()

    st.subheader("Configuration")

    st.caption("Workspace")

    st.code(
        get_work_dir().name,
        language=None
    )

    st.caption("Human-in-the-loop")

    if st.session_state.enable_hitl:
        st.success("Enabled")
    else:
        st.warning("Disabled")

    st.caption("Conversation memory")

    st.success("Active")

    st.divider()

    st.caption("AI Coding Agent")
    st.caption("Powered by LangChain and Streamlit")


# Main chat interface

st.title("AI Coding Agent")

st.caption(
    "Generate code, manage files, debug programs "
    "and execute development tasks."
)


# Welcome screen

if not st.session_state.chat_history:

    st.markdown("## How can I help you today?")

    col1, col2 = st.columns(2)

    with col1:

        st.info(
            "💻 **Generate Code**\n\n"
            "Create programs and applications."
        )

        st.info(
            "🐛 **Debug Code**\n\n"
            "Find and fix programming errors."
        )

    with col2:

        st.info(
            "📁 **Manage Files**\n\n"
            "Read, create, edit and delete files."
        )

        st.info(
            "🚀 **Run Applications**\n\n"
            "Execute programs and development servers."
        )


# Render previous messages

for message in st.session_state.chat_history:
    render_message(message)


# Render pending human approval

render_approval()


# Chat input

user_text = st.chat_input(
    "Ask your coding agent...",
    disabled=(
        st.session_state.pending_interrupt is not None
    )
)


if user_text:

    st.session_state.chat_history.append({
        "role": "user",
        "content": user_text
    })

    with st.chat_message("user"):
        st.markdown(user_text)

    with st.chat_message("assistant"):

        try:

            with st.spinner("Agent is working..."):

                result = start_turn(
                    st.session_state.agent,
                    user_text,
                    st.session_state.config
                )

                handle_result(result)

        except Exception as error:

            handle_error(error)

    st.rerun()