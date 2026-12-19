"""AI Customer Support & Booking Agent (RAG + tool use).

What it does on a business website / WhatsApp / Messenger:
  * Answers questions ONLY from the business's own knowledge base (no made-up prices)
  * Checks availability and books appointments through tools (calendar API in production)
  * Quotes deep cleans by size, checks if a postcode is covered
  * Hands off to a human (Slack alert + ticket) when it can't help or the customer is upset

Retrieval is a small dependency-free TF-IDF index so the demo runs anywhere;
swap in pgvector / Pinecone for large knowledge bases.

Run:  python -m support_agent.agent          (interactive chat in the terminal)
      uvicorn support_agent.server:app       (web chat widget on http://localhost:8000)
"""
from __future__ import annotations

import json
import math
import re
from collections import Counter
from datetime import date, datetime, timedelta
from pathlib import Path

from common.llm import chat_with_tools, live_mode
from common.notify import slack

HERE = Path(__file__).parent
BOOKINGS = HERE / "output" / "bookings.json"
TICKETS = HERE / "output" / "tickets.json"

# ---------------------------------------------------------------- retrieval
STOP = set("a an the and or of to for in on is are do does we you your our i it be can with at by from my me".split())


def _tok(text: str) -> list[str]:
    return [w for w in re.findall(r"[a-z0-9£]+", text.lower()) if w not in STOP]


class KnowledgeBase:
    def __init__(self, folder: Path):
        self.chunks: list[dict] = []
        for f in sorted(folder.glob("*.md")):
            for section in re.split(r"\n(?=## )", f.read_text()):
                if not section.startswith("## "):
                    continue  # skip the document title block
                title = section.splitlines()[0].lstrip("# ").strip()
                self.chunks.append({"title": title, "text": section.strip()})
        self.docs = [Counter(_tok(c["text"])) for c in self.chunks]
        df = Counter(w for d in self.docs for w in d)
        self.idf = {w: math.log(len(self.docs) / n) + 1 for w, n in df.items()}

    def search(self, query: str, k: int = 3) -> list[dict]:
        q = _tok(query)
        scored = []
        for chunk, doc in zip(self.chunks, self.docs):
            s = sum(doc[w] * self.idf.get(w, 0) for w in q) / (1 + math.log(1 + sum(doc.values())))
            s += sum(2 for w in q if w in chunk["title"].lower())
            scored.append((s, chunk))
        scored.sort(key=lambda x: x[0], reverse=True)
        return [c for s, c in scored[:k] if s > 0]


KB = KnowledgeBase(HERE / "knowledge_base")

# ---------------------------------------------------------------- tools
COVERED = [(1, 36), (60, 66), (40, 45)]
DEEP_PRICES = {1: 150, 2: 220, 3: 290}
SLOTS = ["09:00", "11:30", "14:00", "16:30"]
BANK_HOLIDAYS = {"2026-12-25", "2026-12-28", "2027-01-01", "2027-03-26", "2027-03-29", "2027-05-03"}


def _load(path: Path) -> list:
    return json.loads(path.read_text()) if path.exists() else []


def _save(path: Path, data: list) -> None:
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(data, indent=2))


def search_knowledge_base(query: str) -> dict:
    return {"results": [{"section": c["title"], "text": c["text"]} for c in KB.search(query)]}


def check_postcode(postcode: str) -> dict:
    m = re.match(r"\s*S(\d{1,2})", postcode.upper())
    ok = bool(m) and any(lo <= int(m.group(1)) <= hi for lo, hi in COVERED)
    return {"postcode": postcode.upper(), "covered": ok}


def quote_deep_clean(bedrooms: int, oven: bool = False) -> dict:
    base = DEEP_PRICES.get(bedrooms, 290 + 60 * (bedrooms - 3))
    return {"bedrooms": bedrooms, "deep_clean": base, "oven_addon": 65 if oven else 0,
            "total_from": base + (65 if oven else 0), "currency": "GBP"}


def check_availability(day: str) -> dict:
    d = date.fromisoformat(day)
    if d.weekday() == 6:
        return {"date": day, "available": [], "note": "We don't clean on Sundays."}
    if day in BANK_HOLIDAYS:
        return {"date": day, "available": [], "note": "That's a bank holiday, so we're closed."}
    if d < date.today() + timedelta(days=1):
        return {"date": day, "available": [], "note": "Bookings need 24 hours notice."}
    taken = {b["time"] for b in _load(BOOKINGS) if b["date"] == day}
    return {"date": day, "available": [s for s in SLOTS if s not in taken]}


def book_appointment(name: str, phone: str, postcode: str, service: str, day: str, time: str) -> dict:
    if not check_postcode(postcode)["covered"]:
        return {"ok": False, "error": "Postcode not in our area"}
    if time not in check_availability(day)["available"]:
        return {"ok": False, "error": "Slot no longer available"}
    bookings = _load(BOOKINGS)
    ref = f"SC-{len(bookings) + 1042}"
    bookings.append({"ref": ref, "name": name, "phone": phone, "postcode": postcode.upper(),
                     "service": service, "date": day, "time": time,
                     "created": datetime.now().isoformat(timespec="seconds")})
    _save(BOOKINGS, bookings)
    slack(f":broom: New booking {ref}: {service} for {name} on {day} at {time} ({postcode.upper()})")
    return {"ok": True, "reference": ref, "date": day, "time": time, "service": service}


def escalate_to_human(reason: str, summary: str, contact: str = "") -> dict:
    tickets = _load(TICKETS)
    ref = f"T-{len(tickets) + 301}"
    tickets.append({"ref": ref, "reason": reason, "summary": summary, "contact": contact,
                    "created": datetime.now().isoformat(timespec="seconds")})
    _save(TICKETS, tickets)
    slack(f":rotating_light: Support handoff {ref} ({reason}): {summary} {contact}")
    return {"ok": True, "ticket": ref, "eta": "A team member will reply within 1 working hour."}


TOOL_FUNCS = {f.__name__: f for f in (search_knowledge_base, check_postcode, quote_deep_clean,
                                       check_availability, book_appointment, escalate_to_human)}

TOOLS = [
    {"name": "search_knowledge_base", "description": "Search SparkleClean's policies, prices and FAQs. Always use before answering factual questions.",
     "input_schema": {"type": "object", "properties": {"query": {"type": "string"}}, "required": ["query"]}},
    {"name": "check_postcode", "description": "Check whether a UK postcode is in the service area.",
     "input_schema": {"type": "object", "properties": {"postcode": {"type": "string"}}, "required": ["postcode"]}},
    {"name": "quote_deep_clean", "description": "Price a deep clean by number of bedrooms.",
     "input_schema": {"type": "object", "properties": {"bedrooms": {"type": "integer"}, "oven": {"type": "boolean"}}, "required": ["bedrooms"]}},
    {"name": "check_availability", "description": "List free time slots on a date (YYYY-MM-DD).",
     "input_schema": {"type": "object", "properties": {"day": {"type": "string"}}, "required": ["day"]}},
    {"name": "book_appointment", "description": "Book a clean. Only call after the customer confirmed every detail.",
     "input_schema": {"type": "object", "properties": {k: {"type": "string"} for k in ("name", "phone", "postcode", "service", "day", "time")},
                      "required": ["name", "phone", "postcode", "service", "day", "time"]}},
    {"name": "escalate_to_human", "description": "Hand the conversation to a human for complaints, refunds, angry customers or anything not in the knowledge base.",
     "input_schema": {"type": "object", "properties": {"reason": {"type": "string"}, "summary": {"type": "string"}, "contact": {"type": "string"}}, "required": ["reason", "summary"]}},
]

SYSTEM = f"""You are Sparky, the friendly assistant for SparkleClean Home Services. Today is {date.today():%A %d %B %Y}.
Rules: answer only from search_knowledge_base results; never guess prices or policies.
Keep replies short (under 80 words). To book, collect name, phone, postcode, service, date and time,
confirm them back, then call book_appointment. Escalate complaints, refunds, damage or upset customers."""


def run_tool(name: str, args: dict):
    return TOOL_FUNCS[name](**args)


# ---------------------------------------------------------------- demo brain
class DemoBrain:
    """Rule-based stand-in for the LLM so the widget works without an API key."""

    def __init__(self):
        self.form: dict = {}
        self.booking = False

    def _next_date(self, text: str) -> str | None:
        t = text.lower()
        days = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
        if m := re.search(r"\d{4}-\d{2}-\d{2}", t):
            return m.group(0)
        if "tomorrow" in t:
            return (date.today() + timedelta(days=1)).isoformat()
        for i, d in enumerate(days):
            if d in t:
                ahead = (i - date.today().weekday()) % 7 or 7
                return (date.today() + timedelta(days=ahead)).isoformat()
        return None

    def reply(self, text: str) -> tuple[str, list[dict]]:
        t = text.lower()
        calls: list[dict] = []

        def call(tool_name, **kw):
            out = run_tool(tool_name, kw)
            calls.append({"tool": tool_name, "input": kw, "output": out})
            return out

        if any(w in t for w in ("complain", "refund", "damaged", "broke", "angry", "terrible", "manager", "awful")):
            r = call("escalate_to_human", reason="complaint", summary=text[:200])
            return f"I'm really sorry about that. I've passed this straight to our team (ticket {r['ticket']}). {r['eta']}", calls

        pc = re.search(r"\bS\d{1,2}\s?\d?[A-Z]{0,2}\b", text.upper())
        if pc:
            self.form["postcode"] = pc.group(0)
        if m := re.search(r"(\+?\d[\d\s]{8,}\d)", text):
            self.form["phone"] = m.group(1)
        if m := re.search(r"(?:my name is|i'm|i am|name:)\s+([A-Z][a-z]+(?:\s[A-Z][a-z]+)?)", text, re.I):
            self.form["name"] = m.group(1).title()
        if d := self._next_date(text):
            self.form["day"] = d
        if m := re.search(r"\b(\d{1,2}[:.]\d{2})\b", t):
            self.form["time"] = m.group(1).replace(".", ":").zfill(5)
        for svc in ("deep clean", "end of tenancy", "standard clean", "oven", "carpet"):
            if svc in t:
                self.form["service"] = svc.capitalize()

        if "book" in t or self.booking:
            self.booking = True
            if pc and not call("check_postcode", postcode=self.form["postcode"])["covered"]:
                self.booking = False
                return f"Sorry, {self.form['postcode']} is outside our area (we cover Sheffield, Rotherham and Chesterfield).", calls
            if "day" in self.form and "time" not in self.form:
                av = call("check_availability", day=self.form["day"])
                if not av["available"]:
                    return f"No slots on {self.form['day']}. {av.get('note', '')} Could you try another day?", calls
                return f"On {datetime.fromisoformat(self.form['day']):%A %d %b} I have {', '.join(av['available'])}. Which suits you?", calls
            missing = [k for k in ("service", "day", "time", "name", "phone", "postcode") if k not in self.form]
            if missing:
                labels = {"service": "which service", "day": "which day", "time": "what time", "name": "your name",
                          "phone": "a phone number", "postcode": "your postcode"}
                return "Happy to book that! Could you tell me " + ", ".join(labels[m] for m in missing[:3]) + "?", calls
            r = call("book_appointment", **self.form)
            self.booking = False
            if r["ok"]:
                f = dict(self.form); self.form = {}
                return (f"You're booked! ✅ {f['service']} on {datetime.fromisoformat(f['day']):%A %d %b} at {f['time']}. "
                        f"Reference {r['reference']}. We'll text {f['phone']} the day before."), calls
            return f"Hmm, {r['error'].lower()}. Shall we pick another slot?", calls

        if m := re.search(r"(\d)\s*(?:bed|bedroom)", t):
            q = call("quote_deep_clean", bedrooms=int(m.group(1)), oven="oven" in t)
            extra = f" plus £{q['oven_addon']} for the oven" if q["oven_addon"] else ""
            return f"A deep clean for a {q['bedrooms']}-bedroom home is from £{q['deep_clean']}{extra}. Want me to book one?", calls

        if pc:
            r = call("check_postcode", postcode=self.form["postcode"])
            return (f"Good news, we cover {r['postcode']}! Would you like a quote or to book?" if r["covered"]
                    else f"Sorry, {r['postcode']} is outside our area. We cover Sheffield, Rotherham and Chesterfield."), calls

        hits = call("search_knowledge_base", query=text)["results"]
        if not hits:
            if len(t.split()) <= 3 and any(g in t for g in ("hi", "hello", "hey")):
                return "Hi! I'm Sparky 👋 I can answer questions about our cleans, give quotes, or book you in. What do you need?", calls
            r = call("escalate_to_human", reason="unknown question", summary=text[:200])
            return f"Good question - I don't want to guess, so I've asked the team (ticket {r['ticket']}). {r['eta']}", calls
        top = hits[0]
        body = " ".join(top["text"].splitlines()[1:]).strip()
        sents = re.split(r"(?<=\.)\s+", body)
        qwords = set(_tok(text)) - {"clean", "cleans", "cleaning", "cleaner", "cleaners", "how", "what", "much", "need"}
        if not any(qwords & set(_tok(s)) for s in sents):
            r = call("escalate_to_human", reason="not in knowledge base", summary=text[:200])
            return f"Good question - I don't want to guess, so I've asked the team (ticket {r['ticket']}). {r['eta']}", calls
        best = sorted(sents, key=lambda s: -len(qwords & set(_tok(s))))[:2]
        best = [s for s in sents if s in best]  # keep original order
        return " ".join(best) + f"  (from: {top['section']})", calls


# ---------------------------------------------------------------- session
class Session:
    def __init__(self):
        self.history: list[dict] = []
        self.demo = DemoBrain()

    def send(self, text: str) -> dict:
        if live_mode():
            self.history.append({"role": "user", "content": text})
            reply, calls = chat_with_tools(SYSTEM, self.history, TOOLS, run_tool)
            self.history.append({"role": "assistant", "content": reply})
        else:
            reply, calls = self.demo.reply(text)
        return {"reply": reply, "tool_calls": calls}


if __name__ == "__main__":
    print(f"Sparky ({'LIVE' if live_mode() else 'DEMO'} mode). Type 'quit' to exit.\n")
    s = Session()
    while (msg := input("You: ").strip()).lower() not in ("quit", "exit"):
        out = s.send(msg)
        for c in out["tool_calls"]:
            print(f"   ⚙ {c['tool']}({json.dumps(c['input'])})")
        print(f"Sparky: {out['reply']}\n")
