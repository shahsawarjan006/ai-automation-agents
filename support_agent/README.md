# AI Customer Support & Booking Agent

A website chat agent for a (fictional) cleaning company. It answers only from the business's knowledge
base, quotes by home size, checks postcodes, checks availability (closed Sundays and bank holidays),
books appointments, and hands complaints or unknown questions to a human via Slack.

```bash
python -m support_agent.agent        # terminal chat
uvicorn support_agent.server:app     # web widget on http://localhost:8000
```

Tools: `search_knowledge_base`, `check_postcode`, `quote_deep_clean`, `check_availability`,
`book_appointment`, `escalate_to_human`. Swap the markdown in `knowledge_base/` for any business.
n8n version: `../n8n/ai_support_and_booking_agent.json` (Chat trigger → AI Agent with Claude, vector store, Google Calendar, Slack).
