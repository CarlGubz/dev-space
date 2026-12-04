"""Optional LLM generation, grounded in retrieved passages.

Configure one of:
  * Azure OpenAI: AZURE_OPENAI_ENDPOINT, AZURE_OPENAI_API_KEY, AZURE_OPENAI_DEPLOYMENT
                  (optional AZURE_OPENAI_API_VERSION)
  * OpenAI or any OpenAI-compatible server: OPENAI_API_KEY
                  (optional OPENAI_BASE_URL, OPENAI_MODEL)

With neither set, the API answers extractively from the retrieved passages.
"""

from __future__ import annotations

import logging
import os

import httpx

from .retrieval import Passage

log = logging.getLogger("portfolio.llm")

SYSTEM_PROMPT = """You answer questions from visitors to {name}'s portfolio website.
{name} is a {role}. Answer ONLY from the context passages below. If the context
does not contain the answer, say you don't know and suggest using the contact
form. Speak about {name} in the third person. Keep answers under 90 words,
plain text, no markdown headings. Never invent employers, dates, metrics or links.

Context:
{context}"""


def provider() -> str | None:
    if all(os.getenv(k) for k in ("AZURE_OPENAI_ENDPOINT", "AZURE_OPENAI_API_KEY", "AZURE_OPENAI_DEPLOYMENT")):
        return "azure"
    if os.getenv("OPENAI_API_KEY"):
        return "openai"
    return None


def _request(messages: list[dict]) -> tuple[str, dict, dict]:
    if provider() == "azure":
        endpoint = os.environ["AZURE_OPENAI_ENDPOINT"].rstrip("/")
        deployment = os.environ["AZURE_OPENAI_DEPLOYMENT"]
        version = os.getenv("AZURE_OPENAI_API_VERSION", "2024-10-21")
        url = f"{endpoint}/openai/deployments/{deployment}/chat/completions?api-version={version}"
        headers = {"api-key": os.environ["AZURE_OPENAI_API_KEY"]}
        body = {"messages": messages, "temperature": 0.2, "max_tokens": 300}
    else:
        base = os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1").rstrip("/")
        url = f"{base}/chat/completions"
        headers = {"Authorization": f"Bearer {os.environ['OPENAI_API_KEY']}"}
        body = {
            "model": os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
            "messages": messages,
            "temperature": 0.2,
            "max_tokens": 300,
        }
    return url, headers, body


async def generate(question: str, passages: list[Passage], name: str, role: str) -> str | None:
    """Return a grounded answer, or None if no provider is configured or the call fails."""
    if not provider():
        return None
    context = "\n\n".join(f"[{p.title}]\n{p.text}" for p in passages)
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT.format(name=name, role=role, context=context)},
        {"role": "user", "content": question},
    ]
    url, headers, body = _request(messages)
    try:
        async with httpx.AsyncClient(timeout=20) as client:
            res = await client.post(url, headers=headers, json=body)
            res.raise_for_status()
            return res.json()["choices"][0]["message"]["content"].strip()
    except Exception as exc:  # network, auth, quota, schema — fall back to extractive
        log.warning("LLM call failed, falling back to extractive answer: %s", exc)
        return None
