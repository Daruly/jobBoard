# CLAUDE.md — internal developer reference

This file is the working memory for Claude Code (and future me) when touching
this repo. It complements `README.md`: the README sells the project to
reviewers; this file is the cheat-sheet for changing it without breaking
anything.

> **Current state:** full-stack job board is fully deployed on Railway with a
> magic-link admin auth flow, Brevo-backed transactional email, and five
> distinct Redis patterns. The Telegram bonus is **not** built.

---

## What changed since the original 2-hour build

The bottom of this file preserves the original ТЗ verbatim. The list below is
what diverged from it on purpose:

| Lock from original brief | Current state | Reason |
|---|---|---|
| `ADMIN_TOKEN` env, static bearer | **Magic-link → Redis session token** | The static-token model has no expiry, no revocation, no audit trail. A whitelist of admin emails + one-time Redis-stored magic links + 24h sessions is closer to a real product without adding a user table or password hashing. |
| Resend (`onboarding@resend.dev`) | **Brevo transactional REST** | Resend's sandbox sender only delivers to the account's own verified inbox. Brevo allows single-sender verification (no domain DNS) and reliably delivers to any address — needed for real applicant confirmations. |
| Redis used for cache-aside + apply rate limit only | **Five Redis patterns** (view counter, daily stats, cache-aside, cooldown, magic-link/sessions) | The brief asks for "meaningful" Redis. The original two patterns are real but invisible. Adding view counters, live admin stats, and a visible cooldown timer puts Redis in the UI where a reviewer can see it. |

Everything else (no tests, no Alembic, no JWT/OAuth users table, single Next.js
project with route groups, no Docker) is still in force.

---

## Stack snapshot

- **backend/** FastAPI 0.115, SQLAlchemy 2.0 async (asyncpg), Pydantic v2,
  redis-py 5.x async, httpx for Brevo
- **frontend/** Next.js 14 App Router, Tailwind, route groups
  `(public)` / `(admin)`, server actions for state-changing flows
- **Infra** Railway with four services in one env (Postgres template, Redis
  template, GitHub-backed backend, GitHub-backed frontend), no Docker — both
  services use Railpack (`railpack.json`)
- **Email** Brevo transactional API (`/v3/smtp/email`), single sender verified
  in the dashboard, no DNS configuration

---

## Commands

### Backend

```powershell
cd backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env                                  # fill in values
uvicorn app.main:app --reload --port 8000 --env-file .env
```

The app uses `os.getenv` directly; `python-dotenv` is **not** installed by
design. `--env-file` is what loads `.env` for local runs.

### Frontend

```powershell
cd frontend
npm install
copy .env.local.example .env.local                      # set NEXT_PUBLIC_API_URL
npm run dev                                              # http://localhost:3000
npm run build                                            # production build + type-check
npx tsc --noEmit                                         # type-check only
```

### Smoke checks (no test suite by design — see README)

```powershell
curl -s http://localhost:8000/healthz                                  # {"ok":true}
curl -s -o NUL -w "%{http_code}\n" http://localhost:8000/admin/jobs    # 401 (no session)
```

---

## Architecture in detail

### Two deployables sharing Postgres and Redis

The frontend never speaks to the database directly. Every read and write goes
through the FastAPI HTTP API addressed by `NEXT_PUBLIC_API_URL`. That URL is
**inlined at Next.js build time** — changing it on Railway means a redeploy,
not a restart.

### Database

Two tables created on startup inside the FastAPI lifespan via
`Base.metadata.create_all` (no Alembic). Schema lives in
`backend/app/models.py`:

- `Job` 1 — N `Application`
- Indexes on `applications.job_id` and `applications.email`
- `ON DELETE CASCADE` from job to applications

`backend/app/db.py` rewrites Railway's `postgres://` to
`postgresql+asyncpg://` before creating the async engine — this is a Railway
gotcha that bit us early; do not remove the rewrite.

### Redis patterns (all in `backend/app/cache.py`)

| Pattern | Keys | TTL | Where it's used |
|---|---|---|---|
| **Open-jobs cache-aside** | `jobs:open` | 60s | `GET /jobs` reads, `cache_delete` on admin create/update |
| **Per-job view counter** | `job:views:{id}` | none | `INCR` on `GET /jobs/{id}`, batched `MGET` for list view, shown on public UI |
| **Apply cooldown / rate limit** | `rate:apply:{lower(email)}` | 3600s | Checked + set in `POST /jobs/{id}/apply`. Endpoint returns 429 with `retry_after_seconds` in the JSON detail; frontend uses that to drive a live countdown |
| **Daily application stats** | `stats:applications:{YYYY-MM-DD}` | 8 days | `INCR` on every successful apply (pipelined with `EXPIRE`), `MGET` of last 7 days in `GET /admin/stats`. The 8-day TTL gives a safety margin for the rolling weekly view |
| **Magic-link tokens** | `auth:magic:{token32}` → email | 600s | Set by `POST /admin/auth/request`, consumed by **pipelined GET + DEL** in `POST /admin/auth/verify` so the link is strictly single-use |
| **Admin sessions** | `auth:session:{token32}` → email | 24h | Set by `verify`, looked up by `require_admin` on every protected request, deleted by `logout` |

All access flows through a single lazy-initialised connection via
`get_redis()`. There is no explicit close — Railway handles the lifetime.

### Email (`backend/app/email.py`)

- Provider: Brevo, single function `_send(payload, recipient)` that swallows
  `httpx.HTTPError` and logs at `ERROR` level. Failures **must not** raise —
  this is called inside a `BackgroundTask` and a raised exception would crash
  the worker silently.
- Two templates: `send_application_confirmation` and `send_magic_link`.
- The magic-link template uses an inline-styled button (no CSS files for
  email clients to drop) and includes the raw URL in a `<code>` block as a
  fallback.

### Magic-link auth flow

```
[admin] /admin/login (email form)
   │
   │ requestMagicLinkAction (server action)
   ▼
[backend] POST /admin/auth/request
   │   email ∈ ADMIN_EMAILS?
   │   ├── yes → SET auth:magic:{T} = email EX 600
   │   │        background_task → Brevo sendMagicLink(link)
   │   └── no  → log warning, do nothing
   ▼
   202 (always, prevents enumeration)

[admin opens email]
   │ link: FRONTEND_URL/admin/auth/callback?token=T
   ▼
[/admin/auth/callback page.tsx]   ← deliberately a confirm page, NOT a
   │                                consume-on-GET endpoint, because Gmail /
   │                                corporate filters prefetch links and would
   │                                burn the single-use token before the human
   │                                clicks. Renders a form with hidden token.
   │ user clicks "Sign in to Admin"
   ▼
[completeSignInAction] (server action)
   │
   │ POST /admin/auth/verify { token: T }
   ▼
[backend]
   │  GET+DEL auth:magic:{T} (pipelined, atomic)
   │  → email
   │  SET auth:session:{S} = email EX 86400
   │  → { session_token: S, email }
   ▼
[server action]
   │  cookies().set('admin_token', S, httpOnly, sameSite=lax, secure=prod)
   │  redirect('/admin')
```

The cookie name is still `admin_token` even though the value is now a session
token, to minimise diff against the original code.

### CORS

`backend/app/main.py` allow-list is exactly `[FRONTEND_URL]`. We do **not**
use `*` because the cookie is sent with `credentials: 'include'` semantics on
the frontend's server-side fetches. `FRONTEND_URL` must be the exact origin
(scheme + host + no trailing slash).

### Frontend routing

- `(public)/page.tsx` — server component, fetches `/jobs`, renders cards with
  `👁 views`.
- `(public)/jobs/[id]/page.tsx` — client component, fetches `/jobs/{id}` (which
  increments the view counter), renders apply form. On 429, it reads
  `payload.retry_after_seconds`, sets `cooldownUntil = Date.now() + retry*1000`
  and runs a 1Hz interval to update a live countdown.
- `(admin)/admin/page.tsx` — server component, fetches both `/admin/jobs` and
  `/admin/stats` in parallel; renders three stats tiles + a 7-day sparkline.
- `(admin)/admin/login/page.tsx` — email form, `?sent=1` query renders a "check
  your email" state, `?error=...` renders an error banner.
- `(admin)/admin/auth/callback/page.tsx` — renders the confirm-step form.
- `(admin)/admin/auth/callback/actions.ts` — `completeSignInAction` server
  action that calls `/admin/auth/verify`, sets the cookie, and redirects with
  `redirect()` from `next/navigation`. Using `NextResponse.redirect(new
  URL(..., req.url))` is **wrong** behind Railway's proxy — it serialises the
  internal hostname (`localhost:8080`) into the Location header. The
  `next/navigation` helper builds a path-only redirect that the browser
  resolves against its own origin, which is correct.
- `middleware.ts` — matcher `/admin/((?!login|auth).*)` — allows `/admin/login`
  AND `/admin/auth/*` through unauthenticated.

---

## Key files cheat-sheet

| File | Role |
|---|---|
| [backend/app/config.py](backend/app/config.py) | Fail-fast env loading; `ADMIN_EMAILS` parsed into a `frozenset[str]` |
| [backend/app/db.py](backend/app/db.py) | `postgres://` → `postgresql+asyncpg://` rewrite |
| [backend/app/cache.py](backend/app/cache.py) | Every Redis interaction lives here |
| [backend/app/email.py](backend/app/email.py) | Brevo client + both templates |
| [backend/app/deps.py](backend/app/deps.py) | `require_admin` — Bearer token → Redis lookup |
| [backend/app/routers/auth.py](backend/app/routers/auth.py) | request / verify / logout |
| [backend/app/routers/jobs.py](backend/app/routers/jobs.py) | Public + admin job endpoints, apply with cooldown |
| [backend/app/routers/applications.py](backend/app/routers/applications.py) | Admin applications list + `/admin/stats` |
| [frontend/lib/api.ts](frontend/lib/api.ts) | Typed fetch wrapper, throws `ApiError` with `status` + `payload` |
| [frontend/middleware.ts](frontend/middleware.ts) | Cookie gate on `/admin/*` |
| [frontend/app/(admin)/admin/auth/callback/actions.ts](frontend/app/%28admin%29/admin/auth/callback/actions.ts) | Server action that completes the magic-link exchange |

---

## Conventions

- Pydantic **v2** only — `ConfigDict`, `from_attributes`, no legacy `Config`.
- Type hints everywhere on the backend; no `Any` unless unavoidable. `views`
  is a sibling schema (`JobWithViewsOut(JobOut)`) rather than being added to
  the base model — keeps the admin response models clean.
- TypeScript: errors from the API are normalised into `ApiError` with `status`
  and `payload`. UI code checks `err.status === 429` to drive the cooldown
  branch instead of string-matching the message.
- All dependency versions pinned in `requirements.txt` and `package.json`.
- All secrets read via `os.getenv` or `process.env` — no inline defaults for
  credentials.

---

## Do NOT add

These are explicit non-goals that were already considered and rejected:

- Tests of any kind (pytest, Jest, Playwright) — out of scope.
- Alembic / schema versioning — `create_all` on startup is sufficient.
- A users table, password hashing, JWT, OAuth, or refresh tokens. Auth is
  email-whitelist + Redis session, by design.
- A second Next.js app or app router restructure. Route groups give the
  separation the brief asked for.
- Docker. Railway runs both services on Nixpacks/Railpack auto-detection.
- An observability stack (Sentry, OpenTelemetry, Prometheus). Railway logs
  are the only monitoring surface.

If a future request seems to ask for any of the above, push back and route the
idea to README's "What I'd improve next" instead.

---

## Railway gotchas that have already bitten us

A running list — re-encountering any of these means revisiting this section.

1. **`requirements.txt not found`** during Railpack build → the service did
   not have **Root Directory** set in Service Settings. Railpack runs from
   repo root by default; both backend and frontend services need their root
   set to `backend/` and `frontend/` respectively.
2. **Custom `steps.install` in `railpack.json`** runs *before* the root
   directory is applied → `requirements.txt not found`. Fix: keep
   `railpack.json` to provider + version + `startCommand` only; let auto-install
   do its job.
3. **`DATABASE_URL not set`** even when reference variables look correct →
   either (a) the value in Raw Editor is wrapped in quotes (`"${{Postgres…}}"`),
   which disables resolution, or (b) the referenced service name does not
   exist. Our Redis service is `Redis-CArr` — `${{Redis.REDIS_URL}}` will not
   resolve. Use the **Add Reference** button in the UI, do not type the
   reference manually.
4. **`NEXT_PUBLIC_API_URL` baked at build time** — changing it on Railway
   requires a **redeploy**, not a restart. A symptom is the old URL still
   appearing in `console.error` after env changes.
5. **Bare hostname without `https://`** in `NEXT_PUBLIC_API_URL` →
   `fetch('backend-host/admin/jobs')` blows up with `ERR_INVALID_URL`. Always
   the full origin.
6. **`https://localhost:8080`** redirect from a Next.js route handler →
   `NextResponse.redirect(new URL(..., req.url))` reads the internal
   container hostname. Use `redirect()` from `next/navigation` (server action)
   or build the Location from `x-forwarded-host` headers.
7. **Magic link consumed before user clicks** → email scanners / Gmail
   prefetch the URL. The callback must render a confirm page, not consume on
   GET.

---

## What lives outside this repo

- **Brevo dashboard** — sender verification, API key rotation, suppression list.
- **Railway dashboard** — environment variables, deploy logs, service domains.
  The screenshot reviewers see is in `docs/railway-deploy.png` (replace with a
  current one before submission).
- **DNS** — not used. The Brevo single-sender approach intentionally avoids
  DNS configuration.

---

# Original brief (frozen — do not edit)

Everything below this line is the original 2-hour build spec. Kept verbatim
for traceability between what was asked, what was built, and what is
deliberately different now.

> Time: 2 hours. Deployed and working beats local and perfect.
>
> **What to build**: A simple job board with two sides:
>
> - Public: browse open roles, apply to one
> - Admin: log in, manage listings, see who applied, create openings
>
> **Requirements**:
>
> - FastAPI backend, any frontend (separate for admin and public)
> - PostgreSQL + Redis (use both meaningfully)
> - Everything deployed on Railway (HARD requirement, no Docker, use Railway templates / built-in modules)
> - Admin area must be protected (any method, no registration needed)
>
> **Bonus**: Telegram bot for admin to manage listings without browser.
>
> **Submission**:
>
> - GitHub repo(s)
> - Live frontend URL(s)
> - Backend /docs URL
> - README.md (what built, how to run, what to improve)
> - Screenshot of Railway dashboard with deployed services
> - After application submission, user receives email/whatsapp/sms confirmation
