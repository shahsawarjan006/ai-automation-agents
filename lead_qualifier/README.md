# AI Lead Qualifier & Instant Responder

Every inbound lead is filtered for spam, scored 0-100 on need, budget, timeline and authority,
tiered Hot / Warm / Cold, and gets a personalised reply draft within seconds. Hot leads ping Slack.

```bash
python -m lead_qualifier.agent                     # sample leads
uvicorn lead_qualifier.server:app --port 8001      # webhook for Typeform, Webflow, Tally, FB Lead Ads
```

Output: `output/crm_leads.csv` (sorted by score) and `output/email_drafts/*.txt`.
n8n version: `../n8n/ai_lead_qualifier.json` (Webhook → Claude → Sheets → Slack → Gmail draft).
