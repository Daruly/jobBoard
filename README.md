# Job Board

A full-stack job board built with FastAPI + Next.js 14, deployed on Railway.

## What's built

- **Public side** — browse open job listings, view details, submit an application
- **Admin side** — protected by bearer token; create/close jobs, view all applications
- **Email confirmation** — applicants receive a confirmation email via Resend (sent via BackgroundTasks, non-blocking)
- **Redis caching** — open jobs list cached 60 s (cache-aside pattern), invalidated on job create/update
- **Redis rate limiting** — sliding-window: max 1 application per email address per hour

## Architecture

```
Browser
  │
  ├─► Next.js 14 (App Router)
  │     ├── (public)/           public job listing + apply form
  │     ├── (admin)/admin/      admin dashboard, new job form, applications
  │     └── middleware.ts       cookie guard on /admin/* (except /login)
  │
  └─► FastAPI backend
        ├── GET  /jobs                  cached via Redis (60 s TTL)
        ├── GET  /jobs/{id}
        ├── POST /jobs/{id}/apply       rate-limited, triggers email
        ├── POST /admin/jobs            Bearer token required
        ├── PATCH /admin/jobs/{id}
        ├── GET  /admin/jobs
        ├── GET  /admin/applications
        └── GET  /healthz

        PostgreSQL ◄──── SQLAlchemy 2.0 async (asyncpg)
        Redis       ◄──── cache-aside + sliding-window rate limit
        Resend API  ◄──── email confirmation via BackgroundTasks
```

## Local development

### Backend

```bash
cd backend
python -m venv .venv
# Windows:
.venv\Scripts\activate
# macOS/Linux:
source .venv/bin/activate

pip install -r requirements.txt
cp .env.example .env
# Fill in .env with your values (see env vars table below)

uvicorn app.main:app --reload --port 8000
```

Open **http://localhost:8000/docs** — all endpoints with Swagger UI.

### Frontend

```bash
cd frontend
pnpm install          # or: npm install
cp .env.local.example .env.local
# Set NEXT_PUBLIC_API_URL=http://localhost:8000

pnpm dev
```

Open **http://localhost:3000**.

## Environment variables

### Backend (`backend/.env`)

| Variable | Required | Description |
|---|---|---|
| `DATABASE_URL` | ✅ | PostgreSQL URL (`postgres://...` auto-rewritten to `postgresql+asyncpg://`) |
| `ADMIN_TOKEN` | ✅ | Secret token for admin API (`openssl rand -hex 32`) |
| `RESEND_API_KEY` | ✅ | Resend API key for email confirmations |
| `REDIS_URL` | default: `redis://localhost:6379` | Redis connection string |
| `FRONTEND_URL` | default: `http://localhost:3000` | Allowed CORS origin |

### Frontend (`frontend/.env.local`)

| Variable | Required | Description |
|---|---|---|
| `NEXT_PUBLIC_API_URL` | ✅ | Backend URL without trailing slash |

## Railway deployment

The project uses **4 Railway services** in one project:

| Service | Type | Root dir |
|---|---|---|
| `Postgres` | Railway template | — |
| `Redis` | Railway template | — |
| `backend` | GitHub repo | `backend/` |
| `frontend` | GitHub repo | `frontend/` |

Backend reference variables:
```
DATABASE_URL  = ${{Postgres.DATABASE_URL}}
REDIS_URL     = ${{Redis.REDIS_URL}}
ADMIN_TOKEN   = <your token>
RESEND_API_KEY = <your key>
FRONTEND_URL  = <Railway frontend domain>
```

Frontend reference variables:
```
NEXT_PUBLIC_API_URL = <Railway backend domain>
```

## Redis usage

1. **Cache-aside on `GET /jobs`** (`backend/app/cache.py`, `backend/app/routers/jobs.py`)
   The list of open jobs is stored in Redis with a 60-second TTL. On create/update the key is deleted so the next request repopulates it. This offloads repeated reads from Postgres.

2. **Sliding-window rate limit on `POST /jobs/{id}/apply`** (`backend/app/cache.py`)
   A Redis key `rate:apply:<email>` is set with a 3600-second TTL on the first application. Subsequent attempts within the hour receive HTTP 429. This prevents spam without a database write.

## What I'd improve

- **Pagination** on job listing and applications list (add `limit`/`offset` query params)
- **Full-text search** on jobs using `pg_trgm` or a dedicated search index
- **Job edit page** in admin (currently only open/close toggle; title/description edits need API calls)
- **Resend domain verification** — replace `onboarding@resend.dev` with a verified custom domain for production deliverability
- **Proper auth** — replace single bearer token with short-lived JWTs or NextAuth for multi-user admin
- **Error pages** — custom Next.js `error.tsx` and `not-found.tsx` per route group
- **Optimistic UI** — client-side state updates while server action runs
- **Telegram bot** (Phase 4) — aiogram 3.x Railway worker for managing listings without browser
