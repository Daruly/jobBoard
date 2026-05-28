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
  railpack.json    Railway build config (provider: python, start: uvicorn)
  Procfile, requirements.txt, runtime.txt, .env.example

frontend/
  app/
    (public)/        listing page, jobs/[id] detail + apply form
    (admin)/admin/   login (server action), dashboard, new, applications
    layout.tsx       root layout
  lib/api.ts         typed API client (public + admin functions)
  middleware.ts      protects /admin/* (except /admin/login) via cookie
  railpack.json      Railway build config (provider: node, start: next start)
```

## Deploying to Railway

This is the recommended path. The project ships with a `railpack.json` in each
service folder so Railway's Railpack builder works out of the box.

### One-time setup

1. **Create the Railway project** — `railway.app/new` → **Deploy from GitHub repo** → select this repo.
2. **Add Postgres** — inside the project: `+ New` → **Database** → **PostgreSQL**. Wait for `Online`.
3. **Add Redis** — `+ New` → **Database** → **Redis**. Wait for `Online`.
4. **Sign up at resend.com** — copy your API key from `API Keys` → `Create API Key`.
5. **Generate an admin token** locally — `openssl rand -hex 32` (or any 32-byte hex string).

### Backend service

1. `+ New` → **GitHub Repo** → select this repo → name the service `backend`.
2. **Settings → Source → Root Directory** = `backend` → Save. *Without this Railpack can't find `requirements.txt`.*
3. **Variables → Raw Editor** → paste:
   ```
   DATABASE_URL=${{Postgres.DATABASE_URL}}
   REDIS_URL=${{Redis.REDIS_URL}}
   ADMIN_TOKEN=<your 32-byte hex token>
   RESEND_API_KEY=<your Resend API key>
   FRONTEND_URL=https://${{frontend.RAILWAY_PUBLIC_DOMAIN}}
   ```
   > The `${{ServiceName.VAR}}` syntax pulls values from sibling services automatically.
   > Replace `Postgres` / `Redis` / `frontend` if your service names differ — check
   > **Settings → Service Name** of each. Avoid quotes; the editor takes raw `KEY=VALUE`.

4. **Settings → Networking → Generate Domain**. Note the URL (e.g. `backend-production-abc.up.railway.app`).
5. **Deployments tab** — wait for green. First deploy takes ~2-3 minutes.

### Frontend service

1. `+ New` → **GitHub Repo** → same repo → name the service `frontend`.
2. **Settings → Source → Root Directory** = `frontend`.
3. **Variables → Raw Editor**:
   ```
   NEXT_PUBLIC_API_URL=https://${{backend.RAILWAY_PUBLIC_DOMAIN}}
   ```
4. **Settings → Networking → Generate Domain**.
5. Wait for the deploy to finish.

### Finding your live URLs

After both services finish deploying:

- **Frontend (public app)** — `backend` service → **Settings → Networking → Public Networking** → click the generated domain (or copy the URL). This is what you share / open in the browser.
- **Backend Swagger** — same place on the `backend` service, then append `/docs` → `https://backend-production-abc.up.railway.app/docs`.
- **Healthcheck** — append `/healthz` to the backend URL → should return `{"ok":true}`.

### Smoke-testing the live deploy

```bash
BACKEND=https://<your-backend-domain>
FRONTEND=https://<your-frontend-domain>
TOKEN=<your ADMIN_TOKEN>

# 1. Backend is alive
curl -s $BACKEND/healthz                          # {"ok":true}

# 2. Create a job
curl -s -X POST $BACKEND/admin/jobs \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"title":"Backend Engineer","description":"Build APIs","location":"Remote"}'

# 3. List open jobs (hits Redis cache after first call)
curl -s $BACKEND/jobs

# 4. Submit application (rate-limited by email)
curl -s -X POST $BACKEND/jobs/1/apply \
  -H "Content-Type: application/json" \
  -d '{"name":"Jane","email":"you@example.com","message":"Hi"}'

# 5. Open frontend in browser
echo $FRONTEND
```

Then open `$FRONTEND` in your browser:
1. See the job from step 2 in the public list.
2. Click it → submit an application → check the inbox.
3. Go to `$FRONTEND/admin/login` → paste your `ADMIN_TOKEN` → see the dashboard + applications.

### Common Railway issues

| Symptom | Fix |
|---|---|
| Build fails with `railpack process exited` | Root Directory not set — set to `backend` or `frontend` in service Settings. |
| `Could not open requirements file` | Same as above — Railpack ran from repo root, not `backend/`. |
| `ERROR: required env var 'DATABASE_URL' is not set` | Reference variable can't resolve — check that the Postgres service is named exactly as written in the `${{...}}` reference. Click the eye icon in Variables to see the resolved value. |
| `CORS` error in browser console | `FRONTEND_URL` on the backend doesn't match the actual frontend domain. Update and redeploy. |
| Application form returns 500 | Resend API key invalid or missing. Check `RESEND_API_KEY` and the backend logs. |
| Cold start after period of inactivity | Free Railway containers sleep — the first request takes a few extra seconds. |

## Local development (optional)

You don't need this for evaluating the live service. Use it only if you're modifying code.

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
# Fill .env with real values (see env vars table). For DATABASE_URL/REDIS_URL
# you can either spin up local Postgres+Redis (Docker) or copy
# DATABASE_PUBLIC_URL / REDIS_PUBLIC_URL from your Railway services.

uvicorn app.main:app --reload --port 8000 --env-file .env
```

> Note the `--env-file .env` flag — uvicorn does not auto-load `.env` files and
> `config.py` reads via `os.getenv`, so without this flag the process will fail
> with `ERROR: required env var 'DATABASE_URL' is not set`.

Open **http://localhost:8000/docs**.

### Frontend

```bash
cd frontend
npm install                                  # or: pnpm install
cp .env.local.example .env.local
# Set NEXT_PUBLIC_API_URL=http://localhost:8000

npm run dev                                  # or: pnpm dev
```

Open **http://localhost:3000**.

## Environment variables

### Backend

| Variable | Required | Railway value | Local value |
|---|---|---|---|
| `DATABASE_URL` | yes | `${{Postgres.DATABASE_URL}}` | full `postgres://...` URL |
| `REDIS_URL` | yes | `${{Redis.REDIS_URL}}` | `redis://localhost:6379` |
| `ADMIN_TOKEN` | yes | 32-byte hex (`openssl rand -hex 32`) | same |
| `RESEND_API_KEY` | yes | from resend.com | same |
| `FRONTEND_URL` | yes | `https://${{frontend.RAILWAY_PUBLIC_DOMAIN}}` | `http://localhost:3000` |

### Frontend

| Variable | Required | Railway value | Local value |
|---|---|---|---|
| `NEXT_PUBLIC_API_URL` | yes | `https://${{backend.RAILWAY_PUBLIC_DOMAIN}}` | `http://localhost:8000` |

> Replace `Postgres` / `Redis` / `frontend` / `backend` with whatever the
> services are actually named in your Railway project. Check
> **Service → Settings → Service Name** for each.

## Redis usage

1. **Cache-aside on `GET /jobs`** ([backend/app/cache.py](backend/app/cache.py), [backend/app/routers/jobs.py](backend/app/routers/jobs.py))
   The list of open jobs is stored in Redis with a 60-second TTL. On create/update the key is deleted so the next request repopulates it. This offloads repeated reads from Postgres.

2. **Sliding-window rate limit on `POST /jobs/{id}/apply`** ([backend/app/cache.py](backend/app/cache.py))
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


Email pushes
Оставить sandbox + объяснить в README — для take-home допустимо, явно прописать «email demo требует адрес, верифицированный на Resend account».
Верифицировать домен — нужен свой домен, добавляешь DNS-записи (SPF, DKIM), ~15 мин. Тогда можно отправлять с apply@твойдомен.
Использовать Mailtrap / Brevo — у них песочница без ограничения на получателя.