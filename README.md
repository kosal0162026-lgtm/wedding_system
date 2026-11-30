# Digital Wedding Invitation Platform

One platform for many weddings. A Super Admin creates and manages invitations for each couple. Guests open a public link; Pro weddings get a personal link per guest.

- **Backend:** Python, FastAPI, SQLAlchemy, Alembic, PostgreSQL
- **Frontend:** Next.js, TypeScript, Tailwind CSS (scaffold written, see [Project status](#project-status))
- **Photos:** Cloudinary (optional)

The full product plan is in [`digital-wedding-invitation-mvp-plan.md`](digital-wedding-invitation-mvp-plan.md). The visual design notes are in [`Frontend Design.md`](Frontend%20Design.md).

## Project status

| Part | Status |
|---|---|
| Backend foundation (config, DB, models, Alembic) | Done |
| Backend APIs (auth, templates, weddings, guests, public, uploads) | Written, with a test suite |
| Frontend scaffold and design system | Written, not yet run. Admin sign-in and stats screen included |
| Public invitation pages and templates | Not started |

Until the frontend exists, you can run and try the whole backend through its built-in API docs.

## Folder layout

```text
System Wedding/
├── backend/
│   ├── app/
│   │   ├── api/routes/     # auth, templates, weddings, guests, public, uploads, health
│   │   ├── core/           # config, security, errors, rate limiting
│   │   ├── db/             # session, base, seed script
│   │   ├── models/         # SQLAlchemy tables
│   │   ├── schemas/        # Pydantic request/response models
│   │   ├── services/       # business rules (weddings, guests)
│   │   └── main.py
│   ├── alembic/            # database migrations
│   ├── tests/
│   ├── .env.example
│   └── requirements*.txt
├── frontend/               # Next.js app (scaffold written; design notes in DESIGN.md)
└── digital-wedding-invitation-mvp-plan.md
```

## What you need installed

- **Python 3.11 or newer**
- **PostgreSQL 14 or newer** (running locally)
- **Node.js 20 or newer**, only when you start the frontend
- (Optional) a free **Cloudinary** account for photo upload

## Backend setup

All commands below are for Windows PowerShell. Run them from the `backend` folder.

### 1. Create a virtual environment and install packages

```powershell
cd "C:\Project\working\System Wedding\backend"
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
```

If PowerShell blocks the activate script, run `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` once and try again.

### 2. Create the database

Using `psql` (or pgAdmin), create an empty database:

```sql
CREATE DATABASE wedding_platform;
```

### 3. Create your `.env` file

```powershell
Copy-Item .env.example .env
```

Open `.env` and fill in:

| Setting | What to put |
|---|---|
| `DATABASE_URL` | Your PostgreSQL URL, e.g. `postgresql+psycopg://postgres:YOUR_PASSWORD@localhost:5432/wedding_platform` |
| `SECRET_KEY` | **Required**, 32+ characters. Generate one: `python -c "import secrets; print(secrets.token_urlsafe(48))"` |
| `FRONTEND_ORIGINS` | Where the frontend runs. Default `http://localhost:3000` is fine |
| `PUBLIC_BASE_URL` | Base URL used in exported guest links. Default is fine for local work |
| `CLOUDINARY_*` | Optional. Leave empty to turn photo upload off |
| `SEED_ADMIN_EMAIL`, `SEED_ADMIN_PASSWORD` | Optional. Used by the seed script (step 5). If empty, the script asks you |

Important:

- **Keep `SECRET_KEY` stable and backed up.** It also generates the guest links. If you change it, every guest link already shared stops working.
- Never commit `.env` (it is already in `.gitignore`).
- Remove `SEED_ADMIN_PASSWORD` from `.env` after seeding.

### 4. Create the tables

```powershell
alembic upgrade head
```

### 5. Seed plans, templates and the Super Admin

```powershell
python -m app.db.seed
```

This creates:

- the **Normal** plan ($25) and **Pro** plan ($45, 200 guests). These are starting prices to test, so change them in the database before selling.
- the **Traditional**, **Floral** and **Minimal** templates
- your Super Admin account (password must be 12+ characters)

It is safe to run again: existing rows are not overwritten.

### 6. Start the API

```powershell
uvicorn app.main:app --reload --port 8000
```

- Health check: <http://localhost:8000/api/v1/health> should return `{"status":"ok","database":"ok"}`
- Interactive API docs (development only): <http://localhost:8000/docs>

### 7. Try it in the API docs

1. Call `POST /api/v1/auth/login` with your admin email and password. The response contains a `csrf_token`.
2. For every `POST`, `PATCH` or `DELETE`, send that value in the `X-CSRF-Token` header. The browser keeps the session cookie by itself.
3. Typical flow:
   - `GET /api/v1/admin/plans` and `GET /api/v1/templates` to get the plan and template ids
   - `POST /api/v1/admin/weddings` to create a wedding (starts as `draft`)
   - `POST /api/v1/admin/weddings/{id}/publish` to publish
   - `GET /api/v1/public/weddings/{slug}` to see the public invitation
   - For a Pro wedding: `POST /api/v1/admin/weddings/{id}/guests` or `/guests/import`, then open `GET /api/v1/public/guests/{token}`

## Run the tests

The tests use an in-memory SQLite database, so they do not touch PostgreSQL.

```powershell
cd "C:\Project\working\System Wedding\backend"
.venv\Scripts\Activate.ps1
pytest
```

## API overview

All routes start with `/api/v1`. Errors always look like `{"error": {"code": "...", "message": "..."}}`.

| Area | Routes | Access |
|---|---|---|
| Health | `GET /health` | Public |
| Auth | `POST /auth/login`, `POST /auth/logout`, `GET /auth/me` | Login is public and rate limited |
| Templates | `GET/POST /templates`, `PATCH /templates/{id}`, `GET /admin/plans` | Admin |
| Weddings | `GET/POST /admin/weddings`, `GET /admin/weddings/stats`, `GET/PATCH /admin/weddings/{id}`, `POST .../publish`, `.../unpublish`, `.../archive`, `.../restore` | Admin |
| Guests | `GET/POST /admin/weddings/{id}/guests`, `POST .../import`, `GET .../export`, `PATCH/DELETE .../{guest_id}`, `POST .../{guest_id}/rotate-link` | Admin, Pro only |
| Uploads | `POST /admin/uploads/sign` | Admin |
| Public | `GET /public/weddings/{slug}`, `GET /public/guests/{token}` | Public, published weddings only |

## Frontend setup

Start the backend first (see above), then in a second PowerShell window:

```powershell
cd "C:\Project\working\System Wedding\frontend"
npm install
Copy-Item .env.example .env.local   # API_URL, default http://localhost:8000
npm run dev                          # http://localhost:3000
```

Planned pages: `/admin` (dashboard), `/admin/weddings`, `/admin/weddings/[id]/guests`, `/w/[slug]` (Normal invitation), `/g/[token]` (Pro guest invitation).

Open <http://localhost:3000>. It redirects to `/admin`, where you sign in with the Super Admin from the seed step and see the invitation counts. If you see "Can't reach the API", the backend is not running on `API_URL`.

The browser only talks to the Next.js server. It forwards `/api/v1/*` to the backend (see `frontend/next.config.mjs`), so the login cookie works without CORS settings. In production, set `API_URL` on the frontend host to your backend's address.

Useful commands:

```powershell
npm run typecheck   # TypeScript check without building
npm run build       # production build
```

The admin colours, type and component rules are in `frontend/DESIGN.md`.

## Photo upload (Cloudinary, optional)

1. Create a Cloudinary account and copy the cloud name, API key and API secret into `.env`.
2. In Cloudinary, set a **maximum file size** on the account or upload preset. The 5 MB limit in the API is only checked in the browser, which can be bypassed.
3. Restart the API. `POST /admin/uploads/sign` returns a signed upload; photos go straight from the browser to Cloudinary and never through this API.

Without these keys the endpoint returns `503 uploads_not_configured`, and everything else still works.

## Security notes

- The admin session is a signed, HTTP-only cookie. State-changing requests also need the `X-CSRF-Token` header.
- Login is rate limited per email and IP. The limiter is in memory, so move it to Redis if you run several API instances.
- Guest links are bearer links: anyone who receives one can open it. Use **rotate link** to replace a link that was shared by mistake.
- Public endpoints never return drafts, archived invitations, or other guests' data.
- Interactive docs (`/docs`) are turned off when `ENVIRONMENT=production`.

## Going to production (checklist)

- [ ] Set `ENVIRONMENT=production` and `COOKIE_SECURE=true` (the app refuses to start in production without secure cookies)
- [ ] Serve everything over HTTPS
- [ ] Use a strong, unique `SECRET_KEY` stored outside the repository
- [ ] Set `FRONTEND_ORIGINS` and `PUBLIC_BASE_URL` to your real domain
- [ ] Run `alembic upgrade head` on the production database
- [ ] Create the Super Admin with a strong password, then remove seed passwords from the environment
- [ ] Set up database backups and test a restore
- [ ] Decide and document prices, guest limits, hosting duration and revision terms

## Troubleshooting

| Problem | Fix |
|---|---|
| `SECRET_KEY must be at least 32 characters` | Generate a longer key (step 3) |
| `password authentication failed` or connection refused | Check `DATABASE_URL` and that PostgreSQL is running |
| `relation "users" does not exist` | Run `alembic upgrade head` |
| Login always returns 401 | Run the seed script, and check the email and password |
| Login returns 429 | Too many failed attempts. Wait 15 minutes or restart the API |
| `403 csrf_failed` on a write | Send the `csrf_token` from login in the `X-CSRF-Token` header |
| `503 uploads_not_configured` | Add the Cloudinary keys, or ignore if you do not need photo upload |
| PowerShell will not activate the venv | `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` |


+test