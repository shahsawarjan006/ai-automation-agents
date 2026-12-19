"""AI Content Repurposing Agent: news/RSS -> ready-to-approve social posts.

Pipeline:
  1. Pull new items from RSS feeds (or a JSON file), skipping anything already processed
  2. Summarise each article and pick the angle that matters to the target audience
  3. Write platform-native drafts: LinkedIn post, X thread, Facebook post, 30-sec reel script
  4. Put everything into an approval queue (CSV here; Google Sheets/Airtable in n8n)
  5. Approved rows get scheduled by the n8n workflow (Buffer / Meta / LinkedIn APIs)

Run:  python -m content_repurposer.agent                       (sample articles)
      python -m content_repurposer.agent --rss https://feed.url  (live feed)
"""
from __future__ import annotations

import argparse
import csv
import json
import re
from pathlib import Path

from common.llm import ask_json, live_mode

HERE = Path(__file__).parent
OUT = HERE / "output"
SEEN = OUT / "seen.json"

BRAND = {
    "name": "Northwind AI Automation",
    "audience": "owners of small service businesses (clinics, agencies, trades, real estate)",
    "voice": "practical, friendly, no hype, plain English",
    "cta": "DM 'AUDIT' for a free 15-minute automation audit",
}

SYSTEM = f"""You are the social media content agent for {BRAND['name']}.
Audience: {BRAND['audience']}. Voice: {BRAND['voice']}.
Given a news article, return JSON with keys:
  summary (2 sentences), angle (why this matters to the audience, 1 sentence),
  linkedin (120-180 words, hook first line, short paragraphs, ends with CTA: {BRAND['cta']}, 3 hashtags),
  x_thread (list of 3-5 tweets, each under 270 chars, first tweet is the hook),
  facebook (60-90 words, conversational, ends with a question),
  reel_script (30 seconds: list of objects with keys time, visual, voiceover),
  image_prompt (one line for an AI image generator).
Never invent statistics that are not in the article."""


# ---------------------------------------------------------------- demo mode
def _sentences(text: str) -> list[str]:
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+", text) if s.strip()]


def _heuristic(article: dict) -> dict:
    s = _sentences(article["text"])
    key, problem, proof = s[0], s[1] if len(s) > 1 else "", s[2] if len(s) > 2 else ""
    problem = re.sub(r"^(Yet|But|However|And),?\s+(\w)", lambda m: m.group(2).upper(), problem)
    topic = article["title"].rstrip(".")
    angle = "If you run a service business, this is time and revenue you can win back with simple automation."
    linkedin = (
        f"{topic}.\n\n"
        f"{key}\n\n"
        f"The catch? {problem}\n\n"
        f"{proof}\n\n"
        "You don't need a big tech team to fix this. Start with one workflow, measure it for 30 days, then expand.\n\n"
        f"{BRAND['cta']}.\n\n#Automation #SmallBusiness #AI"
    )
    thread = [
        f"{topic}. Here's what that means if you run a small business 🧵",
        key[:268],
        f"The problem: {problem}"[:268],
        f"What works: {proof}"[:268],
        f"Start small: automate one workflow, measure it, expand. {BRAND['cta']}"[:268],
    ]
    facebook = (
        f"Quick one for business owners 👇\n\n{key} {problem}\n\n"
        "Automation doesn't have to be complicated - often it's one small workflow that makes the difference. "
        "What's the most repetitive task in your week?"
    )
    reel = [
        {"time": "0-3s", "visual": "Bold text on screen with the headline", "voiceover": f"{topic}."},
        {"time": "3-12s", "visual": "B-roll: busy owner on the phone, laptop full of tabs", "voiceover": problem},
        {"time": "12-24s", "visual": "Screen recording of an automation running", "voiceover": proof},
        {"time": "24-30s", "visual": "Logo + CTA text", "voiceover": "Want the same? DM AUDIT and we'll show you where to start."},
    ]
    return {
        "summary": f"{key} {problem}",
        "angle": angle,
        "linkedin": linkedin,
        "x_thread": thread,
        "facebook": facebook,
        "reel_script": reel,
        "image_prompt": f"Clean flat illustration, small business owner relaxing while a friendly robot handles '{topic.lower()}', teal and navy palette",
    }


# ---------------------------------------------------------------- pipeline
def load_articles(rss: list[str] | None) -> list[dict]:
    if not rss:
        return json.loads((HERE / "sample_data" / "articles.json").read_text())
    import feedparser

    items = []
    for url in rss:
        feed = feedparser.parse(url)
        for e in feed.entries[:5]:
            text = re.sub("<[^>]+>", " ", e.get("summary", ""))
            items.append({
                "id": e.get("id") or e.get("link"), "source": feed.feed.get("title", url),
                "title": e.get("title", ""), "link": e.get("link", ""),
                "published": e.get("published", ""), "text": text,
            })
    return items


def run(rss: list[str] | None = None, force: bool = False) -> list[dict]:
    OUT.mkdir(exist_ok=True)
    seen = set(json.loads(SEEN.read_text())) if SEEN.exists() and not force else set()
    articles = [a for a in load_articles(rss) if a["id"] not in seen]
    print(f"Mode: {'LIVE (Claude API)' if live_mode() else 'DEMO (rule-based fallback)'}")
    print(f"{len(articles)} new article(s) to repurpose\n")

    rows = []
    for a in articles:
        user = f"Title: {a['title']}\nSource: {a['source']}\n\n{a['text']}"
        c = ask_json(SYSTEM, user, fallback=lambda a=a: _heuristic(a), max_tokens=2500)
        rows.append({**a, **c, "status": "Pending approval"})
        seen.add(a["id"])
        print(f"✓ {a['title'][:70]}")
        print(f"  LinkedIn {len(c['linkedin'].split())} words | X thread {len(c['x_thread'])} tweets | "
              f"Reel {len(c['reel_script'])} shots")

    if rows:
        queue = OUT / "approval_queue.csv"
        new = not queue.exists()
        with queue.open("a", newline="") as f:
            w = csv.writer(f)
            if new:
                w.writerow(["status", "source_title", "link", "linkedin", "x_thread", "facebook", "reel_script", "image_prompt"])
            for r in rows:
                w.writerow([r["status"], r["title"], r["link"], r["linkedin"], "\n---\n".join(r["x_thread"]),
                            r["facebook"], json.dumps(r["reel_script"]), r["image_prompt"]])
        (OUT / "latest_batch.json").write_text(json.dumps(rows, indent=2, ensure_ascii=False))
        print(f"\nApproval queue: {queue}")
    SEEN.write_text(json.dumps(sorted(seen)))
    return rows


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--rss", nargs="*", help="RSS feed URLs")
    p.add_argument("--force", action="store_true", help="reprocess already-seen items")
    args = p.parse_args()
    run(args.rss, args.force)
