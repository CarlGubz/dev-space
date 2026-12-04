import pytest
import respx
from fastapi.testclient import TestClient
from httpx import Response

from api.index import app

client = TestClient(app)


@pytest.fixture(autouse=True)
def _no_llm(monkeypatch):
    for key in ("OPENAI_API_KEY", "AZURE_OPENAI_ENDPOINT", "AZURE_OPENAI_API_KEY",
                "AZURE_OPENAI_DEPLOYMENT", "CONTACT_WEBHOOK_URL"):
        monkeypatch.delenv(key, raising=False)


def test_health():
    r = client.get("/api/py/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"
    assert r.json()["llm"] == "none"


def test_portfolio_uses_camel_case():
    r = client.get("/api/py/portfolio")
    assert r.status_code == 200
    body = r.json()
    assert "longSummary" in body["profile"]
    assert len(body["projects"]) >= 3


def test_project_filters():
    r = client.get("/api/py/projects", params={"tech": "FastAPI"})
    assert r.status_code == 200
    assert all("fastapi" in [s.lower() for s in p["stack"]] for p in r.json())
    r = client.get("/api/py/projects", params={"featured": True})
    assert all(p["featured"] for p in r.json())


def test_project_by_slug_and_404():
    assert client.get("/api/py/projects/gearhead-one").json()["title"] == "Gearhead One"
    assert client.get("/api/py/projects/nope").status_code == 404


@pytest.mark.parametrize(
    "question,expected",
    [
        ("Tell me about the FEA project", "project:prepomax-web"),
        ("What CAD work has he done?", "project:gearhead-one"),
        ("Does he know RAG and fine-tuning?", "capability:ai"),
        ("hangtag OCR", "project:hangtag-sku-extractor"),
        ("jenkins", "project:jenkins-pipelines"),
    ],
)
def test_ask_retrieves_relevant_source(question, expected):
    r = client.post("/api/py/ask", json={"question": question})
    assert r.status_code == 200
    body = r.json()
    assert body["mode"] == "extractive"
    assert body["sources"][0]["id"] == expected
    assert body["answer"]


def test_ask_stack_lookup_lists_all_matching_projects():
    r = client.post("/api/py/ask", json={"question": "Which projects use FastAPI?"})
    body = r.json()
    ids = {s["id"] for s in body["sources"]}
    assert {"project:prepomax-web", "project:hangtag-sku-extractor", "project:sync", "project:portfolio"} == ids
    assert body["answer"].startswith("4 projects use FastAPI")


def test_ask_stack_lookup_needs_intent():
    r = client.post("/api/py/ask", json={"question": "How was the FEA web app built?"})
    assert r.json()["sources"][0]["id"] == "project:prepomax-web"


def test_ask_no_match():
    r = client.post("/api/py/ask", json={"question": "zzqx flurb"})
    assert r.status_code == 200
    assert r.json()["sources"] == []


def test_ask_validation():
    assert client.post("/api/py/ask", json={"question": " "}).status_code == 422


@respx.mock
def test_ask_uses_openai_when_configured(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "test")
    respx.post("https://api.openai.com/v1/chat/completions").mock(
        return_value=Response(200, json={"choices": [{"message": {"content": "Grounded answer."}}]})
    )
    r = client.post("/api/py/ask", json={"question": "What is Gearhead One?"})
    assert r.json() == {**r.json(), "answer": "Grounded answer.", "mode": "llm"}


@respx.mock
def test_ask_falls_back_when_llm_fails(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "test")
    respx.post("https://api.openai.com/v1/chat/completions").mock(return_value=Response(500))
    r = client.post("/api/py/ask", json={"question": "What is Gearhead One?"})
    assert r.json()["mode"] == "extractive"


def test_contact_without_webhook():
    r = client.post(
        "/api/py/contact",
        json={"name": "Ada", "email": "ada@example.com", "message": "Hello there, let's talk."},
        headers={"x-forwarded-for": "10.0.0.1"},
    )
    assert r.status_code == 200
    assert r.json()["delivered"] is False


def test_contact_rejects_bad_email():
    r = client.post(
        "/api/py/contact",
        json={"name": "Ada", "email": "nope", "message": "Hello there, let's talk."},
        headers={"x-forwarded-for": "10.0.0.2"},
    )
    assert r.status_code == 422


@respx.mock
def test_contact_forwards_to_webhook(monkeypatch):
    monkeypatch.setenv("CONTACT_WEBHOOK_URL", "https://hooks.example.com/x")
    route = respx.post("https://hooks.example.com/x").mock(return_value=Response(204))
    r = client.post(
        "/api/py/contact",
        json={"name": "Ada", "email": "ada@example.com", "message": "Hello there, let's talk."},
        headers={"x-forwarded-for": "10.0.0.3"},
    )
    assert r.json()["delivered"] is True
    assert route.called


def test_contact_rate_limited():
    payload = {"name": "Ada", "email": "ada@example.com", "message": "Hello there, let's talk."}
    headers = {"x-forwarded-for": "10.0.0.9"}
    codes = [client.post("/api/py/contact", json=payload, headers=headers).status_code for _ in range(4)]
    assert codes[-1] == 429
