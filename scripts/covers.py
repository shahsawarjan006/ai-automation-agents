"""Renders 4:3 Upwork portfolio cover images with headless Chrome."""
import asyncio, html
from pathlib import Path
from playwright.async_api import async_playwright

OUT = Path(__file__).resolve().parent.parent / "docs" / "images"
COVERS = [
  ("01_AI_Lead_Qualifier", "AI Lead Qualifier", "Every lead scored and answered in seconds",
   ["Web form / Ads", "Claude scores (BANT)", "CRM sheet", "Slack + Gmail draft"],
   ["Replies to every lead in under a minute","Filters spam and tyre-kickers","Hot leads ping Slack instantly"],
   [("Hot", "92", "#f97316"), ("Warm", "65", "#eab308"), ("Cold", "18", "#64748b")], "score"),
  ("02_AI_Content_Repurposer", "AI Content Repurposer", "One article becomes a week of posts",
   ["RSS news", "Claude writes", "Approval queue", "Scheduled posts"],
   ["Reads your industry news daily","Writes in your brand voice","Nothing posts without approval"],
   [("LinkedIn", "post", "#38bdf8"), ("X", "thread", "#e2e8f0"), ("Reel", "script", "#f472b6")], "chips"),
  ("03_AI_Support_Booking_Agent", "AI Support & Booking Agent", "Answers, quotes and books 24/7",
   ["Website chat", "Knowledge base (RAG)", "Calendar booking", "Human handoff"],
   ["Answers only from your own FAQs","Quotes and books appointments","Hands complaints to a human"],
   None, "chat"),
]

CSS = """
*{box-sizing:border-box;margin:0}body{width:1600px;height:1200px;font-family:'Inter','Segoe UI',system-ui,sans-serif;
background:radial-gradient(1200px 800px at 85% 10%,#134e4a 0%,transparent 60%),#0b1220;color:#f8fafc;padding:100px 120px 110px;display:flex;flex-direction:column;overflow:hidden}
.tag{display:inline-block;font-size:26px;letter-spacing:.14em;text-transform:uppercase;color:#5eead4;font-weight:600;margin-bottom:34px}
h1{font-size:92px;line-height:1.02;font-weight:800;letter-spacing:-.02em;max-width:1200px}
.sub{font-size:44px;color:#cbd5e1;margin-top:28px;font-weight:400}
.flow{margin-top:auto;display:flex;align-items:center}
.step{flex:1;background:#111c2e;border:2px solid #1f3b4d;border-radius:22px;padding:30px 26px;font-size:30px;font-weight:600;text-align:center;color:#e2e8f0}
.step b{display:block;color:#5eead4;font-size:22px;letter-spacing:.1em;margin-bottom:10px}
.arrow{width:54px;height:4px;background:#2dd4bf;position:relative;flex:none}
.arrow:after{content:'';position:absolute;right:-2px;top:-9px;border-left:16px solid #2dd4bf;border-top:11px solid transparent;border-bottom:11px solid transparent}
.mid{display:flex;gap:60px;margin:56px 0 40px;align-items:flex-start}.pts{flex:1;list-style:none;padding:0}.pts li{font-size:34px;color:#e2e8f0;padding:14px 0 14px 52px;position:relative;line-height:1.3}.pts li:before{content:'✓';position:absolute;left:0;color:#2dd4bf;font-weight:800}
.card{width:560px;flex:none;background:#0f1a2b;border:2px solid #1f3b4d;border-radius:26px;padding:34px}
.row{display:flex;justify-content:space-between;align-items:center;padding:16px 0;border-bottom:1px solid #1e293b;font-size:32px}
.row:last-child{border:0}.pill{padding:8px 20px;border-radius:999px;font-weight:700;font-size:26px;color:#0b1220}
.bubble{padding:14px 20px;border-radius:20px;font-size:26px;margin:10px 0;max-width:88%;line-height:1.3}
.u{background:#0f766e;margin-left:auto}.b{background:#1e293b}.t{font:20px ui-monospace,monospace;color:#94a3b8;margin:4px 0}
"""

def page(title, sub, steps, pts, extra, kind):
    flow = '<div class="arrow"></div>'.join(f'<div class="step"><b>0{i+1}</b>{html.escape(s)}</div>' for i, s in enumerate(steps))
    if kind == "score":
        card = "".join(f'<div class="row"><span>Lead #{i+1}</span><span class="pill" style="background:{c}">{t} {n}</span></div>' for i,(t,n,c) in enumerate(extra))
    elif kind == "chips":
        card = "".join(f'<div class="row"><span>{t}</span><span class="pill" style="background:{c}">{n} ✓</span></div>' for t,n,c in extra)
    else:
        card = ('<div class="bubble u">2-bed deep clean on Friday?</div><div class="t">⚙ quote_deep_clean · check_availability</div>'
                '<div class="bubble b">From £220. Friday I have 9:00 or 14:00. Which suits?</div><div class="bubble u">14:00 please</div>'
                '<div class="bubble b">Booked ✅ Ref SC-1042</div>')
    return f'<html><head><style>{CSS}</style></head><body><div class="tag">AI Automation · Claude · n8n · Python</div><h1>{html.escape(title)}</h1><div class="sub">{html.escape(sub)}</div><div class="mid"><ul class="pts">{"".join(f"<li>{html.escape(x)}</li>" for x in pts)}</ul><div class="card">{card}</div></div><div class="flow">{flow}</div></body></html>'

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path="/usr/bin/google-chrome")
        pg = await b.new_page(viewport={"width": 1600, "height": 1200})
        for fname, *rest in COVERS:
            await pg.set_content(page(*rest))
            await pg.screenshot(path=str(OUT / f"{fname}.png"))
        await b.close()
asyncio.run(main())
print("done")
