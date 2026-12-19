"""Small Groq client. Never relay error bodies or credentials to the UI or logs."""
import http.client
import json
import os
from contextlib import contextmanager

MODELS = ("openai/gpt-oss-20b", "openai/gpt-oss-120b")


class GroqError(ValueError):
    pass


@contextmanager
def request(model, key, body=None):
    if model not in MODELS:
        raise GroqError("Choose a supported Groq model.")
    key = (key or os.getenv("GROQ_API_KEY", "")).strip()
    if not key or not key.isascii() or not key.isprintable() or " " in key:
        raise GroqError("Enter a valid Groq key.")
    connection = http.client.HTTPSConnection("api.groq.com", timeout=60)
    try:
        headers = {"Authorization": "Bearer " + key, "User-Agent": "LocalMind/2.0"}
        if body is None:
            connection.request("GET", "/openai/v1/models", headers=headers)
        else:
            headers["Content-Type"] = "application/json"
            connection.request("POST", "/openai/v1/chat/completions", json.dumps(body), headers)
        response = connection.getresponse()
        if response.status != 200:
            raise GroqError({
                401: "Groq rejected the key.",
                403: "Groq denied access.",
                429: "Groq rate limit reached.",
                413: "The prompt exceeds the Groq limit.",
            }.get(response.status, f"Groq returned HTTP {response.status}."))
        yield response
    except GroqError:
        raise
    except (OSError, http.client.HTTPException, ValueError, KeyError, TypeError, AttributeError):
        raise GroqError("Groq connection or response failed.") from None
    finally:
        connection.close()


def check(model, key):
    with request(model, key) as response:
        if not any(item["id"] == model for item in json.load(response)["data"]):
            raise GroqError("This model is unavailable for your key.")


def generate(model, key, system, prompt, notify=None):
    body = dict(model=model, stream=True, max_completion_tokens=2048,
                reasoning_effort="low", include_reasoning=False,
                messages=[dict(role="system", content=system), dict(role="user", content=prompt)])
    parts, usage, finish = [], {}, None
    with request(model, key, body) as response:
        for line in response:
            if not line.startswith(b"data:"):
                continue
            data = line[5:].strip()
            if data == b"[DONE]":
                if finish == "stop" and parts:
                    return "".join(parts), usage
                break
            event = json.loads(data)
            if "error" in event:
                raise GroqError("Groq generation failed.")
            counts = event.get("usage") or (event.get("x_groq") or {}).get("usage")
            if counts:
                usage = {k: counts[k] for k in ("prompt_tokens", "completion_tokens", "total_tokens")
                         if isinstance(counts.get(k), int)}
            for choice in event.get("choices", []):
                finish = choice.get("finish_reason") or finish
                piece = choice["delta"].get("content")
                if piece:
                    parts.append(piece)
                    if notify:
                        notify({"token": piece})
    raise GroqError("Groq returned an incomplete answer.")
