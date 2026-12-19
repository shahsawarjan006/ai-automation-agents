"""Thin wrapper around the Claude API with a deterministic demo fallback.

Every agent in this repo calls `ask_json()` or `chat_with_tools()`.
If ANTHROPIC_API_KEY is set, the real model is used. If it isn't, the
agent's own rule-based fallback runs instead, so anyone can clone the repo
and see the full pipeline work end to end without an API key.
"""
from __future__ import annotations

import json
import os
import re
from typing import Any, Callable

MODEL = os.getenv("AGENT_MODEL", "claude-sonnet-5-5")


def live_mode() -> bool:
    return bool(os.getenv("ANTHROPIC_API_KEY"))


def _client():
    import anthropic  # imported lazily so demo mode needs no install

    return anthropic.Anthropic()


def _extract_json(text: str) -> Any:
    """Pull the first JSON object or array out of a model reply."""
    match = re.search(r"(\{.*\}|\[.*\])", text, re.S)
    if not match:
        raise ValueError(f"No JSON found in model output: {text[:200]}")
    return json.loads(match.group(1))


def ask_json(system: str, user: str, fallback: Callable[[], Any], max_tokens: int = 1500) -> Any:
    """Ask the model for a JSON answer; use `fallback()` in demo mode or on failure."""
    if not live_mode():
        return fallback()
    try:
        msg = _client().messages.create(
            model=MODEL,
            max_tokens=max_tokens,
            system=system + "\n\nReply with valid JSON only. No prose, no code fences.",
            messages=[{"role": "user", "content": user}],
        )
        text = "".join(b.text for b in msg.content if b.type == "text")
        return _extract_json(text)
    except Exception as exc:  # keep the pipeline alive; log and fall back
        print(f"[llm] live call failed ({exc}); using demo fallback")
        return fallback()


def chat_with_tools(
    system: str,
    messages: list[dict],
    tools: list[dict],
    run_tool: Callable[[str, dict], Any],
    max_rounds: int = 5,
) -> tuple[str, list[dict]]:
    """Run a tool-use loop with Claude. Returns (final_text, tool_calls_made)."""
    client = _client()
    calls: list[dict] = []
    convo = list(messages)
    for _ in range(max_rounds):
        msg = client.messages.create(
            model=MODEL, max_tokens=1024, system=system, tools=tools, messages=convo
        )
        if msg.stop_reason != "tool_use":
            return "".join(b.text for b in msg.content if b.type == "text"), calls
        convo.append({"role": "assistant", "content": msg.content})
        results = []
        for block in msg.content:
            if block.type == "tool_use":
                output = run_tool(block.name, block.input)
                calls.append({"tool": block.name, "input": block.input, "output": output})
                results.append(
                    {"type": "tool_result", "tool_use_id": block.id, "content": json.dumps(output)}
                )
        convo.append({"role": "user", "content": results})
    return "Sorry, I couldn't finish that request. A teammate will follow up.", calls
