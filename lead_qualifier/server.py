"""Webhook so any form tool (Typeform, Webflow, Tally, Facebook Lead Ads via Zapier) can POST leads.

    uvicorn lead_qualifier.server:app --port 8001
    curl -X POST localhost:8001/lead -H 'content-type: application/json' \
         -d '{"name":"Ana","email":"ana@acme.com","company":"Acme","message":"..."}'
"""
from uuid import uuid4

from fastapi import FastAPI
from pydantic import BaseModel

from common.notify import slack
from lead_qualifier.agent import qualify

app = FastAPI(title="AI Lead Qualifier")


class Lead(BaseModel):
    name: str
    email: str
    company: str = ""
    source: str = "webhook"
    message: str


@app.post("/lead")
def new_lead(lead: Lead):
    result = qualify({"id": f"L-{uuid4().hex[:6]}", **lead.model_dump()})
    if result["tier"] == "Hot":
        slack(f":fire: HOT lead {result['score']}/100 - {result['name']} ({result['company']})")
    return result
