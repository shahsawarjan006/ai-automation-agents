# AI Content Repurposing Agent

Reads industry news (RSS), skips anything already used, and writes platform-native drafts:
a LinkedIn post, an X thread, a Facebook post, a 30-second reel script and an image prompt.
Everything lands in an approval queue so a human signs off before anything is published.

```bash
python -m content_repurposer.agent                          # sample articles
python -m content_repurposer.agent --rss https://feed.url   # live feeds
```

Output: `output/approval_queue.csv`, `output/latest_batch.json`.
n8n version: `../n8n/ai_content_repurposer.json` (Schedule → RSS → dedupe → Claude → Sheets → Slack).
