<h1 align="center">AI Automation Agents</h1>

<p align="center">
  Three production-style AI agents that take routine work off small and mid-sized businesses.<br>
  Each one is built twice: as <b>Python code</b> (Claude API + FastAPI) and as an <b>importable n8n workflow</b>.
</p>

<p align="center">
  <img alt="Python" src="https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white">
  <img alt="Claude API" src="https://img.shields.io/badge/LLM-Claude%20API-D97757">
  <img alt="FastAPI" src="https://img.shields.io/badge/API-FastAPI-009688?logo=fastapi&logoColor=white">
  <img alt="n8n" src="https://img.shields.io/badge/Workflows-n8n-EA4B71?logo=n8n&logoColor=white">
  <img alt="License" src="https://img.shields.io/badge/License-MIT-green">
</p>

<p align="center">
  <a href="#live-demo"><b>Live demo</b></a> ·
  <a href="#the-agents">The agents</a> ·
  <a href="#quick-start">Quick start</a> ·
  <a href="#n8n-workflows">n8n workflows</a> ·
  <a href="#architecture">Architecture</a> ·
  <a href="#hire-me">Hire me</a>
</p>

---

## Live demo

Try all three agents in your browser, no install needed:

**➡️ [Open the live demo](https://shahsawarjan006.github.io/ai-automation-agents/)**

The demo page runs a lightweight engine in the browser. The code in this repo runs the same flows with Claude and real integrations.

---

## Why these agents

Small businesses lose money in three predictable places:

| Problem | Cost | Agent |
|---|---|---|
| Leads wait hours for a reply | Fast responders win more jobs; slow ones lose them to competitors | **AI Lead Qualifier** |
| Posting on social media takes hours every week | Inconsistent posting, no time for the actual business | **AI Content Repurposer** |
| Front desk answers the same questions all day and misses after-hours bookings | Staff time, missed revenue | **AI Support & Booking Agent** |

Every agent follows the same principles:

- **Grounded, not invented.** Agents work only from the lead's message, the source article or the business's own knowledge base, and hand off when they don't know.
- **Human in the loop.** Replies are saved as drafts, posts go to an approval queue, complaints go to a person.
- **Fails safe.** If the AI service is down, each agent falls back to rules instead of breaking the workflow.
- **Runs without an API key.** Clone it and every pipeline works end to end in demo mode.

---

## The agents

### 1. AI Lead Qualifier & Instant Responder

<img src="docs/images/01_AI_Lead_Qualifier.png" alt="AI Lead Qualifier" width="640">

Replies to every inbound lead within a minute and tells sales who to call first.

**What it does**
1. Receives a lead from a website form, ad or email (webhook)
2. Filters spam and promotions
3. Extracts the need, budget, timeline and whether the person can decide (BANT)
4. Scores the lead 0-100 and tiers it **Hot / Warm / Cold**
5. Drafts a personal reply in the business's voice, with a booking link for good leads
6. Logs everything to a CRM sheet and alerts Slack instantly for Hot leads

**Example output**

```
  Hot 100/100  Rachel Moore    -> AI receptionist + booking automation
  Hot 100/100  Marcus Lee      -> Document/invoice extraction to accounting
 Warm  65/100  Priya Shah      -> Speed-to-lead SMS qualifier
 Cold   0/100  Tom             -> AI chatbot
 Spam   0/100  SEO Deals       -> -
```

**Integrations:** Webhook (Typeform, Webflow, Tally, Facebook Lead Ads), Google Sheets / HubSpot / GoHighLevel, Slack, Gmail drafts
**Code:** [`lead_qualifier/`](lead_qualifier/) · **n8n:** [`n8n/ai_lead_qualifier.json`](n8n/ai_lead_qualifier.json)

---

### 2. AI Content Repurposing Agent

<img src="docs/images/02_AI_Content_Repurposer.png" alt="AI Content Repurposer" width="640">

Turns industry news into ready-to-approve social posts every morning.

**What it does**
1. Reads RSS feeds on a schedule and skips stories that are old or already used
2. Summarises each article and finds the angle that matters to the audience
3. Writes platform-native drafts:
   - LinkedIn post (hook first, short paragraphs, CTA, hashtags)
   - X thread (3-5 tweets)
   - Facebook post (conversational, ends with a question)
   - 30-second reel script (timing, visuals, voiceover)
   - Image prompt for an AI image generator
4. Uses only facts from the source article, never invented statistics
5. Sends everything to a Google Sheets approval queue and pings Slack

**Integrations:** RSS, Google Sheets, Slack, Buffer / Meta / LinkedIn for scheduling
**Code:** [`content_repurposer/`](content_repurposer/) · **n8n:** [`n8n/ai_content_repurposer.json`](n8n/ai_content_repurposer.json)

---

### 3. AI Customer Support & Booking Agent (RAG)

<img src="docs/images/03_AI_Support_Booking_Agent.png" alt="AI Support and Booking Agent" width="640">

A website chat agent that answers questions and books jobs 24/7, built for a sample home-cleaning business.

**What it does**
- Answers **only** from the business's knowledge base (retrieval-augmented generation) and escalates anything it can't find
- Gives instant quotes by home size and add-ons
- Checks whether a postcode is in the service area
- Checks calendar availability, respecting Sundays, bank holidays and the 24-hour notice rule
- Collects the customer's details, confirms them and books the appointment
- Hands complaints, refunds or upset customers to a human with a Slack alert and ticket

**Tools the agent can call**

| Tool | Purpose |
|---|---|
| `search_knowledge_base` | Find prices, policies and FAQs |
| `check_postcode` | Confirm the address is in the service area |
| `quote_deep_clean` | Price a job by bedrooms and add-ons |
| `check_availability` | List free slots on a date |
| `book_appointment` | Create the booking once details are confirmed |
| `escalate_to_human` | Open a ticket and alert the team |

**Example conversation**

```
You:    How much for a 2 bedroom deep clean with oven?
        ⚙ quote_deep_clean({"bedrooms": 2, "oven": true})
Sparky: A deep clean for a 2-bedroom home is from £220 plus £65 for the oven. Want me to book one?
You:    Book it for Friday
        ⚙ check_availability({"day": "2026-12-25"})
Sparky: No slots then. That's a bank holiday, so we're closed. Could you try another day?
```

**Integrations:** Web chat widget, Google Calendar, Slack. Can be connected to WhatsApp or Messenger.
**Code:** [`support_agent/`](support_agent/) · **n8n:** [`n8n/ai_support_and_booking_agent.json`](n8n/ai_support_and_booking_agent.json)

---

## Quick start

**Requirements:** Python 3.10+

```bash
git clone https://github.com/shahsawarjan006/ai-automation-agents.git
cd ai-automation-agents
pip install -r requirements.txt
```

Run each agent in demo mode (no API key needed):

```bash
python -m lead_qualifier.agent        # scores 5 sample leads, writes a CRM CSV and email drafts
python -m content_repurposer.agent    # turns 2 sample articles into social drafts
python -m support_agent.agent         # chat with Sparky in the terminal
```

Run the web servers:

```bash
uvicorn support_agent.server:app --port 8000     # chat widget at http://localhost:8000
uvicorn lead_qualifier.server:app --port 8001    # POST leads to http://localhost:8001/lead
```

Send a test lead:

```bash
curl -X POST localhost:8001/lead -H "content-type: application/json" \
  -d '{"name":"Ana Ruiz","email":"ana@acmeplumbing.com","company":"Acme Plumbing",
       "message":"We miss calls all day while on jobs. Need an AI to answer and book jobs, budget $2k, want it live this week."}'
```

### Live mode (Claude API)

```bash
cp .env.example .env
# add ANTHROPIC_API_KEY, and optionally SLACK_WEBHOOK_URL
export $(grep -v '^#' .env | xargs)
```

| Variable | Required | Description |
|---|---|---|
| `ANTHROPIC_API_KEY` | For live mode | Claude API key. Without it, agents run in demo mode |
| `AGENT_MODEL` | No | Model name, defaults to `claude-sonnet-5-5` |
| `SLACK_WEBHOOK_URL` | No | Incoming webhook for alerts. Without it, alerts print to the console |

---

## n8n workflows

Import any file from [`n8n/`](n8n/) through **Workflows → Import from file**. Each workflow has a sticky note with setup steps.

| Workflow | Flow |
|---|---|
| `ai_lead_qualifier.json` | Webhook → Claude → Spam check → Google Sheets → Hot? → Slack, plus Gmail draft |
| `ai_content_repurposer.json` | Schedule (weekdays 7am) → RSS → last 24h → dedupe → Claude → Sheets queue → Slack |
| `ai_support_and_booking_agent.json` | Chat trigger → AI Agent (Claude, memory, vector store, Google Calendar, Slack) |

Setup: add an **HTTP Header Auth** credential named `x-api-key` with your Anthropic key (or an Anthropic credential for the AI Agent node), then connect Google Sheets, Slack, Gmail and Calendar. Regenerate the files with `python scripts/build_n8n.py`.

---

## Architecture

```
            ┌──────────────┐    ┌────────────────────┐    ┌──────────────────────┐
 Trigger →  │  Agent logic │ →  │  common/llm.py      │ →  │  Outputs             │
 (webhook,  │  (prompting, │    │  Claude API         │    │  CRM / Sheets / CSV  │
  schedule, │   scoring,   │    │  ↳ demo fallback    │    │  Slack alerts        │
  chat)     │   tools)     │    │    if no key/error  │    │  Drafts, bookings    │
            └──────────────┘    └────────────────────┘    └──────────────────────┘
```

- **`common/llm.py`** wraps the Claude API: JSON answers (`ask_json`) and a tool-use loop (`chat_with_tools`). If there's no key or a call fails, it runs the agent's rule-based fallback.
- **`common/notify.py`** sends Slack alerts, or prints them in dry-run mode.
- **Retrieval** in the support agent is a small dependency-free TF-IDF index over markdown sections. Swap in pgvector or Pinecone for large knowledge bases.

## Project structure

```
ai-automation-agents/
├── common/                  # Claude wrapper (live + demo), Slack notifier
├── lead_qualifier/
│   ├── agent.py             # scoring pipeline, CRM CSV, email drafts
│   ├── server.py            # FastAPI webhook
│   └── sample_data/leads.json
├── content_repurposer/
│   ├── agent.py             # RSS → posts → approval queue
│   └── sample_data/articles.json
├── support_agent/
│   ├── agent.py             # RAG + tools + demo brain
│   ├── server.py            # FastAPI chat API
│   ├── static/index.html    # chat widget
│   └── knowledge_base/      # business FAQ in markdown
├── n8n/                     # importable workflows
├── docs/                    # live demo site (GitHub Pages) and images
├── scripts/                 # n8n generator, cover image renderer
├── requirements.txt
└── .env.example
```

## Customising for a business

| To change | Edit |
|---|---|
| Lead scoring rules and reply tone | `SYSTEM` and `BUSINESS` in `lead_qualifier/agent.py` |
| Brand voice, audience and CTA for posts | `BRAND` in `content_repurposer/agent.py` |
| Support answers | Markdown files in `support_agent/knowledge_base/` |
| Prices, areas, time slots | Constants at the top of the tools section in `support_agent/agent.py` |

## Roadmap

- [ ] WhatsApp and Messenger channels for the support agent
- [ ] HubSpot and GoHighLevel connectors for the lead qualifier
- [ ] Auto-publishing approved posts through Buffer
- [ ] Vector database option for large knowledge bases

---

## Hire me

I'm **Shah Sawar J.**, an AI automation developer (MSc Artificial Intelligence, Sheffield Hallam University). I build AI agents, chatbots and workflow automations with Python, the Claude API and n8n.

If you'd like one of these agents adapted to your business, or something custom:
**[Hire me on Upwork](https://www.upwork.com/freelancers/~010ca1771866d8ec54)**

## License

[MIT](LICENSE). All sample businesses, leads and articles in this repo are fictional.
