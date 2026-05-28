# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

> The original delivery playbook (spec + manual Railway checklist) follows below under
> **«Структура поставки»** — left intact for reference. This top section reflects the
> **current, built state** of the project.

## Project state

A full-stack job board, **already implemented** (backend + frontend + README).
Built per a locked 2-hour spec — see the playbook below for the original requirements
and coding rules (no tests, no Alembic, no auth beyond a bearer token, single Next.js app
with route groups). The Telegram bot (Phase 4) is **not** built.

- **backend/** — FastAPI 0.115, SQLAlchemy 2.0 async (asyncpg), Pydantic v2, Redis, Resend
- **frontend/** — Next.js 14 App Router, Tailwind, route groups `(public)` / `(admin)`
- Deploy target: Railway (no Docker, Nixpacks + Procfile)

## Commands

### Backend
```bash
cd backend
python -m venv .venv && .venv\Scripts\activate     # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env                                # then fill in values
uvicorn app.main:app --reload --port 8000           # Swagger at /docs
```

### Frontend
```bash
cd frontend
npm install                                         # or pnpm install
cp .env.local.example .env.local                    # set NEXT_PUBLIC_API_URL=http://localhost:8000
npm run dev                                          # http://localhost:3000
npm run build                                        # production build (also type-checks)
npx tsc --noEmit                                     # type-check only
```

### Verifying the product (no test suite by design)
Manual verification only — see **README.md → "Testing the product"** for the full
Swagger / curl / browser golden-path. Quick smoke checks:
```bash
curl -s http://localhost:8000/healthz                                  # {"ok":true}
curl -s -o /dev/null -w "%{http_code}\n" http://localhost:8000/admin/jobs   # 401/403 (auth enforced)
```

## Architecture (big picture)

Two deployables sharing Postgres + Redis. The frontend never talks to the database —
all data flows through the FastAPI HTTP API (`NEXT_PUBLIC_API_URL`).

- **Auth**: single `ADMIN_TOKEN`. Backend checks `Authorization: Bearer` via the
  `require_admin` dependency (`app/deps.py`). Frontend stores the token in an httpOnly
  cookie set by a server action (`app/(admin)/admin/login/actions.ts`); `middleware.ts`
  guards `/admin/*` except `/admin/login`.
- **DB**: tables created on startup in the FastAPI lifespan (`Base.metadata.create_all`).
  `app/db.py` rewrites Railway's `postgres://` → `postgresql+asyncpg://` before creating
  the async engine. Two tables: `Job` 1—N `Application`.
- **Redis, two meaningful patterns** (`app/cache.py`):
  1. *Cache-aside* on `GET /jobs` — open-jobs list cached 60 s, key deleted on job
     create/update so the next read repopulates.
  2. *Sliding-window rate limit* on `POST /jobs/{id}/apply` — `rate:apply:<email>` set
     with 3600 s TTL; repeat within the hour → 429.
- **Email**: Resend, sent from a FastAPI `BackgroundTask` after the 201 response
  (non-blocking). Delivery failures are logged, never raised (`app/email.py`).

Endpoint map, request flow, data model, and file layout are documented in **README.md**.

## Conventions (enforced by the locked spec)

- Pydantic **v2** only (`ConfigDict`, `from_attributes`), full type hints, no `Any`.
- All deps pinned in `requirements.txt` / `package.json`.
- Read secrets via `os.getenv`; `config.py` fails fast if a required var is missing.
- **Do not add**: tests, Alembic/migrations, JWT/OAuth/sessions, a second ORM, a second
  Next.js app, or an observability stack. Scope-creep ideas go to the README roadmap.

---

# Структура поставки

Дальше идут два независимых блока:

**Блок A** — единый текст для вставки в Claude Code первым сообщением. Содержит ТЗ, архитектуру, активные инструменты, план и правила кодинга для агента.

**Блок B** — твоя ручная работа: настройка аккаунтов, ключей, MCP, Railway-сервисов. Шаги пронумерованы и соотнесены с фазами из блока A.

Перед каждой фазой ты делаешь свой кусок из блока B, затем даёшь Claude Code команду на исполнение соответствующей фазы из блока A.

---

## БЛОК A — для вставки в Claude Code

Скопируй всё между маркерами `=== START CONTEXT ===` и `=== END CONTEXT ===` и вставь первым сообщением в новую сессию Claude Code.

```
=== START CONTEXT ===

# Project: Job Board (take-home exercise, 2-hour build)

## Original Specification (verbatim)

Time: 2 hours. Deployed and working beats local and perfect.

What to build: A simple job board with two sides:
- Public: browse open roles, apply to one
- Admin: log in, manage listings, see who applied, create openings

Requirements:
- FastAPI backend, any frontend (separate for admin and public)
- PostgreSQL + Redis (use both meaningfully)
- Everything deployed on Railway (HARD requirement, no Docker, use Railway templates / built-in modules)
- Admin area must be protected (any method, no registration needed)

Bonus: Telegram bot for admin to manage listings without browser.

Submission:
- GitHub repo(s)
- Live frontend URL(s)
- Backend /docs URL
- README.md (what built, how to run, what to improve)
- Screenshot of Railway dashboard with deployed services
- After application submission, user receives email/whatsapp/sms confirmation

## Active MCPs and plugins in this session

USE:
- context7 - actual library docs for FastAPI, SQLAlchemy 2.0 async, Next.js 14, Railway. Query BEFORE writing code involving these.
- github - repo operations
- sequential-thinking - planning only, use sparingly
- frontend-design - public UI generation

DISABLED (do not call): exa, playwright, memory, ui-ux-pro-max

## Locked Architectural Decisions (do not propose alternatives)

Backend:
- FastAPI 0.115+
- SQLAlchemy 2.0 async with asyncpg
- Pydantic v2 (model_config, ConfigDict, not Config class)
- No Alembic, use Base.metadata.create_all() in startup event
- DATABASE_URL from Railway has prefix postgres://, must rewrite to postgresql+asyncpg:// in code

Frontend:
- Single Next.js 14 project (App Router)
- Route groups: (public) and (admin)
- Tailwind CSS + shadcn/ui
- Two parts in one Next.js app counts as "separate for admin and public" via route group structure and middleware

Auth:
- Single ADMIN_TOKEN env var, no user table, no registration
- Backend: dependency that reads Authorization: Bearer header
- Frontend: /admin/login page accepts token, stores in httpOnly cookie via server action
- middleware.ts checks cookie for /admin/* routes

Redis (two meaningful patterns):
1. Cache-aside on GET /jobs with TTL 60s
2. Sliding-window rate limit on POST /apply: max 1 application per email per hour

Email:
- Resend API
- Sent via FastAPI BackgroundTasks (not blocking response)
- From: onboarding@resend.dev (no domain verification needed for demo)

Deploy:
- Railway, no Docker, Nixpacks autodetect
- 4 services in one project: Postgres (template), Redis (template), backend, frontend
- Reference Variables syntax: ${{Postgres.DATABASE_URL}}
- Backend Procfile: web: uvicorn app.main:app --host 0.0.0.0 --port $PORT

## Repository Structure

```
job-board/
├── backend/
│   ├── app/
│   │   ├── __init__.py
│   │   ├── main.py
│   │   ├── config.py
│   │   ├── db.py
│   │   ├── models.py
│   │   ├── schemas.py
│   │   ├── deps.py
│   │   ├── cache.py
│   │   ├── email.py
│   │   └── routers/
│   │       ├── __init__.py
│   │       ├── jobs.py
│   │       └── applications.py
│   ├── requirements.txt
│   ├── Procfile
│   ├── runtime.txt
│   └── .env.example
├── frontend/
│   ├── app/
│   │   ├── (public)/
│   │   │   ├── layout.tsx
│   │   │   ├── page.tsx
│   │   │   └── jobs/[id]/page.tsx
│   │   ├── (admin)/
│   │   │   ├── admin/page.tsx
│   │   │   ├── admin/login/page.tsx
│   │   │   └── admin/applications/page.tsx
│   │   └── layout.tsx
│   ├── lib/api.ts
│   ├── middleware.ts
│   └── .env.local.example
├── telegram-bot/         (optional Phase 6)
└── README.md
```

## Database Schema

Job:
- id: int, PK, autoincrement
- title: str, not null
- description: str (text), not null
- location: str, nullable
- is_open: bool, default True
- created_at: datetime, default now()

Application:
- id: int, PK
- job_id: int, FK to Job, indexed
- name: str
- email: str, indexed
- message: str (text)
- created_at: datetime

## API Endpoints (final spec)

Public:
- GET /jobs                       - list open jobs, Redis cached 60s
- GET /jobs/{id}                  - job details
- POST /jobs/{id}/apply           - submit application, rate limited, triggers email

Admin (Bearer token):
- POST /admin/jobs                - create
- PATCH /admin/jobs/{id}          - update (including is_open=false to close)
- GET /admin/jobs                 - list all incl. closed
- GET /admin/applications         - list, optional ?job_id= filter

System:
- GET /healthz                    - returns {"ok": true}
- GET /docs                       - Swagger UI

## Development Phases (execute one at a time, wait for my confirmation between phases)

### Phase 1: Backend scaffold and local-runnable skeleton
- Generate full backend/ tree from structure above
- Implement models, schemas, db session, Redis client
- Implement all endpoints with proper error handling
- Auth dependency, rate limit helper, cache helper
- Procfile, requirements.txt with pinned versions
- .env.example with all keys documented
- Verify: pip install + uvicorn run + Swagger loads with 0 errors
- BEFORE coding, call context7 for: FastAPI 0.115 BackgroundTasks, SQLAlchemy 2.0 async session, Pydantic v2 ConfigDict
- STOP after this, wait for confirmation that Railway deploy succeeded

### Phase 2: Frontend scaffold
- pnpm create next-app, Tailwind, shadcn/ui init
- Implement route groups and pages from structure
- API client in lib/api.ts using NEXT_PUBLIC_API_URL
- Server actions for admin login (set httpOnly cookie)
- middleware.ts protecting /admin/*
- Use frontend-design plugin for the public job listing cards
- BEFORE coding, call context7 for: Next.js 14 App Router server actions, middleware cookie handling
- STOP after this, wait for confirmation

### Phase 3: README and polish
- Generate README.md covering: what built, architecture diagram (ASCII), local run instructions, env vars table, Redis usage explanation, "what I'd improve" section
- Generate .env.example files for both backend and frontend
- Verify final submission checklist from spec

### Phase 4 (only if explicitly requested): Telegram bot
- Separate telegram-bot/ folder
- aiogram 3.x, deployed as Railway Worker service (no HTTP port)
- Shared Postgres connection
- Commands: /start /jobs /new /close /applications
- chat_id whitelist via TG_ADMIN_CHAT_ID env

## Coding Rules (strict)

DO:
- Use context7 BEFORE writing code with FastAPI, SQLAlchemy 2.0, Next.js 14, Tailwind, shadcn/ui
- Pin all dependency versions in requirements.txt and package.json
- Read DATABASE_URL and rewrite postgres:// prefix to postgresql+asyncpg:// before passing to create_async_engine
- All secrets via os.getenv with sensible failure if missing
- Type hints everywhere in Python, no Any unless unavoidable
- Pydantic v2 syntax exclusively
- Commit after each completed phase with conventional commit messages

DO NOT:
- Write any tests (no pytest, no Jest, no Playwright)
- Add Alembic, migrations, or schema versioning
- Add tRPC, GraphQL, Prisma, drizzle, or any ORM other than SQLAlchemy
- Add JWT, OAuth, bcrypt, sessions table, or any auth complexity beyond bearer token
- Implement two separate Next.js apps - use route groups
- Add Sentry, OpenTelemetry, Prometheus, observability stack
- Suggest scope expansion - if I ask "should we add X?", answer "out of scope for 2-hour build, add to README roadmap"
- Run more than one phase without my explicit go-ahead

## Communication Protocol

When you complete a phase:
1. Summarize what was built in 5 bullet points
2. List the exact commands I need to run to deploy/verify
3. List env vars that need to be set in Railway
4. Wait for my "go phase N" message before starting next phase

If something is ambiguous: ask one targeted question. Do not assume.

=== END CONTEXT ===
```

---

## БЛОК B — твой ручной чек-лист

### Pre-flight setup (15 минут до запуска Claude Code)

#### B.0.1 — Аккаунты

- [ ] GitHub аккаунт, залогинен в браузере
- [ ] Railway аккаунт через railway.app, sign in with GitHub
- [ ] Resend аккаунт через resend.com, верифицирован email
- [ ] (Бонус) Telegram, чат с @BotFather

#### B.0.2 — Ключи и токены

В терминале:
```bash
# ADMIN_TOKEN
openssl rand -hex 32
# скопируй и сохрани во временный файл

# (бонус) TG_ADMIN_CHAT_ID
# отправь /start боту @userinfobot в Telegram, скопируй ID
```

В Resend dashboard:
- [ ] API Keys > Create API Key > full access > скопировать (показывается ОДИН РАЗ)

В Telegram (если делаешь бонус):
- [ ] Открыть @BotFather, `/newbot`, дать имя и username
- [ ] Скопировать bot token

Создай файл `~/secrets.txt` (НЕ в репо!) с заготовкой:
```
ADMIN_TOKEN=...
RESEND_API_KEY=re_...
TG_BOT_TOKEN=... (если бонус)
TG_ADMIN_CHAT_ID=... (если бонус)
GITHUB_REPO_URL=... (заполнишь в B.0.4)
RAILWAY_BACKEND_URL=... (заполнишь в B.2)
RAILWAY_FRONTEND_URL=... (заполнишь в B.5)
```

#### B.0.3 — Конфигурация Claude Code (MCP и плагины)

В настройках Claude Code:

ОТКЛЮЧИТЬ:
- [ ] exa MCP (дублирует context7)
- [ ] playwright MCP (E2E не делаем)
- [ ] memory MCP (один проход, не нужен)
- [ ] ui-ux-pro-max plugin (конфликтует с frontend-design)
- [ ] superpowers plugin, если не уверен в его содержимом (избегай шумных инструментов)

ОСТАВИТЬ ВКЛЮЧЁННЫМИ:
- [ ] context7 MCP
- [ ] github MCP (проверь что PAT имеет права `repo`, `workflow`)
- [ ] sequential-thinking MCP
- [ ] frontend-design plugin

#### B.0.4 — Создание базы

GitHub:
- [ ] New repository: `job-board`, private, без README/gitignore (пустой)
- [ ] Скопировать HTTPS clone URL
- [ ] Записать в `~/secrets.txt` как `GITHUB_REPO_URL`

Локально:
```bash
cd ~/projects   # или где у тебя проекты
git clone <GITHUB_REPO_URL>
cd job-board
mkdir backend frontend
echo "# Job Board" > README.md
git add . && git commit -m "chore: initial scaffold"
git push origin main
```

Railway:
- [ ] New Project > назвать `job-board`
- [ ] В этом проекте: Add Service > Database > **PostgreSQL** template, ждать пока поднимется (~30s)
- [ ] Add Service > Database > **Redis** template, ждать
- [ ] Записать имена сервисов как они есть (по умолчанию `Postgres` и `Redis`)
- [ ] **Не создавай backend/frontend сервисы пока, это будет в B.2 и B.5**

---

### B.1 — Старт Claude Code, Фаза 1 (Backend)

#### Ручные действия ДО запуска агента
- [ ] Открыть Claude Code в директории `job-board/`
- [ ] Вставить блок A первым сообщением
- [ ] Дождаться подтверждения от агента что контекст принят
- [ ] Сказать: `go phase 1`

#### Пока агент пишет код, ты:
- [ ] Открой Railway, проект `job-board`
- [ ] Кликни на Postgres сервис > Variables > скопируй `DATABASE_URL` в `~/secrets.txt` как примечание (понадобится для локального запуска)
- [ ] Кликни на Redis сервис > Variables > скопируй `REDIS_URL` аналогично

#### После завершения фазы 1
- [ ] Создать `backend/.env` из шаблона `.env.example` который сгенерировал агент
- [ ] Заполнить env значениями из `~/secrets.txt` (для локального теста можно использовать Railway URLs напрямую)

Локальный smoke test:
```bash
cd backend
python -m venv .venv
source .venv/bin/activate    # Windows: .venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```
- [ ] Открыть http://localhost:8000/docs
- [ ] Все 7+ endpoints видны
- [ ] Нажать Authorize, ввести ADMIN_TOKEN с префиксом `Bearer `
- [ ] POST /admin/jobs создаёт запись (200 OK)
- [ ] GET /jobs возвращает её
- [ ] Ctrl+C, выход из venv

Закоммитить:
```bash
git add backend/
git commit -m "feat(backend): scaffold FastAPI with jobs and applications"
git push
```

---

### B.2 — Deploy backend (15 минут ручной работы, фаза параллельная)

На Railway dashboard в проекте `job-board`:

1. - [ ] Add Service > **GitHub Repo** > авторизуй Railway если впервые > выбери `job-board`
2. - [ ] После создания сервиса: Settings > **Root Directory: `backend`**
3. - [ ] Settings > переименуй сервис в `backend` для ясности
4. - [ ] Variables > добавь по одной:
   - `DATABASE_URL` = `${{Postgres.DATABASE_URL}}` (именно такая reference, не raw URL)
   - `REDIS_URL` = `${{Redis.REDIS_URL}}`
   - `ADMIN_TOKEN` = (из ~/secrets.txt)
   - `RESEND_API_KEY` = (из ~/secrets.txt)
   - `FRONTEND_URL` = `*` (временно, заменишь в B.5)
5. - [ ] Settings > Networking > **Generate Domain**, скопируй URL в `~/secrets.txt` как `RAILWAY_BACKEND_URL`
6. - [ ] Открой Deployments tab, жди статуса Success (~2-3 минуты)

Если deploy упал, читаешь Logs. Типичные ошибки:

| Ошибка | Фикс |
|--|--|
| `psycopg2` ошибка | агент не сделал rewrite на asyncpg, дай ему лог |
| `Procfile not found` | проверь что Procfile в `backend/`, не в корне |
| `Module not found: app` | проверь PYTHONPATH или start command |
| `Connection refused: redis` | не использовал `${{Redis.REDIS_URL}}`, исправь Variables |

Smoke test:
- [ ] `<RAILWAY_BACKEND_URL>/healthz` возвращает `{"ok": true}`
- [ ] `<RAILWAY_BACKEND_URL>/docs` открывает Swagger
- [ ] Создай тестовую вакансию через Swagger с авторизацией
- [ ] `<RAILWAY_BACKEND_URL>/jobs` возвращает её

Только теперь возвращаешься в Claude Code и говоришь: `phase 1 deployed, go phase 2`.

---

### B.3 — Phase 2 (Frontend) выполняется агентом

Пока агент работает:
- [ ] Установить pnpm локально если ещё нет: `npm install -g pnpm`
- [ ] Подготовить тестовый ADMIN_TOKEN для проверки логина

После завершения, локально:
```bash
cd frontend
cp .env.local.example .env.local
# отредактируй .env.local:
# NEXT_PUBLIC_API_URL=http://localhost:8000
pnpm install
pnpm dev
```
- [ ] Открыть http://localhost:3000
- [ ] Видно список вакансий (та что создал в B.2)
- [ ] Открыть детали вакансии
- [ ] Отправить заявку через форму
- [ ] http://localhost:3000/admin/login, ввести токен
- [ ] Видно admin panel, видно заявку

Если форма падает с CORS:
- [ ] На Railway: backend Variables > `FRONTEND_URL` = `http://localhost:3000`
- [ ] Redeploy backend (автоматически после изменения переменных)

Закоммитить:
```bash
git add frontend/
git commit -m "feat(frontend): public listing and admin panel"
git push
```

---

### B.4 — Email confirmation (агент уже встроил в Phase 1)

Проверь руками что приходит письмо:
- [ ] Отправь заявку с своим реальным email через локальный фронт (или прод)
- [ ] Проверь inbox + спам
- [ ] Если не пришло — Railway backend Logs покажут ошибку Resend (чаще всего неверный API key)

---

### B.5 — Deploy frontend (15 минут)

На Railway в том же проекте:

1. - [ ] Add Service > GitHub Repo > тот же `job-board`
2. - [ ] Settings > Root Directory: `frontend`
3. - [ ] Settings > переименуй в `frontend`
4. - [ ] Variables:
   - `NEXT_PUBLIC_API_URL` = `RAILWAY_BACKEND_URL` из секретов (без trailing slash)
5. - [ ] Settings > Networking > Generate Domain, скопируй в `RAILWAY_FRONTEND_URL`
6. - [ ] Жди deploy
7. - [ ] Обнови backend Variables: `FRONTEND_URL` = `RAILWAY_FRONTEND_URL` (для CORS)
8. - [ ] Backend сам передеплоится

Финальный smoke test на проде:
- [ ] Открой `RAILWAY_FRONTEND_URL`, видно вакансии
- [ ] Отправь заявку реальным email, проверь почту
- [ ] Залогинься в `/admin/login`, увидь заявку

---

### B.6 — Submission polish (10 минут)

Скажи агенту: `go phase 3` для генерации README.

После README:
- [ ] Прочитай README сам, поправь что нужно
- [ ] Открой Railway dashboard в режиме где видны все 4 сервиса (Postgres, Redis, backend, frontend), все зелёные
- [ ] Скриншот в полный экран
- [ ] Скриншот положи в `docs/railway-deploy.png` в репо, закоммить
- [ ] Финальный push

Submission чеклист по ТЗ:
- [ ] GitHub repo URL (публичный или с invite)
- [ ] Frontend URL работает публично
- [ ] Backend `/docs` URL работает публично  
- [ ] README покрывает: что построено, как запустить локально, что улучшил бы
- [ ] Скриншот Railway dashboard в репо или прикреплён к сабмиту
- [ ] Email confirmation проверен end-to-end

---

### B.7 — Telegram bot (если осталось 30+ минут)

Скажи агенту: `go phase 4`.

Параллельно:
- [ ] На Railway: Add Service > GitHub Repo > `job-board`, Root Directory: `telegram-bot`
- [ ] Settings > переименуй в `tg-bot`
- [ ] **Не генерируй домен** (это worker, не web)
- [ ] Variables:
  - `DATABASE_URL` = `${{Postgres.DATABASE_URL}}`
  - `TG_BOT_TOKEN` = из секретов
  - `TG_ADMIN_CHAT_ID` = из секретов
- [ ] Если Railway не определяет автоматически что это worker, в Settings > Start Command: `python bot.py`

Проверка:
- [ ] Открой бота в Telegram, `/start` отвечает
- [ ] `/jobs` показывает список
- [ ] `/new` запускает создание
- [ ] Скриншот переписки в README

---

### Финальная сверка перед отправкой

В DM hiring manager-у:
- Live frontend URL
- Backend /docs URL
- GitHub repo link
- Краткий пассаж (3-4 предложения): что построено, что необычного, упомянуть AI workflow (Cursor/Claude Code) - это явно в их culture fit

Время на чек: пройди ТЗ сверху вниз ещё раз, отмечай галочки. Если что-то под вопросом, исправь сейчас, не после.

---

## Краткий взгляд на согласование A и B

| Фаза в блоке A | Что делает агент | Твой блок в B |
|--|--|--|
| (контекст) | принимает спецификацию | B.0.1 - B.0.4 |
| Phase 1 | backend код | B.1 (test local) + B.2 (deploy) |
| Phase 2 | frontend код | B.3 (test) + B.5 (deploy) |
| Phase 3 | README | B.6 (polish + screenshot) |
| Phase 4 | TG bot код | B.7 (deploy worker) |

Каждое `go phase N` в Claude Code триггеришь только когда предыдущий B-чеклист закрыт. Это страховка от ситуации "агент написал 5 фаз вперёд, а на этапе 2 уже сломан deploy".