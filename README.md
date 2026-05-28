# Job Board

A full-stack job board built with FastAPI + Next.js 14, deployed on Railway.

## What's built

- **Public side** — browse open job listings, view details, submit an application
- **Admin side** — protected by bearer token; create/close jobs, view all applications
- **Email confirmation** — applicants receive a confirmation email via Resend (sent via BackgroundTasks, non-blocking)
- **Redis caching** — open jobs list cached 60 s (cache-aside pattern), invalidated on job create/update
- **Redis rate limiting** — sliding-window: max 1 application per email address per hour

## Architecture

### System overview

```
                          ┌─────────────────────────────────────────┐
                          │            Next.js 14 (App Router)        │
   Browser ──────────────►│                                           │
                          │  (public)/        public listing + apply  │
                          │  (admin)/admin/   dashboard / new / apps   │
                          │  middleware.ts    cookie guard on /admin/* │
                          │  lib/api.ts       typed fetch client       │
                          └───────────────┬───────────────────────────┘
                                          │  HTTP (NEXT_PUBLIC_API_URL)
                                          ▼
                          ┌─────────────────────────────────────────┐
                          │              FastAPI backend              │
                          │  routers/jobs.py         public + admin   │
                          │  routers/applications.py admin apps list  │
                          │  deps.py                 Bearer auth dep   │
                          │  cache.py                Redis helpers     │
                          │  email.py                Resend client     │
                          └───┬───────────────┬──────────────┬────────┘
                              │               │              │
                    SQLAlchemy 2.0       Redis (async)    Resend API
                    async (asyncpg)           │          (BackgroundTask,
                              │               │           non-blocking)
                              ▼               ▼
                        ┌──────────┐    ┌──────────┐
                        │ Postgres │    │  Redis   │
                        │ jobs     │    │ cache +  │
                        │ applic.  │    │ ratelimit│
                        └──────────┘    └──────────┘
```

### Request flow: `POST /jobs/{id}/apply`

The most interesting path — it touches every layer:

```
1. Client submits apply form (client component)
2. FastAPI validates body with Pydantic (ApplicationCreate, EmailStr)
3. Load job → 404 if missing, 409 if closed
4. Redis sliding-window check (rate:apply:<email>)
       └─ key exists?  → 429 Too Many Requests
       └─ no key       → SET key, TTL 3600s, continue
5. INSERT application (SQLAlchemy async) → commit
6. Schedule confirmation email as a BackgroundTask (returns 201 immediately)
7. Resend email fires after the response is sent (failures logged, not raised)
```

### Endpoint map

| Method | Path | Auth | Notes |
|---|---|---|---|
| GET | `/jobs` | public | open jobs only; Redis cache, 60 s TTL |
| GET | `/jobs/{id}` | public | single job |
| POST | `/jobs/{id}/apply` | public | rate-limited; triggers email |
| POST | `/admin/jobs` | Bearer | create; invalidates jobs cache |
| PATCH | `/admin/jobs/{id}` | Bearer | partial update / close; invalidates cache |
| GET | `/admin/jobs` | Bearer | all jobs incl. closed |
| GET | `/admin/applications` | Bearer | optional `?job_id=` filter |
| GET | `/healthz` | public | `{"ok": true}` |
| GET | `/docs` | public | Swagger UI |

### Data model

```
Job                              Application
├── id            PK             ├── id          PK
├── title                        ├── job_id      FK → Job.id (indexed, cascade)
├── description   text           ├── name
├── location      nullable       ├── email       indexed
├── is_open       bool (T)       ├── message     text
└── created_at    timestamptz    └── created_at  timestamptz
        │                                ▲
        └────────── 1 : N ───────────────┘
```

Tables are created on startup via `Base.metadata.create_all()` in the FastAPI
lifespan handler (no Alembic — intentional for a 2-hour build).

### Repository layout

```
backend/
  app/
    main.py        app factory, CORS, lifespan (create_all), router mounting
    config.py      env loading; fails fast on missing required vars
    db.py          async engine + session; postgres:// → postgresql+asyncpg://
    models.py      Job, Application (SQLAlchemy 2.0 DeclarativeBase)
    schemas.py     Pydantic v2 request/response models
    deps.py        require_admin (HTTPBearer) dependency
    cache.py       Redis client, cache-aside helpers, rate limiter
    email.py       Resend confirmation sender
    routers/
      jobs.py          public jobs + admin job CRUD
      applications.py  admin applications listing
  Procfile, requirements.txt, runtime.txt, .env.example

frontend/
  app/
    (public)/        listing page, jobs/[id] detail + apply form
    (admin)/admin/   login (server action), dashboard, new, applications
    layout.tsx       root layout
  lib/api.ts         typed API client (public + admin functions)
  middleware.ts      protects /admin/* (except /admin/login) via cookie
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

> **Tip:** run both at once — two terminals, backend on `:8000`, frontend on `:3000`.
> The frontend reads the backend URL from `NEXT_PUBLIC_API_URL`, so make sure it
> points at `http://localhost:8000` while developing locally.

## Testing the product

There is no automated test suite (intentional for a 2-hour build). Instead, verify
the product manually across three layers. Each block below is independently runnable.

### 1. Backend API — via Swagger (`/docs`)

With the backend running, open **http://localhost:8000/docs**:

1. Click **Authorize** → enter your `ADMIN_TOKEN` (paste the raw token; Swagger adds the `Bearer ` prefix).
2. `POST /admin/jobs` with body:
   ```json
   { "title": "Backend Engineer", "description": "Build APIs", "location": "Remote" }
   ```
   → expect **201** and a job `id`.
3. `GET /jobs` → expect the job in the list.
4. `POST /jobs/{id}/apply` with `{ "name": "Jane", "email": "jane@example.com", "message": "Hi" }`
   → expect **201**.
5. Repeat step 4 with the **same email** → expect **429** (rate limit).
6. `GET /admin/applications` → expect Jane's application.
7. `PATCH /admin/jobs/{id}` with `{ "is_open": false }` → **200**; then `GET /jobs` → job is gone (closed + cache invalidated).

### 2. Backend API — via curl

```bash
BASE=http://localhost:8000
TOKEN=your_admin_token

# health
curl -s $BASE/healthz                      # {"ok":true}

# create a job (admin)
curl -s -X POST $BASE/admin/jobs \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"title":"Backend Engineer","description":"Build APIs","location":"Remote"}'

# list open jobs (public, Redis-cached)
curl -s $BASE/jobs

# apply (rate-limited: run twice with same email → second returns 429)
curl -s -X POST $BASE/jobs/1/apply \
  -H "Content-Type: application/json" \
  -d '{"name":"Jane","email":"jane@example.com","message":"Hi"}'

# admin sees applications
curl -s $BASE/admin/applications -H "Authorization: Bearer $TOKEN"

# auth is enforced (no token → 401/403)
curl -s -o /dev/null -w "%{http_code}\n" $BASE/admin/jobs
```

### 3. Frontend — golden-path in the browser

With both servers running:

1. Open **http://localhost:3000** → open jobs are listed.
2. Click a job → detail page with the apply form.
3. Submit an application → success message; check the inbox for the confirmation email.
4. Go to **/admin/login** → enter the `ADMIN_TOKEN` → redirected to the dashboard.
5. **+ New Job** → create a listing → it appears publicly.
6. **Applications** → the submitted application is visible (filter by job via the per-row link).
7. **Close** a job → it disappears from the public list.
8. Sign out → visiting `/admin` redirects back to `/admin/login` (middleware guard).

### What to watch for

- **Email not arriving?** Check spam, then the backend logs — Resend errors are logged
  (`Resend email failed for ...`) without breaking the request.
- **CORS error on apply?** Set the backend `FRONTEND_URL` to your frontend origin and restart.
- **Rate limit feels stuck?** The key lives 1 hour per email; use a different email or flush Redis.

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
