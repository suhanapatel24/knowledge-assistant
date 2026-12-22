"""Web API and page. Run: uvicorn app.main:create_app --factory"""
import os
import secrets
import urllib.error
from contextlib import asynccontextmanager
from pathlib import Path
from threading import Lock
from typing import Annotated

from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, ConfigDict, Field
from qdrant_client import QdrantClient

from ingestion.index import COLLECTION

from .answer import answer
from .ollama import chat, embed
from .retrieval import search

PAGE = Path(__file__).with_name("index.html")


class Question(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    question: str = Field(min_length=3, max_length=500)


def create_app(client: QdrantClient | None = None, embed_fn=embed, chat_fn=chat) -> FastAPI:
    client = client or QdrantClient(path="index")
    if not client.collection_exists(COLLECTION):
        raise RuntimeError("No index yet. Run: python -m ingestion.index")
    lock = Lock()  # local-file Qdrant is not safe for parallel access

    @asynccontextmanager
    async def lifespan(app):
        yield
        client.close()

    app = FastAPI(title="Knowledge Assistant", lifespan=lifespan)

    @app.get("/", response_class=HTMLResponse)
    def page():
        return PAGE.read_text(encoding="utf-8")

    @app.post("/ask")
    def ask(body: Question, x_staff_token: Annotated[str | None, Header()] = None):
        # The server decides the role. The caller cannot simply claim to be staff.
        role = "public"
        expected = os.environ.get("STAFF_TOKEN")
        if x_staff_token:
            if not expected or not secrets.compare_digest(x_staff_token.encode(), expected.encode()):
                raise HTTPException(401, "Invalid staff token")
            role = "staff"
        try:
            with lock:
                passages = search(client, body.question, role, embed_fn=embed_fn)
            return answer(body.question, passages, chat_fn)
        except urllib.error.URLError:
            raise HTTPException(503, "The local model server is not available") from None

    return app
