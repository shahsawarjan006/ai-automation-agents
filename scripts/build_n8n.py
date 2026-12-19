"""Generates importable n8n workflow JSON files for the three agents."""
import json, uuid
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "n8n"

def node(name, type_, params, pos, ver=1, creds=None):
    n = {"id": str(uuid.uuid5(uuid.NAMESPACE_DNS, name)), "name": name, "type": type_,
         "typeVersion": ver, "position": pos, "parameters": params}
    if creds: n["credentials"] = creds
    return n

def claude(name, prompt_expr, pos):
    body = ('={{ JSON.stringify({ model: "claude-sonnet-5-5", max_tokens: 1500, '
            'system: ' + json.dumps("Reply with valid JSON only.") + ', '
            'messages: [{ role: "user", content: ' + prompt_expr + ' }] }) }}')
    return node(name, "n8n-nodes-base.httpRequest", {
        "method": "POST", "url": "https://api.anthropic.com/v1/messages",
        "authentication": "genericCredentialType", "genericAuthType": "httpHeaderAuth",
        "sendHeaders": True,
        "headerParameters": {"parameters": [{"name": "anthropic-version", "value": "2023-06-01"},
                                            {"name": "content-type", "value": "application/json"}]},
        "sendBody": True, "contentType": "raw", "rawContentType": "application/json", "body": body,
    }, pos, ver=4.2, creds={"httpHeaderAuth": {"id": "anthropic", "name": "Anthropic API key (x-api-key)"}})

def parse(name, pos, merge_from):
    return node(name, "n8n-nodes-base.code", {"jsCode":
        "const text = $json.content[0].text;\n"
        "const data = JSON.parse(text.match(/\\{[\\s\\S]*\\}/)[0]);\n"
        f"return [{{ json: {{ ...$('{merge_from}').first().json.body ?? $('{merge_from}').first().json, ...data }} }}];"},
        pos, ver=2)

def connect(*names):
    c = {}
    for a, b in zip(names, names[1:]):
        if isinstance(a, tuple):  # (if-node, branch index)
            a, idx = a
        else:
            idx = 0
        outs = c.setdefault(a, {"main": []})["main"]
        while len(outs) <= idx: outs.append([])
        outs[idx].append({"node": b, "type": "main", "index": 0})
    return c

def merge(*cs):
    out = {}
    for c in cs:
        for k, v in c.items():
            m = out.setdefault(k, {"main": []})["main"]
            for i, conns in enumerate(v["main"]):
                while len(m) <= i: m.append([])
                m[i].extend(conns)
    return out

def save(name, nodes, connections, note):
    sticky = node("About this workflow", "n8n-nodes-base.stickyNote",
                  {"content": note, "height": 260, "width": 420}, [-60, -360])
    wf = {"name": name, "nodes": [sticky] + nodes, "connections": connections,
          "settings": {"executionOrder": "v1"}, "active": False}
    (OUT / f"{name.lower().replace(' ', '_').replace('&', 'and')}.json").write_text(json.dumps(wf, indent=2))

# 1. Lead qualifier -----------------------------------------------------------
LQ_PROMPT = ('"Qualify this inbound lead for an AI automation agency. Return JSON keys: is_spam, need, budget, timeline, '
             'score (0-100), tier (Hot|Warm|Cold|Spam), reasons (array), suggested_service, reply_subject, reply_body '
             '(under 120 words, warm, specific). Lead: " + JSON.stringify($json.body)')
lq = [
    node("New lead (webhook)", "n8n-nodes-base.webhook", {"httpMethod": "POST", "path": "new-lead", "responseMode": "onReceived"}, [0, 0], ver=2),
    claude("Claude: qualify + draft reply", LQ_PROMPT, [240, 0]),
    parse("Parse result", [480, 0], "New lead (webhook)"),
    node("Not spam?", "n8n-nodes-base.if", {"conditions": {"boolean": [{"value1": "={{ $json.is_spam }}", "value2": False}]}}, [720, 0]),
    node("Add to CRM sheet", "n8n-nodes-base.googleSheets", {"operation": "append", "documentId": {"__rl": True, "mode": "url", "value": "PASTE_SHEET_URL"},
         "sheetName": {"__rl": True, "mode": "name", "value": "Leads"}, "columns": {"mappingMode": "autoMapInputData"}}, [960, -120], ver=4.5),
    node("Hot lead?", "n8n-nodes-base.if", {"conditions": {"string": [{"value1": "={{ $json.tier }}", "value2": "Hot"}]}}, [1200, -120]),
    node("Slack: alert sales", "n8n-nodes-base.slack", {"select": "channel", "channelId": {"__rl": True, "mode": "name", "value": "#sales"},
         "text": "=:fire: HOT lead {{$json.score}}/100 - {{$json.name}} ({{$json.company}}): {{$json.suggested_service}}. Budget {{$json.budget}}, timeline {{$json.timeline}}"}, [1440, -220], ver=2.2),
    node("Gmail: save reply draft", "n8n-nodes-base.gmail", {"resource": "draft", "subject": "={{ $json.reply_subject }}",
         "message": "={{ $json.reply_body }}", "options": {"sendTo": "={{ $json.email }}"}}, [1200, 80], ver=2.1),
]
save("AI Lead Qualifier", lq, merge(
    connect("New lead (webhook)", "Claude: qualify + draft reply", "Parse result", "Not spam?", "Add to CRM sheet", "Hot lead?", "Slack: alert sales"),
    connect("Add to CRM sheet", "Gmail: save reply draft")),
    "## AI Lead Qualifier\nForm/ad leads POST to the webhook. Claude scores them (BANT), drafts a personal reply, "
    "logs to Google Sheets, alerts Slack for Hot leads and saves a Gmail draft for review.\n\n"
    "Setup: add an HTTP Header Auth credential named x-api-key with your Anthropic key, then connect Sheets, Slack and Gmail.")

# 2. Content repurposer -------------------------------------------------------
CR_PROMPT = ('"You write social posts for an AI automation agency whose audience is small service-business owners. '
             'From this article return JSON keys: summary, linkedin (120-180 words, hook first), x_thread (array of 3-5 tweets), '
             'facebook (60-90 words, ends with a question), reel_script (array of {time, visual, voiceover}), image_prompt. '
             'Never invent statistics. Article: " + $json.title + "\\n\\n" + ($json.contentSnippet || $json.content)')
cr = [
    node("Every morning 7am", "n8n-nodes-base.scheduleTrigger", {"rule": {"interval": [{"field": "cronExpression", "expression": "0 7 * * 1-5"}]}}, [0, 0], ver=1.2),
    node("Read RSS feed", "n8n-nodes-base.rssFeedRead", {"url": "https://PASTE_RSS_FEED_URL"}, [220, 0]),
    node("Only last 24h", "n8n-nodes-base.filter", {"conditions": {"dateTime": [{"value1": "={{ $json.isoDate }}", "operation": "after", "value2": "={{ $now.minus({days:1}).toISO() }}"}]}}, [440, 0], ver=2),
    node("Skip already used", "n8n-nodes-base.removeDuplicates", {"operation": "removeItemsRepeatedAcrossExecutions", "dedupeValue": "={{ $json.link }}"}, [660, 0], ver=2),
    claude("Claude: write posts", CR_PROMPT, [880, 0]),
    parse("Parse posts", [1100, 0], "Skip already used"),
    node("Approval queue (Sheets)", "n8n-nodes-base.googleSheets", {"operation": "append", "documentId": {"__rl": True, "mode": "url", "value": "PASTE_SHEET_URL"},
         "sheetName": {"__rl": True, "mode": "name", "value": "Approval queue"}, "columns": {"mappingMode": "defineBelow", "value": {
            "status": "Pending approval", "title": "={{ $json.title }}", "link": "={{ $json.link }}", "linkedin": "={{ $json.linkedin }}",
            "x_thread": "={{ $json.x_thread.join('\\n---\\n') }}", "facebook": "={{ $json.facebook }}", "reel_script": "={{ JSON.stringify($json.reel_script) }}"}}}, [1320, 0], ver=4.5),
    node("Slack: posts ready", "n8n-nodes-base.slack", {"select": "channel", "channelId": {"__rl": True, "mode": "name", "value": "#content"},
         "text": "=:memo: New drafts ready to approve: {{ $json.title }}"}, [1540, 0], ver=2.2),
]
save("AI Content Repurposer", cr, connect(*[n["name"] for n in cr]),
     "## AI Content Repurposer\nEvery weekday morning: reads industry RSS, skips old or already-used stories, "
     "Claude writes LinkedIn, X thread, Facebook and a reel script, then drops them into a Google Sheet approval queue "
     "and pings Slack. A second workflow (or Buffer) publishes rows marked Approved.")

# 3. Support agent ------------------------------------------------------------
sa = [
    node("Chat message", "@n8n/n8n-nodes-langchain.chatTrigger", {"public": True, "initialMessages": "Hi! I'm Sparky 👋 How can I help?"}, [0, 0], ver=1.1),
    node("Support agent", "@n8n/n8n-nodes-langchain.agent", {"options": {"systemMessage":
        "You are Sparky for SparkleClean Home Services. Answer only from the knowledge base tool. Keep replies under 80 words. "
        "To book: collect name, phone, postcode, service, date, time; confirm; then call the booking tool. "
        "Escalate complaints, refunds or anything unknown with the handoff tool."}}, [260, 0], ver=1.7),
    node("Claude model", "@n8n/n8n-nodes-langchain.lmChatAnthropic", {"model": "claude-sonnet-5-5"}, [120, 220], ver=1.2,
         creds={"anthropicApi": {"id": "anthropic", "name": "Anthropic account"}}),
    node("Conversation memory", "@n8n/n8n-nodes-langchain.memoryBufferWindow", {"contextWindowLength": 10}, [260, 220], ver=1.3),
    node("Knowledge base", "@n8n/n8n-nodes-langchain.toolVectorStore", {"name": "knowledge_base", "description": "SparkleClean prices, areas, policies and FAQs"}, [400, 220], ver=1),
    node("Check availability", "n8n-nodes-base.googleCalendarTool", {"operation": "getAll", "calendar": {"__rl": True, "mode": "id", "value": "PASTE_CALENDAR_ID"},
         "descriptionType": "manual", "toolDescription": "List existing bookings on a date to find free slots"}, [540, 220], ver=1.2),
    node("Book appointment", "n8n-nodes-base.googleCalendarTool", {"calendar": {"__rl": True, "mode": "id", "value": "PASTE_CALENDAR_ID"},
         "descriptionType": "manual", "toolDescription": "Create a booking once the customer has confirmed all details"}, [680, 220], ver=1.2),
    node("Human handoff", "n8n-nodes-base.slackTool", {"select": "channel", "channelId": {"__rl": True, "mode": "name", "value": "#support"},
         "descriptionType": "manual", "toolDescription": "Alert the team for complaints, refunds or questions not in the knowledge base"}, [820, 220], ver=2.2),
]
conns = connect("Chat message", "Support agent")
for sub, kind in (("Claude model", "ai_languageModel"), ("Conversation memory", "ai_memory"), ("Knowledge base", "ai_tool"),
                  ("Check availability", "ai_tool"), ("Book appointment", "ai_tool"), ("Human handoff", "ai_tool")):
    conns[sub] = {kind: [[{"node": "Support agent", "type": kind, "index": 0}]]}
save("AI Support and Booking Agent", sa, conns,
     "## AI Support & Booking Agent\nWebsite chat agent: answers from the business knowledge base (vector store), "
     "checks Google Calendar availability, books appointments and hands off to a human in Slack. "
     "Load the knowledge_base markdown into the vector store with a separate ingest workflow.")
print("written:", *sorted(p.name for p in OUT.glob("*.json")))
