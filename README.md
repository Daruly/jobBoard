<div align="center">

# Job Board

**A full-stack job board with a public site, a protected admin panel, and email confirmations - deployed end-to-end on Railway.**

[![FastAPI](https://img.shields.io/badge/FastAPI-0.115-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com)
[![Next.js](https://img.shields.io/badge/Next.js-14-000000?logo=next.js&logoColor=white)](https://nextjs.org)
[![Postgres](https://img.shields.io/badge/PostgreSQL-16-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org)
[![Redis](https://img.shields.io/badge/Redis-7-DC382D?logo=redis&logoColor=white)](https://redis.io)
[![Railway](https://img.shields.io/badge/Deployed%20on-Railway-0B0D0E?logo=railway&logoColor=white)](https://railway.app)
[![Brevo](https://img.shields.io/badge/Email-Brevo-0B996E)](https://brevo.com)

[Live site](https://frontend-production-2aa03.up.railway.app) · [Admin login](https://frontend-production-2aa03.up.railway.app/admin/login) · [API docs (Swagger)](https://backend-production-55df.up.railway.app/docs)

</div>

---

## Demo

![Use case demo](docs/show-case.gif)

<p align="center">
  <img width="777" alt="Railway services overview" src="https://github.com/user-attachments/assets/14a7a8c5-2bd7-4252-9f8e-bda2c2c08f56" />
</p>

![Railway deploy flow](docs/railway-deploy.gif)

---

## Table of contents

- [What it does](#what-it-does)
- [Spec checklist](#spec-checklist)
- [Architecture](#architecture)
- [How Redis is used](#how-redis-is-used)
- [How admin auth works (magic link)](#how-admin-auth-works-magic-link)
- [Email confirmations](#email-confirmations)
- [Telegram admin bot](#telegram-admin-bot)
- [Tech stack](#tech-stack)
- [Live URLs](#live-urls)
- [Local development](#local-development)
- [Deploying to Railway](#deploying-to-railway)
- [API reference](#api-reference)
- [What I'd improve next](#what-id-improve-next)

---

## What it does

| Side | URL | What you can do |
|---|---|---|
| **Public** | `/` and `/jobs/{id}` | Browse open roles, view details with a live view counter, submit one application per role |
| **Admin** | `/admin` (magic-link sign-in) | View a Redis-backed live stats dashboard, create / edit / close jobs, browse applications per job |

After a candidate submits an application, they receive a confirmation email and the apply button enters a 1-hour cooldown for their address - with a visible countdown sourced from a Redis TTL.

---

## Spec checklist

Every item from the take-home brief, mapped to where it lives in this repo.

| Requirement | Status | Where |
|---|---|---|
| FastAPI backend | Yes | [`backend/app/`](backend/app/) |
| Separate frontends for admin and public | Yes | Single Next.js App Router app split via route groups [`(public)`](frontend/app/%28public%29) and [`(admin)`](frontend/app/%28admin%29) with [`middleware.ts`](frontend/middleware.ts) gating `/admin/*` |
| PostgreSQL used meaningfully | Yes | Two relational tables (`jobs` 1 - N `applications`) with FK + indexes - see [`models.py`](backend/app/models.py) |
| Redis used meaningfully | Yes | Five distinct patterns - see [How Redis is used](#how-redis-is-used) |
| Deployed on Railway, no Docker | Yes | Nixpacks/Railpack auto-detect via [`railpack.json`](backend/railpack.json) on both services |
| Railway templates / built-ins for DB and Redis | Yes | Postgres template + Redis template in the same project, referenced via `${{Service.VAR}}` |
| Admin area protected | Yes | Magic-link email sign-in → Redis session token → httpOnly cookie → Next.js middleware. See [auth flow](#how-admin-auth-works-magic-link) |
| Application confirmation (email / WhatsApp / SMS) | Yes | Email via Brevo, dispatched in a FastAPI `BackgroundTask` after the 201 response |

**Bonus (Telegram bot):** built as a separate Railway worker. See [Telegram admin bot](#telegram-admin-bot).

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

**Two deployables share one Postgres and one Redis.** The frontend never touches the database - all data flows through the FastAPI HTTP API. Authentication uses a magic link issued via email (no passwords, no user table), validated against a Redis-backed session store.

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

All Redis access is via `redis.asyncio` from one shared connection pool - see [`backend/app/cache.py`](backend/app/cache.py).

---

## How admin auth works (magic link)

There are no passwords and no user accounts. Instead, the admin just enters an email, and a one-time login link is sent to that inbox.

Here is the full flow, step by step:

1. The admin opens `/admin/login` and types their email.
2. The backend checks the email against a small list of allowed admins (the `ADMIN_EMAILS` env variable).
3. If the email is on the list, the backend generates a random token, saves it in Redis for 10 minutes, and emails a link like `/admin/auth/callback?token=...` to the admin.
4. The admin clicks the link, opens a page that says "Sign in to admin", and presses the button.
5. The backend checks the token in Redis. If it is still valid, the token is deleted (so it can only be used once), and a new session token is created with a 24-hour lifetime.
6. The session token is stored in the browser as a secure cookie. Every admin request after that sends this token, and the backend looks it up in Redis to confirm who you are.
7. When the admin clicks "Log out", the session is deleted from Redis and the cookie is cleared.

**Why is there an extra confirmation page after clicking the email link?** Many email providers (Gmail, corporate spam filters) automatically open every link in incoming mail to scan it. If the link logged you in directly, the scanner would use up your one-time token before you ever clicked it. Adding a button click makes sure a real person, not a bot, completes the login. Apps like Slack and Notion do the same thing.

Implementation files:
- Backend: [`backend/app/routers/auth.py`](backend/app/routers/auth.py) and [`backend/app/deps.py`](backend/app/deps.py)
- Frontend: [`frontend/app/(admin)/admin/login/`](frontend/app/%28admin%29/admin/login) (request the link) and [`frontend/app/(admin)/admin/auth/callback/`](frontend/app/%28admin%29/admin/auth/callback) (confirm and sign in)

---

## Email confirmations

Sent through [Brevo](https://brevo.com) via their transactional REST API.

- **Application confirmation:** dispatched in a FastAPI `BackgroundTask` *after* the 201 response is sent, so the candidate's request returns instantly. Failures are logged at `ERROR` level (visible in Railway logs) but never raised.
- **Magic-link email:** same provider, same dispatch pattern.
- **Sender:** a single email verified once in the Brevo dashboard - no DNS / domain setup required, which keeps the demo reproducible.
- **Fallback behaviour:** if Brevo is unreachable, the user still sees a success page; the failure surfaces in Railway logs as `app.email - Brevo email failed for …`.

See [`backend/app/email.py`](backend/app/email.py).

---

## Telegram admin bot

A separate Railway worker (long-polling, no webhook) that lets an admin manage the board from Telegram. Lives in [`backend/app/bot/`](backend/app/bot) and shares the same Postgres and Redis with the API.

**Access** is a hard whitelist: only Telegram user IDs listed in `TELEGRAM_ADMIN_IDS` get any reply. Everyone else is silently dropped (logged at WARN). To find your user ID, message [@userinfobot](https://t.me/userinfobot).

**Usage**

1. Open the bot in Telegram and send `/start`.
2. Use the inline menu or commands:

| Command | What it does |
|---|---|
| `/menu` | Main inline menu |
| `/jobs` | Paginated list of jobs (🟢 open / 🔴 closed). Tap a job to see its card |
| `/stats` | Today and last-7-days application totals with an ASCII bar chart |
| `/cancel` | Exit a create/edit wizard |
| `/help` | Command list |

From a job card you can edit any field, toggle open/closed, view candidates, or delete the job. Creating a job is a three-step wizard (title → location → description → confirm). Every write invalidates the same `jobs:open` cache the web admin uses, so changes appear on the public site instantly.

See [bot architecture in CLAUDE.md](CLAUDE.md#telegram-admin-bot) for implementation details and Railway setup.

---

## Tech stack

| Layer | Choice | Why |
|---|---|---|
| API | FastAPI 0.115 + Pydantic v2 | Async-native, auto-generates Swagger at `/docs`, lightweight |
| ORM | SQLAlchemy 2.0 async + asyncpg | First-class async, fully typed `Mapped[...]` |
| DB | PostgreSQL 16 | Railway template, zero config |
| Cache / sessions / counters | Redis 7 | Railway template, used for 5 distinct patterns |
| Email | Brevo (REST API) | Free tier 300/day, single-sender verification - no DNS required |
| Frontend | Next.js 14 App Router + Tailwind | One project, two surfaces via route groups + middleware |
| Auth | Magic link → Redis session → httpOnly cookie | No passwords, no JWT secret to leak, single-use tokens |
| Hosting | Railway, no Docker | Nixpacks/Railpack auto-detect; Postgres and Redis as Railway templates |

No tests, no Alembic, no JWT, no Docker - intentional within the 2-hour scope.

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
| `DATABASE_URL` | Yes | `postgres://…` - code rewrites to `postgresql+asyncpg://` |
| `REDIS_URL` | optional | Defaults to `redis://localhost:6379` |
| `BREVO_API_KEY` | Yes | From Brevo dashboard → SMTP & API |
| `BREVO_SENDER_EMAIL` | Yes | Must be verified in Brevo |
| `BREVO_SENDER_NAME` | optional | Defaults to `Job Board` |
| `ADMIN_EMAILS` | Yes | Comma-separated whitelist for magic-link sign-in |
| `FRONTEND_URL` | Yes (prod) | Used for CORS *and* for building magic-link URLs |

**Frontend (`frontend/.env.local`)**

| Key | Notes |
|---|---|
| `NEXT_PUBLIC_API_URL` | Backend base URL, no trailing slash. **Inlined at build time** - changing it requires a redeploy |

---

## Deploying to Railway

The Railway dashboard for this project hosts **four services** in one environment:

| Service | Source | Purpose |
|---|---|---|
| `Postgres` | Railway template | Primary data store |
| `Redis-CArr` | Railway template | Cache, counters, sessions, rate limits |
| `backend` | GitHub repo, root dir `backend/` | FastAPI on Railpack (Python 3.12) |
| `frontend` | GitHub repo, root dir `frontend/` | Next.js on Railpack (Node 20) |

### One-time setup

1. New Railway project → add **Postgres** template, add **Redis** template.
2. Add **GitHub Repo** service for `backend/` - set Root Directory in Service Settings.
3. Add another GitHub Repo service for `frontend/` - same routine.
4. Generate public domains for both services (Settings → Networking).
5. Populate the env vars listed above using Railway reference syntax (`${{Postgres.DATABASE_URL}}`, `${{Redis-CArr.REDIS_URL}}`, etc.).
6. Push to `main` - both services rebuild automatically.

### Railway gotchas this repo already handles

- Railway hands out `postgres://…`; SQLAlchemy with asyncpg needs `postgresql+asyncpg://`. Handled in [`backend/app/db.py`](backend/app/db.py).
- `NEXT_PUBLIC_*` vars are baked into the Next.js bundle at build time, so changing `NEXT_PUBLIC_API_URL` in Railway requires a redeploy - not a restart.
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

## What I'd improve next

If this were going past a take-home into something I'd actually run for a real team:

- **Tests.** A pytest suite covering the application happy path + rate-limit edge case; a Playwright smoke test for the public flow and admin sign-in.
- **Alembic.** `Base.metadata.create_all()` is fine for a take-home; for a long-lived schema I want reviewable migrations.
- **Email deliverability.** Verify a real domain in Brevo (SPF + DKIM) so confirmations don't land in spam.
- **Observability.** Structured logging (JSON) + Sentry on both services; a `/metrics` endpoint and a Grafana board for application-throughput trends.
- **Rate limiting beyond apply.** Magic-link request endpoint should itself be rate-limited per IP - currently relies on Brevo's outbound limits.
- **Search & pagination.** Job list grows past 50 entries; add cursor pagination and a title/location filter.
- **Image uploads.** Company logos + applicant CV PDFs via Railway Volumes or S3-compatible storage.

---

<div align="center">

Built in a focused session with FastAPI, Next.js, Postgres, Redis, Brevo, and Railway.

</div>
