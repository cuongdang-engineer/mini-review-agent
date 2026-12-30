import os
import time

import requests

API_URL = "http://localhost:11434/v1/messages"
DEFAULT_MODEL = "gemma4:e4b"
MAX_TOKENS = 8000
TIMEOUT_SECONDS = 300
MAX_ATTEMPTS = 3


class LlmError(Exception):
    pass


def build_request_body(system, messages, tools):
    body = {
        "model": os.environ.get("MODEL", DEFAULT_MODEL),
        "max_tokens": MAX_TOKENS,
        "messages": messages,
    }
    if system:
        body["system"] = system
    if tools:
        body["tools"] = tools
    return body


def call_llm(system, messages, tools):
    body = build_request_body(system, messages, tools)

    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            response = requests.post(API_URL, json=body, timeout=TIMEOUT_SECONDS)
        except requests.ConnectionError:
            failure = f"cannot reach {API_URL}, is Ollama running?"
        except requests.Timeout:
            raise LlmError(f"no response after {TIMEOUT_SECONDS} seconds")
        else:
            if response.ok:
                return response.json()
            failure = f"HTTP {response.status_code}: {response.text}"
            if response.status_code < 500:
                raise LlmError(failure)

        if attempt < MAX_ATTEMPTS:
            time.sleep(2 ** (attempt - 1))

    raise LlmError(f"gave up after {MAX_ATTEMPTS} attempts, last failure: {failure}")
