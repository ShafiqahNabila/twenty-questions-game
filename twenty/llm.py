import json
import re
import time
from functools import lru_cache

from pydantic import BaseModel, ValidationError

from twenty import practice
from twenty.meter import meter
from twenty.settings import openai_settings


class BadReply(RuntimeError):
    pass


class HostUnavailable(RuntimeError):
    def __init__(self, message: str, reason: str):
        super().__init__(message)
        self.reason = reason


@lru_cache(maxsize=4)
def build_llm(api_key: str, model: str):
    from langchain_openai import ChatOpenAI
    return ChatOpenAI(model=model, api_key=api_key, max_retries=1, timeout=30)


def get_llm():
    options = openai_settings()
    return build_llm(options["api_key"], options["model"])


def text_of(message) -> str:
    content = message.content
    if isinstance(content, list):
        content = "".join(part.get("text", "") if isinstance(part, dict) else str(part) for part in content)
    return str(content).strip()


def explain(error: Exception) -> HostUnavailable:
    import openai
    if isinstance(error, openai.PermissionDeniedError) and "does not have access to model" in str(error):
        return HostUnavailable("This key's OpenAI project cannot use that model. Open Settings, Advanced, and choose a "
                               "model your project allows.", "key")
    if isinstance(error, (openai.AuthenticationError, openai.PermissionDeniedError)):
        return HostUnavailable("OpenAI rejected the API key. Open Settings and enter a working key.", "key")
    if isinstance(error, openai.RateLimitError) and ("insufficient_quota" in str(error) or "credit" in str(error)):
        return HostUnavailable("The OpenAI account for this key has no credit left. Add credit or use another key.", "key")
    if isinstance(error, openai.NotFoundError):
        return HostUnavailable("OpenAI does not know that model name. Check the model in Settings.", "key")
    if isinstance(error, openai.RateLimitError):
        return HostUnavailable("OpenAI is busy (rate limit). Wait a moment and try again.", "busy")
    if isinstance(error, (openai.APIConnectionError, openai.APITimeoutError)):
        return HostUnavailable("Could not reach OpenAI. Check your internet connection.", "network")
    return HostUnavailable(f"The AI host failed: {type(error).__name__}", "network")


def call_model(llm, system: str, user: str) -> str:
    import openai
    from langchain_core.messages import HumanMessage, SystemMessage
    started = time.perf_counter()
    try:
        message = llm.invoke([SystemMessage(system), HumanMessage(user)])
    except openai.OpenAIError as error:
        raise explain(error) from error
    usage = getattr(message, "usage_metadata", None) or {}
    meter.record(time.perf_counter() - started, int(usage.get("input_tokens", 0)), int(usage.get("output_tokens", 0)))
    return text_of(message)


def ask(system: str, user: str) -> str:
    options = openai_settings()
    if options["model"].lower() == "practice":
        return practice.reply(system, user)
    return call_model(build_llm(options["api_key"], options["model"]), system, user)


def test_key(api_key: str, model: str) -> None:
    from langchain_openai import ChatOpenAI
    llm = ChatOpenAI(model=model, api_key=api_key, max_retries=0, timeout=20)
    call_model(llm, "Reply with the single word OK.", "OK?")


def ask_json(system: str, user: str, shape: type[BaseModel], tries: int = 2):
    rule = "\nReply with only a JSON object with the fields: " + ", ".join(shape.model_fields) + "."
    for _ in range(tries):
        found = re.search(r"\{.*\}", ask(system + rule, user), re.DOTALL)
        try:
            return shape.model_validate(json.loads(found.group(0)))
        except (AttributeError, json.JSONDecodeError, ValidationError):
            continue
    raise BadReply(f"No valid {shape.__name__} in the model's answers")
