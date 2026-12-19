"""AI Lead Qualifier & Instant Responder.

Pipeline for every inbound lead (web form, ad, email):
  1. Spam filter
  2. Extract need, budget, timeline, decision-maker signals (BANT)
  3. Score 0-100 and tier it Hot / Warm / Cold
  4. Draft a personalised first reply in the business's voice
  5. Write the lead to the CRM sheet (CSV here; Google Sheets/HubSpot in n8n)
  6. Ping Slack instantly for Hot leads

Run:  python -m lead_qualifier.agent                 (demo data)
      python -m lead_qualifier.agent path/to/leads.json
"""
from __future__ import annotations

import csv
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

from common.llm import ask_json, live_mode
from common.notify import slack

HERE = Path(__file__).parent
OUT = HERE / "output"

BUSINESS = {
    "name": "Northwind AI Automation",
    "sender": "Shah",
    "services": "AI agents, chatbots, workflow automation (n8n/Make/Zapier), CRM and document automation",
    "booking_link": "https://cal.com/northwind/discovery",
}

SYSTEM = f"""You are the lead qualification agent for {BUSINESS['name']}, which sells {BUSINESS['services']}.
For the inbound lead, return JSON with exactly these keys:
  is_spam (bool), need (short string), budget (string or null), timeline (string or null),
  decision_maker (bool or null), score (0-100 int), tier ("Hot"|"Warm"|"Cold"|"Spam"),
  reasons (list of short strings), suggested_service (string),
  reply_subject (string), reply_body (string, under 120 words, warm, specific to their message,
  signed by {BUSINESS['sender']}, includes the booking link {BUSINESS['booking_link']} for Hot/Warm).
Scoring guide: clear pain +25, budget stated +25, timeline under 3 months +20,
business email/company +15, decision maker +15. Spam gets 0."""


# ---------------------------------------------------------------- demo mode
SPAM_WORDS = ("backlink", "click here", "seo deals", "crypto", "!!!", "guaranteed ranking")
PAIN_WORDS = ("drowning", "costing", "slow", "manual", "hours", "asap", "no-shows", "copying", "spend")
URGENT = ("asap", "this week", "before march", "urgent", "immediately", "quick win")


def _heuristic(lead: dict) -> dict:
    msg = lead["message"].lower()
    email = lead["email"].lower()
    if any(w in msg or w in email for w in SPAM_WORDS):
        return {
            "is_spam": True, "need": "Unsolicited promotion", "budget": None, "timeline": None,
            "decision_maker": None, "score": 0, "tier": "Spam", "reasons": ["Promotional content"],
            "suggested_service": "-", "reply_subject": "", "reply_body": "",
        }

    score, reasons = 0, []
    if any(w in msg for w in PAIN_WORDS):
        score += 25; reasons.append("Clear, costly pain point")
    budget = re.search(r"([$£€]\s?\d[\d,]*\s?k?(?:\s?-\s?[$£€]?\d[\d,]*\s?k?)?)", lead["message"], re.I)
    if budget:
        score += 25; reasons.append(f"Budget stated ({budget.group(1)})")
    timeline = next((u for u in URGENT if u in msg), None)
    if timeline:
        score += 20; reasons.append(f"Short timeline ('{timeline}')")
    elif "q1" in msg or "q2" in msg:
        score += 10; reasons.append("Timeline within 6 months")
        timeline = "Q2" if "q2" in msg else "Q1"
    free_mail = email.split("@")[-1] in ("gmail.com", "yahoo.com", "hotmail.com", "outlook.com")
    if lead.get("company") and not free_mail:
        score += 15; reasons.append("Business email and named company")
    decision = any(w in msg for w in ("we're", "our ", "we get", "happy to pay"))
    if decision:
        score += 15; reasons.append("Speaks for the business")
    if len(msg) < 60:
        reasons.append("Very little detail")

    tier = "Hot" if score >= 70 else "Warm" if score >= 40 else "Cold"
    service = (
        "Document/invoice extraction to accounting" if "invoice" in msg else
        "Speed-to-lead SMS qualifier" if "leads" in msg else
        "AI receptionist + booking automation" if "appointment" in msg or "book" in msg else
        "AI chatbot"
    )
    first = lead["name"].split()[0]
    need = lead["message"].split(".")[0][:110]
    if tier == "Cold":
        body = (
            f"Hi {first},\n\nThanks for reaching out! Chatbot projects usually start from a few hundred "
            f"dollars for a simple FAQ bot and go up with integrations. If you tell me a bit about your "
            f"business and what you'd like it to handle, I'll give you a straight estimate.\n\nBest,\n{BUSINESS['sender']}"
        )
    else:
        hook = {
            "AI receptionist + booking automation": "an AI receptionist that books, reschedules and sends reminders directly in your system is exactly what we build, and it typically cuts no-shows noticeably within the first month",
            "Document/invoice extraction to accounting": "we can have invoices read and pushed into Xero automatically, with a human check only on anything unusual - most teams get those hours back in the first week",
            "Speed-to-lead SMS qualifier": "an agent that texts every new lead within minutes, asks your qualifying questions and books straight into agents' calendars is one of our most popular builds",
        }.get(service, "this is a great fit for an AI agent")
        body = (
            f"Hi {first},\n\nThanks for the detail - {hook}.\n\nI'd suggest a 20-minute call to map your "
            f"current process and give you a fixed quote. Grab any slot here: {BUSINESS['booking_link']}\n\nBest,\n{BUSINESS['sender']}"
        )
    return {
        "is_spam": False, "need": need, "budget": budget.group(1) if budget else None,
        "timeline": timeline, "decision_maker": decision, "score": min(score, 100), "tier": tier,
        "reasons": reasons, "suggested_service": service,
        "reply_subject": f"Re: {service} for {lead.get('company') or 'your business'}",
        "reply_body": body,
    }


# ---------------------------------------------------------------- pipeline
def qualify(lead: dict) -> dict:
    user = json.dumps({k: lead.get(k) for k in ("name", "email", "company", "source", "message")})
    result = ask_json(SYSTEM, user, fallback=lambda: _heuristic(lead))
    return {**lead, **result, "qualified_at": datetime.now(timezone.utc).isoformat(timespec="seconds")}


def save_crm(rows: list[dict]) -> Path:
    OUT.mkdir(exist_ok=True)
    path = OUT / "crm_leads.csv"
    cols = ["id", "qualified_at", "name", "email", "company", "source", "tier", "score",
            "need", "budget", "timeline", "suggested_service", "reasons"]
    with path.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow({**r, "reasons": "; ".join(r["reasons"])})
    return path


def save_drafts(rows: list[dict]) -> Path:
    folder = OUT / "email_drafts"
    folder.mkdir(parents=True, exist_ok=True)
    for r in rows:
        if r["tier"] != "Spam":
            (folder / f"{r['id']}.txt").write_text(
                f"To: {r['email']}\nSubject: {r['reply_subject']}\n\n{r['reply_body']}\n"
            )
    return folder


def alert_hot(rows: list[dict]) -> None:
    for r in rows:
        if r["tier"] == "Hot":
            slack(f":fire: HOT lead ({r['score']}/100) - {r['name']}, {r['company']}: "
                  f"{r['suggested_service']}. Budget {r['budget'] or 'n/a'}, timeline {r['timeline'] or 'n/a'}.")


def run(path: Path) -> list[dict]:
    leads = json.loads(path.read_text())
    print(f"Mode: {'LIVE (Claude API)' if live_mode() else 'DEMO (rule-based fallback)'}\n")
    rows = [qualify(l) for l in leads]
    rows.sort(key=lambda r: r["score"], reverse=True)
    for r in rows:
        print(f"{r['tier']:>5} {r['score']:>3}/100  {r['name']:<20} -> {r['suggested_service']}")
    print()
    alert_hot(rows)
    print(f"\nCRM written:     {save_crm(rows)}")
    print(f"Drafts written:  {save_drafts(rows)}")
    return rows


if __name__ == "__main__":
    run(Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "sample_data" / "leads.json")
