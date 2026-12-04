"""FastAPI backend for the portfolio.

Locally:  uvicorn api.index:app --reload --port 8000
On Vercel: this file is deployed as a Python serverless function; Next.js
rewrites /api/py/* to it (see next.config.ts).
"""

from __future__ import annotations

import logging
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

# Vercel runs this file directly, so make the sibling `_lib` package importable
# both there and when started from the repo root with `uvicorn api.index:app`.
sys.path.insert(0, str(Path(__file__).resolve().parent))

import httpx  # noqa: E402
from fastapi import Depends, FastAPI, HTTPException, Query  # noqa: E402
from fastapi.middleware.cors import CORSMiddleware  # noqa: E402

from _lib import llm  # noqa: E402
from _lib.content import load_portfolio  # noqa: E402
from _lib.models import (  # noqa: E402
    AskRequest,
    AskResponse,
    Capability,
    ContactRequest,
    ContactResponse,
    Portfolio,
    Profile,
    Project,
    Source,
)
from _lib.ratelimit import RateLimiter  # noqa: E402
from _lib.retrieval import get_index, stack_lookup  # noqa: E402

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("portfolio.api")

PREFIX = "/api/py"

app = FastAPI(
    title="Portfolio API",
    version="1.0.0",
    description="Content, Q&A and contact endpoints for the portfolio site.",
    docs_url=f"{PREFIX}/docs",
    redoc_url=None,
    openapi_url=f"{PREFIX}/openapi.json",
)

# Same-origin on Vercel needs no CORS; this allows a separately hosted front end
# (e.g. GitHub Pages) to call the API. Comma-separated list of origins.
_origins = [o.strip() for o in os.getenv("CORS_ORIGINS", "http://localhost:3000").split(",") if o.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=_origins,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)

ask_limit = RateLimiter(limit=20, window_seconds=60)
contact_limit = RateLimiter(limit=3, window_seconds=600)


@app.get(f"{PREFIX}/health")
def health() -> dict:
    return {
        "status": "ok",
        "llm": llm.provider() or "none",
        "time": datetime.now(timezone.utc).isoformat(),
    }


@app.get(f"{PREFIX}/portfolio", response_model=Portfolio, response_model_by_alias=True)
def portfolio() -> Portfolio:
    return load_portfolio()


@app.get(f"{PREFIX}/profile", response_model=Profile, response_model_by_alias=True)
def profile() -> Profile:
    return load_portfolio().profile


@app.get(f"{PREFIX}/capabilities", response_model=list[Capability])
def capabilities() -> list[Capability]:
    return load_portfolio().capabilities


@app.get(f"{PREFIX}/projects", response_model=list[Project])
def projects(
    domain: str | None = Query(None, description="Filter by domain, e.g. 'Web'"),
    status: str | None = Query(None, description="Shipped, In progress or Learning"),
    tech: str | None = Query(None, description="Filter by stack item, e.g. 'FastAPI'"),
    featured: bool | None = None,
) -> list[Project]:
    items = load_portfolio().projects
    if domain:
        items = [p for p in items if domain.lower() in (d.lower() for d in p.domains)]
    if status:
        items = [p for p in items if p.status.lower() == status.lower()]
    if tech:
        items = [p for p in items if tech.lower() in (s.lower() for s in p.stack)]
    if featured is not None:
        items = [p for p in items if p.featured == featured]
    return items


@app.get(f"{PREFIX}/projects/{{slug}}", response_model=Project)
def project(slug: str) -> Project:
    for p in load_portfolio().projects:
        if p.slug == slug:
            return p
    raise HTTPException(status_code=404, detail=f"No project with slug '{slug}'.")


@app.post(f"{PREFIX}/ask", response_model=AskResponse, dependencies=[Depends(ask_limit)])
async def ask(req: AskRequest) -> AskResponse:
    """Answer a question about the portfolio using BM25 retrieval (+ optional LLM)."""
    index = get_index()
    prof = load_portfolio().profile

    # Route 1: the question names a technology -> structured lookup over stacks.
    lookup = stack_lookup(req.question)
    if lookup:
        tech, slugs = lookup
        by_id = {p.id: p for p in index.passages}
        scores = dict((p.id, s) for p, s in index.search(req.question, k=len(index.passages)))
        matched = [by_id[f"project:{s}"] for s in slugs]
        matched.sort(key=lambda p: scores.get(p.id, 0), reverse=True)
        sources = [Source(id=p.id, title=p.title, kind="project", score=round(scores.get(p.id, 0), 2)) for p in matched]
        generated = await llm.generate(req.question, matched, prof.name, prof.role)
        if generated:
            return AskResponse(answer=generated, sources=sources, mode="llm")
        titles = [p.title for p in matched]
        listed = titles[0] if len(titles) == 1 else ", ".join(titles[:-1]) + f" and {titles[-1]}"
        noun = "project uses" if len(titles) == 1 else "projects use"
        return AskResponse(answer=f"{len(titles)} {noun} {tech}: {listed}.", sources=sources, mode="extractive")

    # Route 2: free-text question -> BM25 retrieval.
    hits = index.search(req.question, k=3)
    if not hits:
        return AskResponse(
            answer=(
                f"Nothing on this site covers that. Try asking about {prof.name}'s projects, "
                "stack or experience — or send a message with the contact form."
            ),
            sources=[],
            mode="extractive",
        )

    sources = [Source(id=p.id, title=p.title, kind=p.kind, score=round(s, 2)) for p, s in hits]
    generated = await llm.generate(req.question, [p for p, _ in hits], prof.name, prof.role)
    if generated:
        return AskResponse(answer=generated, sources=sources, mode="llm")

    best, best_score = hits[0]
    answer = best.answer
    related = [p.title for p, s in hits[1:] if s >= best_score * 0.5 and p.kind == "project"]
    if related:
        answer += f" Related: {', '.join(related)}."
    return AskResponse(answer=answer, sources=sources, mode="extractive")


@app.post(f"{PREFIX}/contact", response_model=ContactResponse, dependencies=[Depends(contact_limit)])
async def contact(req: ContactRequest) -> ContactResponse:
    """Forward a contact message to CONTACT_WEBHOOK_URL (Discord or Slack incoming webhook)."""
    if req.website:  # honeypot tripped — pretend success, drop silently
        return ContactResponse(ok=True, delivered=False, detail="Message sent.")

    webhook = os.getenv("CONTACT_WEBHOOK_URL")
    text = f"New portfolio message from {req.name} <{req.email}>:\n\n{req.message}"
    if not webhook:
        log.info("Contact message (no webhook configured): %s", text)
        return ContactResponse(
            ok=True,
            delivered=False,
            detail="Message received. Delivery isn't configured yet, so it was logged on the server.",
        )
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            # `content` is read by Discord, `text` by Slack; each ignores the other.
            res = await client.post(webhook, json={"content": text[:1900], "text": text})
            res.raise_for_status()
    except Exception as exc:
        log.error("Contact webhook failed: %s", exc)
        raise HTTPException(
            status_code=502,
            detail="The message couldn't be delivered. Email directly instead.",
        ) from exc
    return ContactResponse(ok=True, delivered=True, detail="Message sent.")
