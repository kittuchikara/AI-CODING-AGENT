from langchain_groq import ChatGroq
from dotenv import load_dotenv
import os
from dataclasses import dataclass

load_dotenv(override=True)


@dataclass
class Provider:
    name: str
    env_var: str
    is_free: bool
    base_url: str | None
    model: str


PROVIDERS = [
    Provider("Groq",       "GROQ_API_KEY",       True,  "https://api.groq.com/openai/v1", "openai/gpt-oss-120b")
]


def select_provider() -> Provider:
    for provider in PROVIDERS:
        if os.getenv(provider.env_var):
            return provider

    raise RuntimeError("No provider found")


def get_client_and_model() -> tuple[
    ChatGroq, Provider
]:
    provider = select_provider()
    api_key = os.getenv(provider.env_var)

    client = ChatGroq(
        model=provider.model,
        api_key=api_key,
        temperature=0,
        reasoning_effort="medium"
    )

    return client, provider