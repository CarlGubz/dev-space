"""Pydantic models for portfolio content and API payloads."""

from __future__ import annotations

import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class _Camel(BaseModel):
    """Accept camelCase JSON keys (shared with the TypeScript front end)."""

    model_config = ConfigDict(populate_by_name=True, extra="ignore")


# --------------------------------------------------------------------------- #
# Content
# --------------------------------------------------------------------------- #
class Link(_Camel):
    label: str
    url: str


class Profile(_Camel):
    name: str
    handle: str
    role: str
    location: str
    summary: str
    long_summary: str = Field(alias="longSummary")
    years_experience: int = Field(alias="yearsExperience")
    availability: str
    email: str
    links: list[Link] = []


class Capability(_Camel):
    id: str
    title: str
    body: str
    items: list[str]


class Certification(_Camel):
    name: str
    status: str


ProjectStatus = Literal["Shipped", "In progress", "Learning"]


class Project(_Camel):
    slug: str
    title: str
    tagline: str
    description: str
    highlights: list[str] = []
    stack: list[str] = []
    domains: list[str] = []
    status: ProjectStatus
    featured: bool = False
    repo: str | None = None
    demo: str | None = None
    year: int


class Portfolio(_Camel):
    profile: Profile
    capabilities: list[Capability]
    certifications: list[Certification] = []
    projects: list[Project]


# --------------------------------------------------------------------------- #
# Requests / responses
# --------------------------------------------------------------------------- #
class AskRequest(BaseModel):
    question: str = Field(min_length=2, max_length=500)

    @field_validator("question")
    @classmethod
    def _strip(cls, v: str) -> str:
        v = v.strip()
        if len(v) < 2:
            raise ValueError("Ask a question of at least two characters.")
        return v


class Source(BaseModel):
    id: str
    title: str
    kind: Literal["profile", "capability", "project", "certification"]
    score: float


class AskResponse(BaseModel):
    answer: str
    sources: list[Source]
    mode: Literal["llm", "extractive"]


EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class ContactRequest(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    email: str = Field(max_length=254)
    message: str = Field(min_length=10, max_length=4000)
    # Honeypot: real visitors never see or fill this field.
    website: str | None = Field(default=None, max_length=200)

    @field_validator("email")
    @classmethod
    def _email(cls, v: str) -> str:
        v = v.strip()
        if not EMAIL_RE.match(v):
            raise ValueError("Enter an email address like name@example.com.")
        return v

    @field_validator("name", "message")
    @classmethod
    def _trim(cls, v: str) -> str:
        return v.strip()


class ContactResponse(BaseModel):
    ok: bool
    delivered: bool
    detail: str
