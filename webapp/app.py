"""FastAPI application for the OpenJyotish mobile web edition."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, Header, HTTPException, Query
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.requests import Request

from jhora import __version__ as JHORA_VERSION
from webapp import chat_engine, chat_store, service
from webapp.schemas import (
    ChartRequest,
    ChatRequest,
    ConversationRenameRequest,
    OptionsResponse,
    PlacesResponse,
)

logger = logging.getLogger("webapp")

STATIC_DIR = Path(__file__).resolve().parent / "static"

CSP = (
    "default-src 'self'; img-src 'self' data:; style-src 'self'; script-src 'self'; "
    "connect-src 'self'; font-src 'self'; base-uri 'none'; form-action 'self'; "
    "frame-ancestors 'none'"
)

app = FastAPI(
    title="OpenJyotish Web",
    description=(
        "Mobile browser edition of the OpenJyotish Vedic astrology toolkit. "
        "All calculations reuse the existing jhora engines and Swiss Ephemeris."
    ),
    version=JHORA_VERSION,
    docs_url="/api/docs",
    redoc_url=None,
    openapi_url="/api/openapi.json",
)


@app.middleware("http")
async def _headers(request: Request, call_next):
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("Referrer-Policy", "no-referrer")
    response.headers.setdefault("X-Frame-Options", "DENY")
    if request.url.path.startswith("/api/"):
        response.headers.setdefault("Cache-Control", "no-store")
    # Swagger UI at /api/docs loads its assets from a CDN, so CSP is only
    # applied to the application surface (never weakens the app itself).
    if request.url.path not in ("/api/docs", "/api/openapi.json"):
        response.headers.setdefault("Content-Security-Policy", CSP)
    return response


@app.get("/api/health")
def health() -> dict:
    return {
        "status": "ok",
        "service": "openjyotish-web",
        "version": JHORA_VERSION,
        "ephemeris_files": service.ephemeris_files_installed(),
    }


@app.get("/api/options", response_model=OptionsResponse)
def options() -> dict:
    return service.get_options()


@app.get("/api/places", response_model=PlacesResponse)
def places(
    q: str = Query(..., min_length=2, max_length=60, description="City name prefix"),
    limit: int = Query(8, ge=1, le=20),
) -> dict:
    return {"results": service.search_places(q, limit)}


@app.get("/api/chart", include_in_schema=False)
def chart_method_not_allowed() -> JSONResponse:
    return JSONResponse(
        {"detail": "Method Not Allowed"},
        status_code=405,
        headers={"Allow": "POST"},
    )


@app.post("/api/chart")
def chart(payload: ChartRequest) -> JSONResponse:
    try:
        result = service.build_chart(payload.dict())
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None
    except HTTPException:
        raise
    except Exception:
        logger.exception("chart calculation failed")
        raise HTTPException(status_code=500, detail="Chart calculation failed") from None
    return JSONResponse(result)


# ---------------------------------------------------------------------------
# Chat assistant + conversation memory
# ---------------------------------------------------------------------------

def _client_scope(x_oj_client: Optional[str]) -> str:
    try:
        return chat_store.client_scope(x_oj_client)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid client identifier") from None


def _store():
    return chat_store.get_store()


def _conversation_or_404(store, conv_id: str, scope: str) -> dict:
    conversation = store.get_conversation(conv_id, scope, include_messages=True)
    if conversation is None:
        raise HTTPException(status_code=404, detail="Conversation not found")
    return conversation


@app.get("/api/chat/status")
def chat_status() -> dict:
    return {
        "engine": chat_engine.status(),
        "limits": {
            "max_message_chars": chat_engine.MAX_MESSAGE_CHARS,
            "max_conversations": chat_store.MAX_CONVERSATIONS_PER_CLIENT,
            "max_messages_per_conversation": chat_store.MAX_MESSAGES_PER_CONVERSATION,
        },
    }


@app.post("/api/chat")
def chat(
    payload: ChatRequest,
    x_oj_client: Optional[str] = Header(None, alias="X-OJ-Client"),
) -> JSONResponse:
    scope = _client_scope(x_oj_client)
    store = _store()

    conv_id = payload.conversation_id
    if conv_id:
        if not store.conversation_exists(conv_id, scope):
            raise HTTPException(status_code=404, detail="Conversation not found")
    else:
        try:
            conv_id = store.create_conversation(scope, chat_engine.title_for(payload.message))
        except chat_store.ChatLimitError as exc:
            raise HTTPException(status_code=429, detail=str(exc)) from None

    birth = payload.birth.dict() if payload.birth is not None else None
    if birth is None:
        birth = store.get_profile(conv_id, scope)
    compare_with = payload.compare_with.dict() if payload.compare_with is not None else None

    if payload.birth is not None and payload.remember_details and chat_engine.profile_ready(birth):
        store.set_profile(conv_id, scope, birth)
    elif payload.birth is not None and not payload.remember_details:
        # Explicitly honour withdrawal of consent for this conversation.
        store.forget_profile(conv_id, scope)

    append_user = True
    effective_message = payload.message
    user_message: Optional[dict] = None

    if payload.regenerate and conv_id:
        previous = store.last_user_message(conv_id, scope)
        if previous is not None:
            store.drop_trailing_assistant(conv_id, scope)
            effective_message = previous.get("content") or payload.message
            user_message = previous
            append_user = False

    try:
        if append_user:
            user_message = store.append_message(conv_id, scope, "user", effective_message)
        history = store.get_conversation(conv_id, scope, include_messages=True)
        recent = (history or {}).get("messages", [])[-10:]
        reply = chat_engine.respond(
            effective_message,
            lang=payload.lang,
            profile=birth,
            compare_with=compare_with,
            history=recent,
        )
        assistant = store.append_message(
            conv_id,
            scope,
            "assistant",
            reply["content"],
            meta=reply["meta"],
        )
    except chat_store.ConversationNotFound:
        raise HTTPException(status_code=404, detail="Conversation not found") from None
    except chat_store.ChatLimitError as exc:
        raise HTTPException(status_code=429, detail=str(exc)) from None

    meta = reply["meta"]
    return JSONResponse({
        "conversation_id": conv_id,
        "user_message": user_message,
        "message": assistant,
        "intent": meta.get("intent"),
        "engine": chat_engine.status(),
        "needs_details": bool(meta.get("needs_details")),
        "suggestions": meta.get("suggestions", []),
        "chart": meta.get("chart"),
        "charts": meta.get("charts"),
        "explanation": meta.get("explanation", ""),
    })


@app.get("/api/conversations")
def list_conversations(
    x_oj_client: Optional[str] = Header(None, alias="X-OJ-Client"),
) -> dict:
    scope = _client_scope(x_oj_client)
    return {"conversations": _store().list_conversations(scope)}


@app.delete("/api/conversations")
def clear_conversations(
    x_oj_client: Optional[str] = Header(None, alias="X-OJ-Client"),
) -> dict:
    scope = _client_scope(x_oj_client)
    return {"deleted": _store().clear_conversations(scope)}


@app.get("/api/conversations/{conv_id}")
def get_conversation(
    conv_id: str,
    x_oj_client: Optional[str] = Header(None, alias="X-OJ-Client"),
) -> dict:
    scope = _client_scope(x_oj_client)
    return _conversation_or_404(_store(), conv_id, scope)


@app.patch("/api/conversations/{conv_id}")
def rename_conversation(
    conv_id: str,
    payload: ConversationRenameRequest,
    x_oj_client: Optional[str] = Header(None, alias="X-OJ-Client"),
) -> dict:
    scope = _client_scope(x_oj_client)
    if not _store().rename_conversation(conv_id, scope, payload.title):
        raise HTTPException(status_code=404, detail="Conversation not found")
    return {"id": conv_id, "title": payload.title}


@app.delete("/api/conversations/{conv_id}")
def delete_conversation(
    conv_id: str,
    x_oj_client: Optional[str] = Header(None, alias="X-OJ-Client"),
) -> dict:
    scope = _client_scope(x_oj_client)
    if not _store().delete_conversation(conv_id, scope):
        raise HTTPException(status_code=404, detail="Conversation not found")
    return {"deleted": True, "id": conv_id}


@app.delete("/api/conversations/{conv_id}/profile")
def forget_profile(
    conv_id: str,
    x_oj_client: Optional[str] = Header(None, alias="X-OJ-Client"),
) -> dict:
    scope = _client_scope(x_oj_client)
    if not _store().forget_profile(conv_id, scope):
        raise HTTPException(status_code=404, detail="Conversation not found")
    return {"forgotten": True, "id": conv_id}


# Static frontend is mounted last so it never shadows /api routes.
app.mount("/", StaticFiles(directory=str(STATIC_DIR), html=True), name="static")
