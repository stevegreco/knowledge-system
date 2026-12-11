"""One call to Claude that replies in a fixed shape, with errors fit to show a person.

Every call goes through here and is recorded (see usage.py), including the ones that fail.
"""

import time
from typing import Any

import anthropic
from pydantic import BaseModel, ValidationError

from knowledge import usage


class ServiceError(Exception):
    """Claude or Voyage could not be reached or gave no usable reply. The message is fit to show a person."""


def ask_claude(
    purpose: str,
    model: str,
    effort: str,
    system: str,
    prompt: str,
    shape: type[BaseModel],
    client: anthropic.Anthropic | None = None,
) -> tuple[Any, Any]:
    """The reply as a `shape`, and the token usage."""
    started = time.perf_counter()
    elapsed = lambda: (time.perf_counter() - started) * 1000
    try:
        # Not messages.parse(): when a reply is cut off, it raises before we can see what the call used.
        response = (client or anthropic.Anthropic()).messages.create(
            model=model,
            max_tokens=16000,
            system=system,
            messages=[{"role": "user", "content": prompt}],
            output_config={
                "effort": effort,
                "format": {"type": "json_schema", "schema": anthropic.transform_schema(shape)},
            },
        )
    except (anthropic.APIError, TypeError) as error:
        usage.record(purpose, model, effort, elapsed(), error=type(error).__name__)
        if isinstance(error, anthropic.AuthenticationError):
            raise ServiceError("The Claude API rejected the credentials. Check ANTHROPIC_API_KEY in .env.") from error
        if isinstance(error, anthropic.APIStatusError):
            raise ServiceError(f"The Claude API returned an error ({error.status_code}): {error.message}") from error
        if isinstance(error, anthropic.APIConnectionError):
            raise ServiceError("The Claude API could not be reached.") from error
        if isinstance(error, TypeError) and "authentication" in str(error):
            raise ServiceError("No Claude API credentials found. Add ANTHROPIC_API_KEY to .env.") from error
        raise

    usage.record(purpose, model, effort, elapsed(), response)
    if response.stop_reason != "end_turn":  # cut off, or stopped by a safety filter
        raise ServiceError(f"Claude gave no complete answer (stop reason: {response.stop_reason}).")
    try:
        reply = shape.model_validate_json("".join(block.text for block in response.content if block.type == "text"))
    except ValidationError as error:
        raise ServiceError("Claude's reply did not have the expected shape.") from error
    return reply, response.usage
