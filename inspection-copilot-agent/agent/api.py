"""FastAPI wrapper. Run: uvicorn agent.api:app --reload  (requires LLM_API_KEY)"""
from __future__ import annotations

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from .db import connect, seed
from .llm import ChatLLM, build_llm
from .loop import Agent
from .tools import build_inspection_tools


class AskRequest(BaseModel):
    question: str = Field(min_length=1, max_length=1000)


def create_app(llm: ChatLLM | None = None) -> FastAPI:
    app = FastAPI(title="Inspection Copilot Agent", version="1.0.0")
    conn = connect()
    seed(conn)
    registry = build_inspection_tools(conn)
    state = {"llm": llm}

    @app.get("/health")
    def health() -> dict:
        return {"status": "ok", "tools": registry.names()}

    @app.post("/ask")
    def ask(req: AskRequest) -> dict:
        if state["llm"] is None:
            try:
                state["llm"] = build_llm()
            except RuntimeError as exc:
                raise HTTPException(status_code=503, detail=str(exc))
        result = Agent(state["llm"], registry).run(req.question)
        return {"answer": result.answer, "completed": result.completed,
                "trace": [{"kind": s.kind, "detail": s.detail} for s in result.steps]}

    return app


app = create_app()
