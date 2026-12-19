"""Outbound notifications (Slack webhook). Prints instead when no webhook is set."""
from __future__ import annotations

import json
import os
import urllib.request


def slack(text: str, blocks: list | None = None) -> bool:
    url = os.getenv("SLACK_WEBHOOK_URL")
    if not url:
        print(f"[slack:dry-run] {text}")
        return False
    payload = {"text": text}
    if blocks:
        payload["blocks"] = blocks
    req = urllib.request.Request(
        url, data=json.dumps(payload).encode(), headers={"Content-Type": "application/json"}
    )
    with urllib.request.urlopen(req, timeout=10) as resp:
        return resp.status == 200
