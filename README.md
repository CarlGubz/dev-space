# Carl — Full Stack AI Engineer portfolio

A personal portfolio built with **Next.js** (front end) and **FastAPI** (Python back end), deployable to **Vercel** with one click or to **GitHub Pages** as a static site.

The hero of the page is a working retrieval demo: visitors type a question ("Which projects use FastAPI?", "Does he work with RAG?") and a FastAPI endpoint retrieves the most relevant passages from the portfolio with BM25, then answers from them, optionally handing off to OpenAI or Azure OpenAI for a generated, source-grounded answer. Every answer shows its sources and their relevance scores.

The visual design borrows from engineering drawings, a nod to the CAD/CAE/FEA rebuilds in the project list: drafting-film paper with a faint grid, blue-pencil links, redline status marks for work in progress, and a drawing title block as the footer.

---

## Contents

- [Features](#features)
- [Tech stack](#tech-stack)
- [Project structure](#project-structure)
- [How it works](#how-it-works)
- [Getting started](#getting-started)
- [Editing your content](#editing-your-content)
- [Configuration](#configuration)
- [API reference](#api-reference)
- [Deploying to Vercel](#deploying-to-vercel)
- [Deploying to GitHub Pages](#deploying-to-github-pages)
- [Testing & CI](#testing--ci)
- [Customising the design](#customising-the-design)
- [Troubleshooting](#troubleshooting)
- [Roadmap ideas](#roadmap-ideas)

---

## Features

| Area | What you get |
| --- | --- |
| **Ask about my work** | `POST /api/py/ask`: BM25 retrieval over your content, a structured route for "which projects use X?" questions, optional LLM generation (OpenAI, Azure OpenAI or any OpenAI-compatible server), and graceful fallback to extractive answers. |
| **Project cards** | Featured projects take a wider card with full description and highlights; filter by area (Web, AI / ML, Engineering software, DevOps); status marks for *Shipped*, *In progress* and *Learning*; deep links (`/#gearhead-one`) highlight the card. |
| **Contact form** | Validated by Pydantic, forwarded to a Discord or Slack webhook, honeypot spam trap, per-IP rate limiting, and a `mailto:` fallback when no API is available. |
| **One content file** | `api/data/portfolio.json` feeds both the rendered pages and the API. Edit once. |
| **Two deploy targets** | Vercel (Next.js + Python serverless function) or GitHub Pages (static export with in-browser retrieval). |
| **Quality floor** | Static prerendering, responsive down to 360px, keyboard focus styles, skip link, `prefers-reduced-motion` respected, typed end to end, 19 API tests, CI on every push. |

## Tech stack

**Front end**
- [Next.js 16](https://nextjs.org/) (App Router, React 19, TypeScript)
- Plain CSS with design tokens, with no UI framework to fight
- [Archivo](https://fonts.google.com/specimen/Archivo) variable font (weight + width axes) and IBM Plex Mono, self-hosted via Fontsource

**Back end**
- [FastAPI](https://fastapi.tiangolo.com/) + Pydantic v2
- [httpx](https://www.python-httpx.org/) for LLM and webhook calls
- Dependency-free BM25 retriever (no vector DB, no embedding API)

**Tooling**
- pytest + respx for API tests
- GitHub Actions for CI and GitHub Pages deployment
- Vercel for hosting (Node + Python runtimes in one project)

## Project structure

```
portfolio/
├── api/                          # FastAPI back end (Vercel Python function)
│   ├── index.py                  # App + routes, mounted at /api/py/*
│   ├── data/
│   │   └── portfolio.json        # ← ALL site content lives here
│   └── _lib/                     # "_" prefix = not deployed as separate functions
│       ├── content.py            # Loads + validates portfolio.json
│       ├── models.py             # Pydantic models (content + request/response)
│       ├── retrieval.py          # BM25 index, query expansion, stack lookup
│       ├── llm.py                # Optional OpenAI / Azure OpenAI generation
│       └── ratelimit.py          # Best-effort in-memory rate limiter
├── app/                          # Next.js App Router
│   ├── layout.tsx                # Fonts, metadata, skip link
│   ├── page.tsx                  # The page (server component, prerendered)
│   ├── globals.css               # Design tokens + all styles
│   └── icon.svg                  # Favicon
├── components/
│   ├── AskPanel.tsx              # Retrieval demo (client component)
│   ├── WorkGrid.tsx              # Filterable project cards (client component)
│   └── ContactForm.tsx           # Contact form (client component)
├── lib/
│   ├── content.ts                # Types + import of portfolio.json
│   ├── api.ts                    # Fetch helpers with offline fallbacks
│   └── localRetrieval.ts         # In-browser port of the retriever (static hosting)
├── tests/
│   └── test_api.py               # API tests
├── .github/workflows/
│   ├── ci.yml                    # Tests, typecheck, build
│   └── deploy-pages.yml          # Static export → GitHub Pages
├── next.config.ts                # Rewrites (Vercel) or static export (Pages)
├── vercel.json                   # Python function bundling settings
├── requirements.txt              # Runtime Python deps (installed by Vercel)
├── requirements-dev.txt          # + uvicorn, pytest, respx
├── package.json
└── .env.example
```

## How it works

```
                    ┌──────────────────────── Vercel ─────────────────────────┐
 Browser ──GET /──▶ │ Next.js (prerendered HTML, reads portfolio.json at build)│
    │               │                                                          │
    └─POST /api/py/ask, /api/py/contact ──▶ rewrite ──▶ api/index.py (FastAPI) │
                    │                                   │  ├─ BM25 retrieval   │
                    │                                   │  ├─ OpenAI / Azure ──┼──▶ LLM (optional)
                    │                                   │  └─ webhook ─────────┼──▶ Discord / Slack
                    └──────────────────────────────────────────────────────────┘
```

**Single source of truth.** `api/data/portfolio.json` is imported by `lib/content.ts` at build time (so the page is fully static and fast) and loaded by `api/_lib/content.py` at runtime (so the API serves the same data). Pydantic validates it on load: a typo in a project's `status` fails loudly instead of rendering wrong.

**Routing.** Every API route lives under `/api/py/*`. `next.config.ts` rewrites that prefix to:

| Environment | Destination |
| --- | --- |
| `npm run dev` | `http://127.0.0.1:8000` (local uvicorn) |
| `next start` / self-host | `API_PROXY_URL` |
| Vercel production | `api/index.py` (Python serverless function) |
| GitHub Pages | nothing: static export; the browser falls back (see below) |

**The ask pipeline** (`POST /api/py/ask`):

1. **Structured route.** If the question asks which projects use a technology ("Which projects use FastAPI?", "What has he built with Python?"), it's answered from project stacks directly, listing *every* match. Pure similarity search can't guarantee that.
2. **Retrieval route.** Otherwise the question is tokenised, expanded with a small synonym table (`fea → calculix, prepomax`, `devops → jenkins, docker`, …) and scored against ~15 passages (profile, contact, capabilities, certifications, one per project) with BM25. Synonym hits count half.
3. **Generation (optional).** If an LLM is configured, the top passages become the context for a system prompt that forbids inventing facts. If the call fails (timeout, quota, bad key), the API falls back to step 4. Visitors never see an error because of the LLM.
4. **Extractive answer.** The best passage's prepared summary, plus related projects.

The response always includes `sources` with BM25 scores, which the panel draws as dimension lines.

**Offline fallback.** `lib/localRetrieval.ts` is a TypeScript port of the same retriever. If the API is unreachable (GitHub Pages, front end running without the back end), the panel answers in the browser and says so.

## Getting started

### Prerequisites

- Node.js **20.9+** (22 recommended)
- Python **3.10+** (3.12 recommended)

### Install

```bash
git clone https://github.com/CarlGubz/portfolio.git
cd portfolio

# Front end
npm install

# Back end (a virtual environment is recommended)
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt

# Optional: local environment variables
cp .env.example .env.local
```

### Run

```bash
npm run dev
```

This starts both processes with `concurrently`:

| Process | URL |
| --- | --- |
| Next.js | http://localhost:3000 |
| FastAPI | http://127.0.0.1:8000 |
| API docs (Swagger UI) | http://localhost:3000/api/py/docs |

Run them separately if you prefer: `npm run dev:web` and `npm run dev:api`.

> **Windows note:** `npm run dev:api` calls `python`. If your interpreter is `py` or lives in the venv, activate the venv first or edit the script.

## Editing your content

Everything on the page comes from **`api/data/portfolio.json`**. After editing, restart `npm run dev:api` (the API caches the file) — the front end hot-reloads.

### Profile

```jsonc
"profile": {
  "name": "Carl",                     // big hero name + masthead
  "handle": "CarlGubz",               // title block "Drawn by"
  "role": "Full Stack AI Engineer",
  "location": "Philippines (UTC+8)",
  "summary": "…",                     // hero paragraph + meta description
  "longSummary": "…",                 // "What I work on" intro + Ask answers
  "yearsExperience": 3,
  "availability": "Open to AI engineer roles",
  "email": "hello@example.com",       // ← replace
  "links": [
    { "label": "GitHub",   "url": "https://github.com/CarlGubz" },
    { "label": "LinkedIn", "url": "https://www.linkedin.com/in/your-handle" }  // ← replace
  ]
}
```

To add a résumé, put `resume.pdf` in a `public/` folder and add `{ "label": "Résumé", "url": "/resume.pdf" }` to `links`. Site-relative links get the GitHub Pages base path automatically.

### Projects

```jsonc
{
  "slug": "gearhead-one",            // URL anchor: /#gearhead-one — keep unique
  "title": "Gearhead One",
  "tagline": "One sentence on what it does.",
  "description": "A paragraph. Shown on featured cards and used by the Ask panel.",
  "highlights": ["Short outcome-focused bullets"],
  "stack": ["Python", "FastAPI"],    // tags; also powers "which projects use X?"
  "domains": ["Web", "AI / ML"],     // filter buttons are generated from these
  "status": "Shipped",               // "Shipped" | "In progress" | "Learning"
  "featured": true,                  // wide card, full description, sorted first
  "repo": "https://github.com/…",   // or null — shows "View code"
  "demo": null,                      // or a URL — shows "Open live demo"
  "year": 2026
}
```

**Card layout tips:** featured cards span two of three columns, and the grid packs smaller cards into the gaps. Two featured projects plus a multiple of three regular ones gives the tidiest layout, but any mix works.

### Capabilities and certifications

`capabilities` renders as the three-column "What I work on" section. `certifications` renders below it; the `status` text (for example "Preparing", "Certified 2026") is shown beside the name.

> **Review before publishing.** The starter content was written from what I knew about your projects. Check every description, replace the placeholder email and LinkedIn URL, and add `repo`/`demo` links for projects you want people to open.

## Configuration

All variables are optional. Copy `.env.example` to `.env.local` for local development; set them in the Vercel dashboard (**Project → Settings → Environment Variables**) for production.

| Variable | Where | Purpose |
| --- | --- | --- |
| `NEXT_PUBLIC_SITE_URL` | build | Canonical URL for Open Graph metadata. |
| `NEXT_PUBLIC_API_BASE` | build | API base URL. Default `/api/py` (same origin). Set it when the front end and API are on different hosts. |
| `NEXT_PUBLIC_BASE_PATH` | build | GitHub Pages project-site prefix, e.g. `/portfolio`. Set automatically by the Pages workflow. |
| `API_PROXY_URL` | build/runtime | Rewrite target for `/api/py/*` with `next start` or self-hosting. |
| `CORS_ORIGINS` | API | Comma-separated origins allowed to call the API cross-origin. |
| `CONTACT_WEBHOOK_URL` | API | Discord or Slack incoming webhook for the contact form. Without it, messages are logged in the function logs. |
| `OPENAI_API_KEY` | API | Enables LLM answers via OpenAI. |
| `OPENAI_BASE_URL` | API | Any OpenAI-compatible endpoint (Ollama, vLLM, LM Studio, Groq…). |
| `OPENAI_MODEL` | API | Default `gpt-4o-mini`. |
| `AZURE_OPENAI_ENDPOINT` / `_API_KEY` / `_DEPLOYMENT` | API | Enables Azure OpenAI (takes priority over OpenAI when all three are set). |
| `AZURE_OPENAI_API_VERSION` | API | Default `2024-10-21`. |

### Setting up the contact webhook

- **Discord:** Server Settings → Integrations → Webhooks → New Webhook → Copy URL.
- **Slack:** create an app → Incoming Webhooks → Add New Webhook to Workspace → copy URL.

The API sends `{"content": …, "text": …}`. Discord reads `content` and Slack reads `text`, so the same URL format works for both.

## API reference

Interactive docs: **`/api/py/docs`**. OpenAPI schema: `/api/py/openapi.json`.

| Method | Path | Description |
| --- | --- | --- |
| `GET` | `/api/py/health` | Status, configured LLM provider, server time. |
| `GET` | `/api/py/portfolio` | Entire content file (camelCase). |
| `GET` | `/api/py/profile` | Profile only. |
| `GET` | `/api/py/capabilities` | Capability groups. |
| `GET` | `/api/py/projects` | Projects. Query: `domain`, `status`, `tech`, `featured`. |
| `GET` | `/api/py/projects/{slug}` | One project, or 404. |
| `POST` | `/api/py/ask` | `{ "question": "…" }` → `{ answer, sources[], mode }`. 20 requests/min/IP. |
| `POST` | `/api/py/contact` | `{ name, email, message }` → `{ ok, delivered, detail }`. 3 requests/10 min/IP. |

Examples:

```bash
curl "http://localhost:3000/api/py/projects?tech=FastAPI"

curl -X POST http://localhost:3000/api/py/ask \
  -H "Content-Type: application/json" \
  -d '{"question": "Which projects use FastAPI?"}'
```

```json
{
  "answer": "4 projects use FastAPI: Sync, This portfolio, PrePoMax for the web and Hangtag SKU extractor.",
  "sources": [
    { "id": "project:sync", "title": "Sync", "kind": "project", "score": 1.62 },
    { "id": "project:portfolio", "title": "This portfolio", "kind": "project", "score": 1.46 }
  ],
  "mode": "extractive"
}
```

`mode` is `"llm"` when an LLM produced the answer, `"extractive"` when the API quoted a passage, and `"browser"` (front end only) when the API was unreachable.

## Deploying to Vercel

Recommended: you get the full site, including the live API.

1. Push the repository to GitHub.
2. In Vercel: **Add New → Project → Import** the repository. The Next.js framework is detected automatically; leave build settings as default.
3. (Optional) add environment variables: `CONTACT_WEBHOOK_URL`, an LLM key, `NEXT_PUBLIC_SITE_URL`.
4. Deploy.

Vercel builds the Next.js app and, because `api/index.py` and `requirements.txt` exist, deploys FastAPI as a Python serverless function. `vercel.json` makes sure the `_lib` package and `data/portfolio.json` are bundled with it and that front-end files are not.

Check the deployment:

```bash
curl https://<your-project>.vercel.app/api/py/health
```

**CLI alternative:**

```bash
npm i -g vercel
vercel          # preview
vercel --prod   # production
```

## Deploying to GitHub Pages

GitHub Pages serves static files only, so there's no Python runtime. The site still works fully:

- the Ask panel answers in the browser with the TypeScript retriever (no LLM);
- the contact form shows an error that points to your email address.

Steps:

1. Push to GitHub.
2. **Settings → Pages → Build and deployment → Source: GitHub Actions.**
3. Push to `main` (or run the *Deploy to GitHub Pages* workflow manually).

The workflow builds with `STATIC_EXPORT=true`, sets the base path for you (`/<repo>` for project sites, empty for a `<user>.github.io` repository), and publishes `out/`.

**Best of both:** deploy the API to Vercel, then on GitHub add a repository variable (**Settings → Secrets and variables → Actions → Variables**) `NEXT_PUBLIC_API_BASE=https://<your-project>.vercel.app/api/py`, and set `CORS_ORIGINS=https://<user>.github.io` on Vercel. The Pages site then uses the live API.

Build the static site locally:

```bash
npm run build:static            # → ./out
npx serve out                   # preview
```

## Testing & CI

```bash
npm run test:api     # 19 pytest tests: routes, filters, retrieval quality, LLM + fallback, contact, rate limits
npm run typecheck    # tsc --noEmit
npm run build        # production build
```

Retrieval quality has its own tests: each sample question must rank the right passage first. If you change content or the synonym table, add a case to `test_ask_retrieves_relevant_source` so regressions show up in CI.

`.github/workflows/ci.yml` runs the API tests and the type-check + build on every push and pull request.

## Customising the design

All design decisions are tokens at the top of `app/globals.css`:

```css
--film:    #e6ebef;  /* page (drafting film) */
--sheet:   #f6f8f9;  /* cards, panels */
--ink:     #14222f;  /* text, borders, primary buttons */
--ink-2:   #4a5b69;  /* secondary text */
--rule:    #c3cdd5;  /* hairlines */
--pencil:  #0b6e8c;  /* links, focus, selected filters, shipped status */
--redline: #c13a28;  /* in-progress status only */
```

Typography uses one family on two axes: **Archivo** stretched to 125% width for the name and headings, compressed to 72% for the role line, and normal width for body text. Change the hero contrast with `font-stretch` on `.hero__name` and `.hero__role`. IBM Plex Mono is reserved for data: relevance scores, dates and the API path.

The page has one intentional motion moment: when an answer arrives, the source-score bars draw in. Everything else is still, and all motion is disabled under `prefers-reduced-motion`.

## Troubleshooting

| Symptom | Fix |
| --- | --- |
| The Ask panel says "Answered in your browser (API offline)" locally | The FastAPI process isn't running. Start it with `npm run dev:api` and check http://127.0.0.1:8000/api/py/health. |
| `/api/py/*` returns a Next.js 404 with `next start` | Production rewrites target Vercel's function. Set `API_PROXY_URL=http://127.0.0.1:8000` before `npm run build` and `next start`. |
| Content edits don't appear in Ask answers | The API caches `portfolio.json`; restart `npm run dev:api` (Vercel redeploys pick it up automatically). |
| GitHub Pages loads without styles | Check the Pages source is *GitHub Actions* (not a branch) so the base path is applied. |
| Vercel function fails with `ModuleNotFoundError: _lib` | Keep `vercel.json` and the `sys.path` line at the top of `api/index.py`. |
| Contact form says delivery isn't configured | Set `CONTACT_WEBHOOK_URL` in Vercel and redeploy. |
| `429 Too many requests` while testing | Rate limits are per IP per warm instance; wait a minute or raise the limits in `api/index.py`. |

## Roadmap ideas

- Stream LLM answers token by token (Server-Sent Events from FastAPI).
- Swap BM25 for hybrid search (embeddings in PostgreSQL + pgvector) once content grows past a few dozen passages.
- Per-project case-study pages (`app/projects/[slug]/page.tsx`) generated from the same JSON.
- Persist contact messages to PostgreSQL alongside the webhook.
- Durable rate limiting with Upstash Redis or the Vercel firewall.
- Dark theme as a "blueprint" variant of the same tokens.

---

Built with Next.js and FastAPI.
