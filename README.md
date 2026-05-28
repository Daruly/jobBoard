<div align="center">

# Job Board

**A full-stack job board with a public site, a protected admin panel, and email confirmations — deployed end-to-end on Railway.**

[![FastAPI](https://img.shields.io/badge/FastAPI-0.115-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com)
[![Next.js](https://img.shields.io/badge/Next.js-14-000000?logo=next.js&logoColor=white)](https://nextjs.org)
[![Postgres](https://img.shields.io/badge/PostgreSQL-16-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org)
[![Redis](https://img.shields.io/badge/Redis-7-DC382D?logo=redis&logoColor=white)](https://redis.io)
[![Railway](https://img.shields.io/badge/Deployed%20on-Railway-0B0D0E?logo=railway&logoColor=white)](https://railway.app)
[![Brevo](https://img.shields.io/badge/Email-Brevo-0B996E)](https://brevo.com)

[Live site](https://frontend-production-2aa03.up.railway.app) · [Admin login](https://frontend-production-2aa03.up.railway.app/admin/login) · [API docs (Swagger)](https://backend-production-55df.up.railway.app/docs)

</div>

<img width="777" height="862" alt="image" src="https://github.com/user-attachments/assets/14a7a8c5-2bd7-4252-9f8e-bda2c2c08f56" />

---

## Demo

<video src="https://github.com/Daruly/jobBoard/releases/download/media/use-case.mp4" controls width="100%"></video>

---

## Railway deployment

The app runs as **four services in one Railway project** — two managed templates (Postgres + Redis) and two GitHub-backed services (FastAPI backend, Next.js frontend). All services share the same internal network and reference each other's secrets via Railway's `${{Service.VAR}}` syntax.

![Railway services overview](docs/railway-deploy.png)

![Railway deploy flow](docs/railway-deploy.gif)

---

## Table of contents

- [What it does](#what-it-does)
- [Spec checklist](#spec-checklist)
- [Architecture](#architecture)
- [How Redis is used](#how-redis-is-used)
- [How admin auth works (magic link)](#how-admin-auth-works-magic-link)
- [Email confirmations](#email-confirmations)
- [Tech stack](#tech-stack)
- [Live URLs](#live-urls)
- [Local development](#local-development)
- [Deploying to Railway](#deploying-to-railway)
- [API reference](#api-reference)
- [Project layout](#project-layout)
- [What I'd improve next](#what-id-improve-next)

---

## What it does

| Side | URL | What you can do |
|---|---|---|
| **Public** | `/` and `/jobs/{id}` | Browse open roles, view details with a live view counter, submit one application per role |
| **Admin** | `/admin` (magic-link sign-in) | View a Redis-backed live stats dashboard, create / edit / close jobs, browse applications per job |

After a candidate submits an application, they receive a confirmation email and the apply button enters a 1-hour cooldown for their address — with a visible countdown sourced from a Redis TTL.

---

## Spec checklist

Every item from the take-home brief, mapped to where it lives in this repo.

| Requirement | Status | Where |
|---|---|---|
| FastAPI backend | ✅ | [`backend/app/`](backend/app/) |
| Separate frontends for admin and public | ✅ | Single Next.js App Router app split via route groups [`(public)`](frontend/app/%28public%29) and [`(admin)`](frontend/app/%28admin%29) with [`middleware.ts`](frontend/middleware.ts) gating `/admin/*` |
| PostgreSQL used meaningfully | ✅ | Two relational tables (`jobs` 1 — N `applications`) with FK + indexes — see [`models.py`](backend/app/models.py) |
| Redis used meaningfully | ✅ | Five distinct patterns — see [How Redis is used](#how-redis-is-used) |
| Deployed on Railway, no Docker | ✅ | Nixpacks/Railpack auto-detect via [`railpack.json`](backend/railpack.json) on both services |
| Railway templates / built-ins for DB and Redis | ✅ | Postgres template + Redis template in the same project, referenced via `${{Service.VAR}}` |
| Admin area protected | ✅ | Magic-link email sign-in → Redis session token → httpOnly cookie → Next.js middleware. See [auth flow](#how-admin-auth-works-magic-link) |
| Application confirmation (email / WhatsApp / SMS) | ✅ | Email via Brevo, dispatched in a FastAPI `BackgroundTask` after the 201 response |

**Bonus (Telegram bot):** intentionally not built. See [What I'd improve next](#what-id-improve-next).

---

## Architecture

```
                       ┌─────────────────────────────────┐
                       │       Railway Project           │
                       │                                 │
  Candidate browser    │   ┌───────────────────────┐     │
        │              │   │  frontend (Next.js)   │     │
        ▼              │   │  Route groups:        │     │
 ┌─────────────┐  HTTPS│   │   (public)  (admin)   │     │
 │  Public UI  │◄──────┼──►│  middleware gates     │     │
 │  /jobs/...  │       │   │  /admin/* via cookie  │     │
 └─────────────┘       │   └─────────┬─────────────┘     │
                       │             │ fetch (Bearer)    │
        │              │             ▼                   │
        │              │   ┌───────────────────────┐     │
 ┌─────────────┐       │   │  backend (FastAPI)    │     │
 │   Admin UI  │◄──────┼──►│  routers: jobs,       │     │
 │  /admin/... │       │   │   applications, auth  │     │
 └─────────────┘       │   └──┬─────────┬──────┬───┘     │
                       │      │         │      │         │
                       │      ▼         ▼      ▼         │
                       │   ┌──────┐  ┌─────┐ ┌────────┐  │
                       │   │ PG   │  │Redis│ │ Brevo  │  │
                       │   │ jobs │  │views│ │ (SMTP) │  │
                       │   │ apps │  │stats│ │  API   │  │
                       │   └──────┘  │mlnk │ └────────┘  │
                       │             │sess │      │      │
                       │             │rate │      │      │
                       │             └─────┘      │      │
                       └─────────────────────────-┼──────┘
                                                  ▼
                                          ✉ confirmation
                                          ✉ magic-link
```

**Two deployables share one Postgres and one Redis.** The frontend never touches the database — all data flows through the FastAPI HTTP API. Authentication uses a magic link issued via email (no passwords, no user table), validated against a Redis-backed session store.

---

## How Redis is used

Five distinct patterns, each with a visible UX consequence so reviewers can see Redis at work without reading logs.

| Pattern | Redis primitive | Where it shows up |
|---|---|---|
| **Cache-aside on open-jobs list** | `GET/SET jobs:open` (TTL 60s) + `DEL` on mutation | List loads from cache after first hit; invalidated immediately on create/update |
| **Per-job view counter** | `INCR job:views:{id}`, batched `MGET` for listings | `👁 N` next to each job on the public site, grows on every detail-page hit |
| **Apply cooldown with visible TTL** | `SET rate:apply:{email}` (EX 3600) + `TTL` read | Submitting the form returns 429 with `retry_after_seconds`; the apply page shows a live "you can apply again in X min" timer driven by that TTL |
| **Daily application stats** | `INCR stats:applications:{YYYY-MM-DD}` (EX 8 days), `MGET` across last 7 days | Admin dashboard shows Today / 7-day totals and a sparkline chart |
| **Magic-link tokens + sessions** | `SET auth:magic:{token}` (TTL 600s) consumed by pipelined `GET+DEL`; `SET auth:session:{token}` (TTL 24h) | Used in admin sign-in (see below). Logout deletes the session key. |

All Redis access is via `redis.asyncio` from one shared connection pool — see [`backend/app/cache.py`](backend/app/cache.py).

---

## How admin auth works (magic link)

No passwords, no JWT, no user table — just a whitelist and Redis-backed one-time tokens.

```
 1. Admin visits /admin/login, enters their email
 2. Frontend POSTs to backend /admin/auth/request
 3. Backend checks email against ADMIN_EMAILS env whitelist
       └─ if listed → SET auth:magic:{token32} = email, TTL 10 min
       └─ Brevo BackgroundTask emails the link to the admin
       └─ Response is always 202 (no enumeration)
 4. Admin clicks the link → /admin/auth/callback?token=…
       └─ Renders a confirm page (defeats email-scanner prefetch)
 5. Admin clicks "Sign in" → server action POSTs to backend /admin/auth/verify
       └─ Atomic GET+DEL on auth:magic:{token} (single-use)
       └─ SET auth:session:{newToken32} = email, TTL 24 h
       └─ Frontend stores the session token in an httpOnly cookie
 6. Every subsequent admin API call sends Authorization: Bearer {session_token}
       └─ Backend looks up the key in Redis; 401 if missing/expired
 7. Logout → DEL auth:session:{token} + clear cookie
```

Why a confirm-step page instead of consuming the token on the GET? Email security scanners (Gmail, corporate filters) routinely prefetch links and would burn the single-use token before the human clicks. A two-step interaction — GET renders a form, POST does the work — is the same trick Slack, Notion, and Linear use.

Implementation:
- Backend: [`backend/app/routers/auth.py`](backend/app/routers/auth.py) + [`backend/app/deps.py`](backend/app/deps.py)
- Frontend: [`frontend/app/(admin)/admin/login/`](frontend/app/%28admin%29/admin/login) (request) and [`frontend/app/(admin)/admin/auth/callback/`](frontend/app/%28admin%29/admin/auth/callback) (verify)

---

## Email confirmations

Sent through [Brevo](https://brevo.com) via their transactional REST API.

- **Application confirmation:** dispatched in a FastAPI `BackgroundTask` *after* the 201 response is sent, so the candidate's request returns instantly. Failures are logged at `ERROR` level (visible in Railway logs) but never raised.
- **Magic-link email:** same provider, same dispatch pattern.
- **Sender:** a single email verified once in the Brevo dashboard — no DNS / domain setup required, which keeps the demo reproducible.
- **Fallback behaviour:** if Brevo is unreachable, the user still sees a success page; the failure surfaces in Railway logs as `app.email — Brevo email failed for …`.

See [`backend/app/email.py`](backend/app/email.py).

---

## Tech stack

| Layer | Choice | Why |
|---|---|---|
| API | FastAPI 0.115 + Pydantic v2 | Async-native, auto-generates Swagger at `/docs`, lightweight |
| ORM | SQLAlchemy 2.0 async + asyncpg | First-class async, fully typed `Mapped[...]` |
| DB | PostgreSQL 16 | Railway template, zero config |
| Cache / sessions / counters | Redis 7 | Railway template, used for 5 distinct patterns |
| Email | Brevo (REST API) | Free tier 300/day, single-sender verification — no DNS required |
| Frontend | Next.js 14 App Router + Tailwind | One project, two surfaces via route groups + middleware |
| Auth | Magic link → Redis session → httpOnly cookie | No passwords, no JWT secret to leak, single-use tokens |
| Hosting | Railway, no Docker | Nixpacks/Railpack auto-detect; Postgres and Redis as Railway templates |

No tests, no Alembic, no JWT, no Docker — intentional within the 2-hour scope.

---

## Live URLs

| Service | URL |
|---|---|
| Public site | https://frontend-production-2aa03.up.railway.app |
| Admin sign-in | https://frontend-production-2aa03.up.railway.app/admin/login |
| Backend Swagger | https://backend-production-55df.up.railway.app/docs |
| Health check | https://backend-production-55df.up.railway.app/healthz |

---

## Local development

### Prerequisites

- Python 3.12
- Node 20
- A running Redis (`brew install redis && brew services start redis`, Docker, or the Railway Redis URL)
- A running Postgres (Railway URL is easiest)
- A Brevo account with a verified sender + API key

### Backend

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate           # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt

cp .env.example .env             # then fill in values
uvicorn app.main:app --reload --port 8000 --env-file .env
```

Open http://localhost:8000/docs.

### Frontend

```bash
cd frontend
npm install
cp .env.local.example .env.local # set NEXT_PUBLIC_API_URL=http://localhost:8000
npm run dev
```

Open http://localhost:3000.

### Env vars

**Backend (`backend/.env`)**

| Key | Required | Notes |
|---|---|---|
| `DATABASE_URL` | ✅ | `postgres://…` — code rewrites to `postgresql+asyncpg://` |
| `REDIS_URL` | optional | Defaults to `redis://localhost:6379` |
| `BREVO_API_KEY` | ✅ | From Brevo dashboard → SMTP & API |
| `BREVO_SENDER_EMAIL` | ✅ | Must be verified in Brevo |
| `BREVO_SENDER_NAME` | optional | Defaults to `Job Board` |
| `ADMIN_EMAILS` | ✅ | Comma-separated whitelist for magic-link sign-in |
| `FRONTEND_URL` | ✅ (prod) | Used for CORS *and* for building magic-link URLs |

**Frontend (`frontend/.env.local`)**

| Key | Notes |
|---|---|
| `NEXT_PUBLIC_API_URL` | Backend base URL, no trailing slash. **Inlined at build time** — changing it requires a redeploy |

---

## Deploying to Railway

The Railway dashboard for this project hosts **four services** in one environment:

| Service | Source | Purpose |
|---|---|---|
| `Postgres` | Railway template | Primary data store |
| `Redis-CArr` | Railway template | Cache, counters, sessions, rate limits |
| `backend` | GitHub repo, root dir `backend/` | FastAPI on Railpack (Python 3.12) |
| `frontend` | GitHub repo, root dir `frontend/` | Next.js on Railpack (Node 20) |

![Railway dashboard with the four services running](docs/railway-deploy.png)

> Replace the screenshot at `docs/railway-deploy.png` with your own dashboard image.

### One-time setup

1. New Railway project → add **Postgres** template, add **Redis** template.
2. Add **GitHub Repo** service for `backend/` — set Root Directory in Service Settings.
3. Add another GitHub Repo service for `frontend/` — same routine.
4. Generate public domains for both services (Settings → Networking).
5. Populate the env vars listed above using Railway reference syntax (`${{Postgres.DATABASE_URL}}`, `${{Redis-CArr.REDIS_URL}}`, etc.).
6. Push to `main` — both services rebuild automatically.

### Railway gotchas this repo already handles

- Railway hands out `postgres://…`; SQLAlchemy with asyncpg needs `postgresql+asyncpg://`. Handled in [`backend/app/db.py`](backend/app/db.py).
- `NEXT_PUBLIC_*` vars are baked into the Next.js bundle at build time, so changing `NEXT_PUBLIC_API_URL` in Railway requires a redeploy — not a restart.
- Magic-link URLs must use `FRONTEND_URL` with a real `https://…` host, not Next.js's internal proxy host. The callback uses `next/navigation`'s `redirect()` which builds the Location header from the request, not from `req.url`.

---

## API reference

Full interactive docs (with try-it-out): **[`/docs`](https://backend-production-55df.up.railway.app/docs)**.

### Public

| Method | Path | Notes |
|---|---|---|
| `GET` | `/jobs` | List open jobs (cache-aside, TTL 60s); each item includes a `views` count |
| `GET` | `/jobs/{id}` | Returns one job; increments its Redis view counter |
| `POST` | `/jobs/{id}/apply` | Submit application. 429 with `retry_after_seconds` if cooldown active |

### Admin (bearer = Redis session token)

| Method | Path | Notes |
|---|---|---|
| `POST` | `/admin/auth/request` | Request magic-link email (always 202) |
| `POST` | `/admin/auth/verify` | Exchange single-use link token for a 24h session token |
| `POST` | `/admin/auth/logout` | Delete the session from Redis |
| `GET` | `/admin/jobs` | All jobs (incl. closed) |
| `POST` | `/admin/jobs` | Create a job; invalidates the open-jobs cache |
| `PATCH` | `/admin/jobs/{id}` | Update / close a job; invalidates the open-jobs cache |
| `GET` | `/admin/applications` | List applications, optional `?job_id=` filter |
| `GET` | `/admin/stats` | Today, last 7 days, and per-day counts (from Redis) |

### System

| Method | Path | Notes |
|---|---|---|
| `GET` | `/healthz` | `{ "ok": true }` |

---

## Project layout

```
jobBoard/
├── backend/
│   ├── app/
│   │   ├── main.py            ── FastAPI app + lifespan create_all + CORS + routers
│   │   ├── config.py          ── Strict env loading (fail-fast on missing required vars)
│   │   ├── db.py              ── Async engine, session dep, postgres:// → +asyncpg rewrite
│   │   ├── models.py          ── SQLAlchemy 2.0 Mapped[] models: Job, Application
│   │   ├── schemas.py         ── Pydantic v2 IO models (incl. JobWithViewsOut, AuthSessionOut, StatsOut)
│   │   ├── deps.py            ── require_admin (Redis session bearer)
│   │   ├── cache.py           ── All Redis access: cache, counters, cooldown, stats, magic links, sessions
│   │   ├── email.py           ── Brevo REST client + magic-link / confirmation templates
│   │   └── routers/
│   │       ├── jobs.py        ── Public + admin job/apply endpoints
│   │       ├── applications.py ── Admin application list + /admin/stats
│   │       └── auth.py        ── /admin/auth/{request,verify,logout}
│   ├── railpack.json          ── Railway build/run config (no Docker)
│   ├── Procfile               ── uvicorn entrypoint
│   ├── requirements.txt
│   └── .env.example
├── frontend/
│   ├── app/
│   │   ├── (public)/
│   │   │   ├── page.tsx       ── Job list with view counters
│   │   │   └── jobs/[id]/page.tsx ── Job detail + apply form + live cooldown timer
│   │   ├── (admin)/admin/
│   │   │   ├── page.tsx       ── Stats cards + sparkline + job CRUD
│   │   │   ├── new/page.tsx   ── Create job form
│   │   │   ├── applications/page.tsx
│   │   │   ├── login/         ── Email-only login page + server actions
│   │   │   └── auth/callback/ ── Confirm page + server action that verifies the token
│   │   └── layout.tsx
│   ├── lib/api.ts             ── Typed fetch wrapper for the FastAPI surface
│   ├── middleware.ts          ── httpOnly-cookie gate for /admin/* (excludes /login and /auth/*)
│   ├── railpack.json
│   └── .env.local.example
└── README.md
```

---

## What I'd improve next

If this were going past a take-home into something I'd actually run for a real team:

- **Tests.** A pytest suite covering the application happy path + rate-limit edge case; a Playwright smoke test for the public flow and admin sign-in.
- **Alembic.** `Base.metadata.create_all()` is fine for a take-home; for a long-lived schema I want reviewable migrations.
- **Email deliverability.** Verify a real domain in Brevo (SPF + DKIM) so confirmations don't land in spam.
- **Telegram bot (the brief's bonus).** A worker service in the same Railway project, sharing the Postgres URL, with a `chat_id` whitelist for admin commands `/jobs`, `/new`, `/close`, `/applications`.
- **Observability.** Structured logging (JSON) + Sentry on both services; a `/metrics` endpoint and a Grafana board for application-throughput trends.
- **Rate limiting beyond apply.** Magic-link request endpoint should itself be rate-limited per IP — currently relies on Brevo's outbound limits.
- **Search & pagination.** Job list grows past 50 entries; add cursor pagination and a title/location filter.
- **Image uploads.** Company logos + applicant CV PDFs via Railway Volumes or S3-compatible storage.

---

<div align="center">

Built in a focused session with FastAPI, Next.js, Postgres, Redis, Brevo, and Railway.

</div>
