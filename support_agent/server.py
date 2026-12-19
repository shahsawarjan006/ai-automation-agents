"""Web chat for the support agent.  uvicorn support_agent.server:app --port 8000"""
from pathlib import Path
from uuid import uuid4

from fastapi import FastAPI
from fastapi.responses import FileResponse
from pydantic import BaseModel

from support_agent.agent import Session

app = FastAPI(title="Sparky support agent")
SESSIONS: dict[str, Session] = {}


class Msg(BaseModel):
    session_id: str | None = None
    text: str


@app.get("/")
def index():
    return FileResponse(Path(__file__).parent / "static" / "index.html")


@app.post("/chat")
def chat(m: Msg):
    sid = m.session_id or uuid4().hex
    session = SESSIONS.setdefault(sid, Session())
    return {"session_id": sid, **session.send(m.text)}
