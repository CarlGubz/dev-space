"""A tiny, dependency-free BM25 retriever over the portfolio content.

The corpus is a few dozen short passages, so an in-memory index built on cold
start is faster and cheaper than a vector database, and it runs comfortably
inside a serverless function.
"""

from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass, field
from functools import lru_cache

from .content import load_portfolio
from .models import Portfolio

TOKEN_RE = re.compile(r"[a-z0-9]+(?:[.+#][a-z0-9]+)*")

STOPWORDS = frozenset(
    """a an and are as at be by can carl do does for from has have he his how i
    in is it its me my of on or so tell that the their them this to was what
    when where which who why will with you your about any did there were
    project projects use uses used using built build work worked know"""
    .split()
)

# Lightweight query expansion: map common phrasings onto words in the content.
SYNONYMS: dict[str, tuple[str, ...]] = {
    "ai": ("rag", "llm", "agentic", "fine", "tuning"),
    "ml": ("ai", "fine", "tuning"),
    "llm": ("llms", "rag", "fine", "tuning"),
    "backend": ("fastapi", "api", "python", "server"),
    "frontend": ("react", "typescript", "next.js"),
    "cad": ("cae", "cam", "gearhead"),
    "fea": ("calculix", "prepomax", "finite", "element"),
    "devops": ("ci", "cd", "jenkins", "docker"),
    "cicd": ("jenkins", "pipelines"),
    "dotnet": ("net", "asp.net", "c#"),
    "database": ("postgresql",),
    "postgres": ("postgresql",),
    "cloud": ("azure", "oracle", "vercel"),
    "experience": ("years", "engineering"),
    "hire": ("open", "roles", "availability"),
    "contact": ("email", "github", "linkedin"),
    "ocr": ("hangtag", "sku", "pdf"),
    "certified": ("certification",),
    "certifications": ("certification",),
    "certs": ("certification",),
}


def tokenize(text: str) -> list[str]:
    return [t for t in TOKEN_RE.findall(text.lower()) if t not in STOPWORDS]


@dataclass
class Passage:
    id: str
    kind: str
    title: str
    text: str
    answer: str  # A short, self-contained sentence or two used in extractive mode.
    tokens: list[str] = field(default_factory=list)


def build_passages(p: Portfolio) -> list[Passage]:
    out: list[Passage] = []
    prof = p.profile
    out.append(
        Passage(
            id="profile",
            kind="profile",
            title=f"{prof.name}, {prof.role}",
            text=" ".join(
                [prof.name, prof.role, prof.location, prof.summary, prof.long_summary,
                 prof.availability, f"{prof.years_experience} years experience"]
            ),
            answer=f"{prof.long_summary} Currently: {prof.availability.lower()}.",
        )
    )
    out.append(
        Passage(
            id="contact",
            kind="profile",
            title="Contact",
            text="contact email reach hire " + prof.email + " "
            + " ".join(f"{l.label} {l.url}" for l in prof.links),
            answer=f"You can reach {prof.name} at {prof.email}, or use the contact form at the bottom of this page. "
            + "Links: " + ", ".join(f"{l.label} ({l.url})" for l in prof.links) + ".",
        )
    )
    for c in p.capabilities:
        out.append(
            Passage(
                id=f"capability:{c.id}",
                kind="capability",
                title=c.title,
                text=f"{c.title} {c.title} {c.body} {' '.join(c.items)}",
                answer=f"{c.title}: {c.body} Tools: {', '.join(c.items)}.",
            )
        )
    for cert in p.certifications:
        out.append(
            Passage(
                id=f"cert:{cert.name}",
                kind="certification",
                title=cert.name,
                text=f"certification certificate exam microsoft {cert.name} {cert.status}",
                answer=f"Certification: {cert.name} ({cert.status.lower()}).",
            )
        )
    for pr in p.projects:
        out.append(
            Passage(
                id=f"project:{pr.slug}",
                kind="project",
                # Title is repeated in `text` to give it extra weight.
                title=pr.title,
                text=" ".join(
                    [pr.title, pr.title, pr.tagline, pr.description, " ".join(pr.highlights),
                     " ".join(pr.stack), " ".join(pr.domains), pr.status, "project"]
                ),
                answer=f"{pr.title} ({pr.status.lower()}): {pr.tagline} "
                + _first_sentences(pr.description, 2)
                + (f" Stack: {', '.join(pr.stack)}." if pr.stack else ""),
            )
        )
    for psg in out:
        psg.tokens = tokenize(psg.text)
    return out


def _first_sentences(text: str, n: int) -> str:
    parts = re.split(r"(?<=[.!?])\s+", text.strip())
    return " ".join(parts[:n])


class BM25Index:
    def __init__(self, passages: list[Passage], k1: float = 1.4, b: float = 0.75):
        self.passages = passages
        self.k1, self.b = k1, b
        self.tfs = [Counter(p.tokens) for p in passages]
        self.lens = [len(p.tokens) for p in passages]
        self.avgdl = sum(self.lens) / max(len(self.lens), 1)
        df: Counter[str] = Counter()
        for tf in self.tfs:
            df.update(tf.keys())
        n = len(passages)
        self.idf = {t: math.log(1 + (n - d + 0.5) / (d + 0.5)) for t, d in df.items()}

    def search(self, query: str, k: int = 3) -> list[tuple[Passage, float]]:
        terms = tokenize(query)
        expanded: list[str] = list(terms)
        for t in terms:
            expanded.extend(SYNONYMS.get(t, ()))
        if not expanded:
            return []
        scored: list[tuple[Passage, float]] = []
        for i, psg in enumerate(self.passages):
            tf, dl = self.tfs[i], self.lens[i]
            score = 0.0
            for t in expanded:
                f = tf.get(t)
                if not f:
                    continue
                # Original query terms count fully; synonyms count half.
                weight = 1.0 if t in terms else 0.5
                denom = f + self.k1 * (1 - self.b + self.b * dl / self.avgdl)
                score += weight * self.idf[t] * f * (self.k1 + 1) / denom
            if score > 0:
                scored.append((psg, score))
        scored.sort(key=lambda x: x[1], reverse=True)
        return scored[:k]


@lru_cache(maxsize=1)
def get_index() -> BM25Index:
    return BM25Index(build_passages(load_portfolio()))


LOOKUP_INTENT = re.compile(
    r"\b(which|what|any)\b.*\b(projects?|apps?)\b|\bbuilt with\b|\bwritten in\b|\b(using|uses?)\b",
    re.IGNORECASE,
)


def stack_lookup(question: str) -> tuple[str, list[str]] | None:
    """Structured route for "which projects use X?" style questions.

    Returns (stack item, [project slugs]) when the question names a technology
    from a project's stack, preferring the most specific (longest) match.
    """
    if not LOOKUP_INTENT.search(question):
        return None
    q_tokens = set(TOKEN_RE.findall(question.lower()))
    best: tuple[str, list[str]] | None = None
    seen: dict[str, str] = {}
    for pr in load_portfolio().projects:
        for item in pr.stack:
            seen.setdefault(item.lower(), item)
    for key, label in seen.items():
        item_tokens = TOKEN_RE.findall(key)
        if not item_tokens or not all(t in q_tokens for t in item_tokens):
            continue
        slugs = [p.slug for p in load_portfolio().projects if key in (s.lower() for s in p.stack)]
        if best is None or len(key) > len(best[0]):
            best = (label, slugs)
    return best
