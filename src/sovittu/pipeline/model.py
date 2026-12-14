"""Model providers: one call shape, JSON in and JSON out.

`--model` takes `anthropic:<model>` (your key, through the Anthropic SDK) or
`local:<model>` (any OpenAI-compatible server on your machine: Ollama, LM Studio,
llama.cpp). Only pseudonymized text is ever passed to `complete_json`.

The model finds and describes; it never produces a number shown in the report.
"""

from __future__ import annotations

import http.client
import json
import os
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Protocol

DEFAULT_ANTHROPIC = "claude-opus-5-5"
DEFAULT_LOCAL_URL = "http://localhost:11434/v1"

# USD per million tokens (input, output), for the dry-run estimate only.
PRICES = {
    "claude-opus-5-5": (4.00, 20.00),
    "claude-sonnet-5-5": (2.00, 10.00),
    "claude-haiku-5-5": (0.10, 0.50),
    "claude-fable-5-2": (8.00, 40.00),
}


class ModelError(Exception):
    def __init__(self, message: str, fatal: bool = False):
        super().__init__(message)
        self.fatal = fatal  # retrying other conversations won't help (bad key, no server)


class Model(Protocol):
    name: str

    def complete_json(self, system: str, user: str, schema: dict, max_tokens: int = 8000) -> dict: ...


@dataclass
class Usage:
    input_tokens: int = 0  # every input token read, cached or not
    output_tokens: int = 0
    calls: int = 0
    cache_read_tokens: int = 0  # of input_tokens: read from the prompt cache (a tenth of the price)
    cache_write_tokens: int = 0  # of input_tokens: written to it (a quarter more)


def cost(name: str, u: Usage) -> float | None:
    """US dollars for this usage at list price, cached tokens priced as cached; None for an unknown model."""
    price = PRICES.get(name.split(":")[-1])
    if price is None:
        return None
    plain = u.input_tokens - u.cache_read_tokens - u.cache_write_tokens
    inp = plain + 0.1 * u.cache_read_tokens + 1.25 * u.cache_write_tokens
    return (inp * price[0] + u.output_tokens * price[1]) / 1e6


def parse_spec(spec: str | None) -> tuple[str, str]:
    """`anthropic:claude-opus-5-5` → ("anthropic", "claude-opus-5-5"). No spec: the
    first provider with a key set, else an error that says how to set one."""
    if not spec:
        if os.environ.get("ANTHROPIC_API_KEY") or os.environ.get("ANTHROPIC_AUTH_TOKEN"):
            return "anthropic", DEFAULT_ANTHROPIC
        raise ModelError(
            "no model set: export ANTHROPIC_API_KEY, or pass --model local:<name> "
            "for a model on your machine (see `sovittu models`)"
        )
    provider, _, name = spec.partition(":")
    if provider not in ("anthropic", "local") or not name:
        raise ModelError(f"--model {spec!r}: use anthropic:<model> or local:<model> (see `sovittu models`)")
    return provider, name


def load(spec: str | None) -> Model:
    provider, name = parse_spec(spec)
    if provider == "anthropic":
        return AnthropicModel(name)
    return LocalModel(name, os.environ.get("SOVITTU_LOCAL_URL") or DEFAULT_LOCAL_URL)


def estimate_cost(spec: str | None, input_tokens: int, output_tokens: int) -> str | None:
    return estimate_costs([(spec, input_tokens, output_tokens)])


def estimate_costs(parts: list[tuple[str | None, int, int]]) -> str | None:
    """What (model, tokens in, tokens out) parts cost together, in words; None for a
    model with no known price."""
    usd, names = 0.0, []
    for spec, input_tokens, output_tokens in parts:
        try:
            provider, name = parse_spec(spec)
        except ModelError:
            provider, name = "anthropic", DEFAULT_ANTHROPIC
        if provider == "local":
            names.append(name + " (local, free)")
            continue
        price = PRICES.get(name)
        if not price:
            return None
        usd += input_tokens / 1e6 * price[0] + output_tokens / 1e6 * price[1]
        names.append(name)
    names = list(dict.fromkeys(names))
    if usd == 0 and all(n.endswith("(local, free)") for n in names):
        return "free (local model)"
    return f"about ${usd:,.2f} with {' and '.join(names)}"


class AnthropicModel:
    def __init__(self, name: str):
        try:
            import anthropic
        except ImportError as e:  # pragma: no cover - a dependency
            raise ModelError("the anthropic package is missing: pip install anthropic") from e
        self._anthropic = anthropic
        self.name = f"anthropic:{name}"
        self._model = name
        self._client = anthropic.Anthropic(max_retries=4)
        self.usage = Usage()

    def complete_json(self, system: str, user: str, schema: dict, max_tokens: int = 8000) -> dict:
        a = self._anthropic
        params = {
            "model": self._model,
            "max_tokens": max_tokens,
            # The instructions are the same for every call: cache them.
            "system": [{"type": "text", "text": system, "cache_control": {"type": "ephemeral"}}],
            "messages": [{"role": "user", "content": user}],
            "output_config": {"effort": "medium", "format": {"type": "json_schema", "schema": schema}},
        }
        try:
            if self._model in ("claude-opus-5-5", "claude-sonnet-5-5", "claude-fable-5-2"):
                # If a safety classifier declines, the API retries on a fallback model.
                r = self._client.beta.messages.create(
                    betas=["server-side-fallback-2026-07-01"], fallbacks="default", **params
                )
            else:
                r = self._client.messages.create(**params)
        except a.AuthenticationError as e:
            raise ModelError("the Anthropic API rejected the key: check ANTHROPIC_API_KEY", fatal=True) from e
        except a.NotFoundError as e:
            raise ModelError(f"unknown model {self._model!r}: see `sovittu models`", fatal=True) from e
        except a.RateLimitError as e:
            raise ModelError(
                "still rate limited after retries; run audit again later (finished units are cached)"
            ) from e
        except a.APIStatusError as e:
            raise ModelError(f"Anthropic API error {e.status_code}: {e.message}") from e
        except a.APIConnectionError as e:
            raise ModelError("can't reach the Anthropic API: check your connection", fatal=True) from e
        except TypeError as e:  # the SDK found no credentials at all
            raise ModelError(
                "no Anthropic credentials: export ANTHROPIC_API_KEY (or run `ant auth login`)", fatal=True
            ) from e
        self.usage.calls += 1
        read = getattr(r.usage, "cache_read_input_tokens", 0) or 0
        wrote = getattr(r.usage, "cache_creation_input_tokens", 0) or 0
        self.usage.input_tokens += (r.usage.input_tokens or 0) + read + wrote
        self.usage.cache_read_tokens += read
        self.usage.cache_write_tokens += wrote
        self.usage.output_tokens += r.usage.output_tokens or 0
        if r.stop_reason == "refusal":
            raise ModelError("the model declined this conversation")
        if r.stop_reason == "max_tokens":
            raise ModelError("the model's answer was cut off")
        text = next((b.text for b in r.content if b.type == "text"), "")
        return _parse(text)


class LocalModel:
    """Any OpenAI-compatible chat completions endpoint on your machine."""

    def __init__(self, name: str, url: str):
        self.name = f"local:{name}"
        self._model = name
        self._url = url.rstrip("/") + "/chat/completions"
        self._opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        self.usage = Usage()

    def complete_json(self, system: str, user: str, schema: dict, max_tokens: int = 8000) -> dict:
        body = {
            "model": self._model,
            "max_tokens": max_tokens,
            "temperature": 0,
            "messages": [
                {
                    "role": "system",
                    "content": system + "\n\nAnswer with JSON matching this schema:\n" + json.dumps(schema),
                },
                {"role": "user", "content": user},
            ],
            "response_format": {
                "type": "json_schema",
                "json_schema": {"name": "answer", "schema": schema, "strict": True},
            },
        }
        req = urllib.request.Request(
            self._url, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"}
        )
        try:
            # No proxy, ever: a proxy from the environment would see the text.
            with self._opener.open(req, timeout=600) as resp:
                data = json.loads(resp.read())
        except urllib.error.HTTPError as e:
            detail = e.read(300).decode("utf-8", "replace").strip()
            raise ModelError(
                f"the local model server answered HTTP {e.code}: {detail or e.reason}. "
                "Check the model name and that the server supports JSON schema output.",
                fatal=True,
            ) from e
        except urllib.error.URLError as e:
            raise ModelError(
                f"can't reach the local model at {self._url}: {e.reason}. "
                "Is the server running? Set SOVITTU_LOCAL_URL if it's elsewhere.",
                fatal=True,
            ) from e
        except (OSError, http.client.HTTPException) as e:  # dropped connections, timeouts
            raise ModelError(f"the local model connection failed: {e}") from e
        except json.JSONDecodeError as e:
            raise ModelError(f"the local model's reply wasn't readable: {e}") from e
        if not isinstance(data, dict):
            raise ModelError("the local model's reply wasn't a JSON object")
        self.usage.calls += 1
        u = data.get("usage") if isinstance(data.get("usage"), dict) else {}
        self.usage.input_tokens += u.get("prompt_tokens") or 0
        self.usage.output_tokens += u.get("completion_tokens") or 0
        try:
            text = data["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError):
            text = None
        if not isinstance(text, str) or not text.strip():
            raise ModelError("the local model's reply had no answer")
        return _parse(text)


def _parse(text: str) -> dict:
    text = text.strip()
    if text.startswith("```"):  # some local models wrap JSON in a fence
        text = text.strip("`").removeprefix("json").strip()
    try:
        out = json.loads(text)
    except json.JSONDecodeError as e:
        raise ModelError("the model's answer wasn't valid JSON") from e
    if not isinstance(out, dict):
        raise ModelError("the model's answer wasn't a JSON object")
    return out


MODELS_HELP = f"""Supported models

  anthropic:<model>   Claude, with your key in ANTHROPIC_API_KEY (or `ant auth login`).
                      Default when a key is set: anthropic:{DEFAULT_ANTHROPIC}.
                      Also: anthropic:claude-sonnet-5-5, anthropic:claude-haiku-5-5.
                      Pseudonymized text goes to Anthropic under your account and terms.
                      Check your organization's data retention; zero data retention
                      can be arranged with Anthropic for API traffic.

  local:<model>       A model served on your machine by Ollama, LM Studio, llama.cpp
                      or any OpenAI-compatible server. Nothing leaves your machine.
                      Endpoint: SOVITTU_LOCAL_URL (default {DEFAULT_LOCAL_URL}).
                      Example: ollama pull qwen3:32b, then --model local:qwen3:32b
                      (qwen3:8b on a 16 GB machine). With Ollama, start it with
                      OLLAMA_CONTEXT_LENGTH=32768: it shortens longer prompts silently.

Local models read fewer conversations per call, so they take longer. On the
benchmark in bench/, qwen3:32b finds nearly everything Claude does and qwen3:8b
about nine in ten; both report a little more that isn't a decision, and show a few
fewer reopenings; review catches false alarms, not what was missed.
"""
