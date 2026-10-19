# Digital Wedding Invitation Platform — MVP Plan

**Project type:** Multi-wedding digital invitation platform  
**Operating model:** Super Admin manages invitations manually  
**Architecture:** Next.js frontend + Python FastAPI backend + PostgreSQL  
**Initial market:** Cambodia  
**Plans:** Normal and Pro  
**Status:** Agreed plan, in progress. Last updated 2026-10-19. Backend is built; frontend scaffold is written but not yet run. See Section 16 for progress and Section 17 for open decisions.

---

## 1. Product Overview

Build one digital wedding invitation platform with a protected Super Admin dashboard. The Super Admin creates and manages invitations for each couple. Customers do not need accounts in the MVP.

The platform uses reusable templates and stores each couple's information in a separate wedding record. All weddings use the same deployed frontend, backend, and database; do not create a separate application for each couple.

### Main goals

- Manage many wedding invitations from one dashboard.
- Reuse templates instead of building a new website for every wedding.
- Offer Normal and Pro plans with a clear difference in guest-link functionality.
- Support Khmer and English invitation content.
- Provide responsive invitation pages that work well on mobile phones.
- Keep each wedding's guest data separate and private.

## 2. Plans and Scope

The following prices are **suggested starting prices to test**, not verified market averages. Confirm guest limits, hosting duration, and revision limits before selling.

### Normal Plan — suggested $20–$29

- Choose one existing template.
- Enter couple names and wedding information.
- Upload wedding photos.
- Add event date, time, venue, and map link.
- Support Khmer and English content.
- Publish one public invitation link.
- Provide a responsive, mobile-friendly page.

Example: `yourdomain.com/w/sok-dara`

Everyone who opens this link sees the same invitation. There is no personalized guest greeting.

### Pro Plan — suggested $39–$49

Includes Normal features, plus:

- Manage a guest list.
- Add guests manually.
- Import guests from CSV.
- Generate a unique link for each guest.
- Display the guest's name on their invitation.
- Copy links individually and export the guest-link list.

Example:

- `yourdomain.com/g/random-token-1` → personalized greeting for one guest.
- `yourdomain.com/g/random-token-2` → personalized greeting for another guest.

Both plans can use the same templates. The main difference is that Pro supports personalized guest links.

### Define before launch

Decide and document:

- Maximum number of guests for Pro.
- Number and size of photos allowed.
- Whether music or video is included.
- How long each invitation stays online.
- How many revisions are included.
- Who pays domain and hosting costs.
- Price for extra changes or guests.

Do not promise unlimited revisions or unlimited storage in a low-cost package.

## 3. Recommended Architecture

Use a simple split frontend/backend architecture. The frontend displays the admin dashboard and public invitations. The backend owns authentication, business rules, validation, and database access.

```text
Admin / Wedding Guests
          |
          v
Frontend — Next.js + TypeScript + Tailwind CSS
          |
          | HTTPS / JSON API requests
          v
Backend — Python + FastAPI
          |
          +---------------------+
          |                     |
          v                     v
PostgreSQL Database       Image Storage
(weddings, plans,         (Cloudinary or compatible
 templates, guests)        object storage)
```

### Recommended stack

| Area | Technology | Purpose |
|---|---|---|
| Frontend | Next.js + TypeScript | Admin dashboard and public invitation pages |
| Styling | Tailwind CSS | Responsive UI and reusable styles |
| Backend API | Python + FastAPI | API endpoints, business logic, and authorization |
| Database | PostgreSQL | Store platform data and relationships |
| ORM | SQLAlchemy | Read and write database records from Python |
| Migrations | Alembic | Track and apply database schema changes |
| Validation | Pydantic | Validate API input and output data |
| Image storage | Cloudinary or compatible object storage | Store uploaded photos outside the database |
| Hosting | Any suitable Next.js host + Python-compatible API host | Deploy frontend and backend separately |

Use a single backend API and one database. Avoid microservices, a drag-and-drop editor, or separate deployments for each wedding in the MVP.

### Responsibilities

**Frontend**
- Render the admin dashboard, forms, and invitation templates.
- Call the FastAPI backend using HTTP requests.
- Show loading, validation, and error states.
- Never rely on frontend-only checks for security or plan restrictions.

**Backend**
- Authenticate the Super Admin.
- Validate requests and enforce plan rules.
- Create and update weddings, templates, guests, and guest links.
- Ensure public visitors can only access published invitations.
- Resolve guest tokens securely and return only the required invitation data.

**Database**
- Store structured records and relationships.
- Enforce unique identifiers and foreign-key relationships.
- Keep guest records associated with the correct wedding.

## 4. Super Admin Dashboard

The Super Admin manages the complete workflow. The MVP needs only one protected Super Admin account; additional staff roles can be added later.

### Dashboard

Show basic counts and status information:

- Total weddings.
- Draft invitations.
- Published invitations.
- Normal and Pro invitations.

### Template Management

- View and preview templates.
- Activate or deactivate templates.
- Reuse templates across multiple weddings.
- Store a stable key for each supported template.

### Wedding Management

- Create and edit wedding records.
- Assign a plan.
- Select a template.
- Enter wedding content and upload photos.
- Preview invitations, including drafts before publishing. *Not built yet; see Section 17.1.*
- Publish, unpublish, or archive invitations.

### Guest Management — Pro only

- Add, edit, and remove guests.
- Import a guest list from CSV.
- Generate unique guest links.
- Copy individual links.
- Export guest names and links.

### Settings

- Configure plan limits and default language settings.
- Manage basic platform settings.
- Configure publishing defaults.

*Status: not built. Plan prices and guest limits currently live in the `plans` table and are changed in the database. See Section 17.3.*

## 5. End-to-End Business Workflow

1. **Receive an order:** Confirm the couple's details and selected plan.
2. **Create a wedding record:** Assign a unique slug, such as `sok-dara`.
3. **Select a template:** Choose an existing design from the template library.
4. **Enter content:** Add names, event schedule, venue, map, photos, and language settings.
5. **For Pro:** Add the guest list and generate unique links.
6. **Preview and test:** Check the invitation on mobile and desktop; verify content, photos, and links.
7. **Publish:** Change the status to `published` after review and approval.
8. **Deliver:** Send the Normal shared link or Pro guest links to the customer.

Keep invitations in `draft` status until reviewed. Public endpoints must not return draft or archived invitations.

## 6. Template Architecture

Build reusable React components rather than a separate codebase for each wedding.

Possible initial templates:

1. Floral — pink and ivory, romantic.
2. Traditional — gold and cream, Khmer-inspired.
3. Minimal — clean, modern typography.
4. Luxury — burgundy and gold.

Start with three templates if time is limited.

*Currently seeded: Traditional, Floral and Minimal. Luxury is deferred.*

Example component names:

- `FloralTemplate`
- `TraditionalTemplate`
- `MinimalTemplate`
- `LuxuryTemplate`

Each template receives wedding content as props. The wedding record stores the selected `template_id`; the frontend renders the selected approved component based on its stable `template_key`.

Do not execute arbitrary code or accept component names from untrusted input. The backend should return a known template key and content; the frontend maps that key to an approved component.

## 7. Database Design

Use PostgreSQL with SQLAlchemy models and Alembic migrations. The following tables are a practical starting point. `media_assets` can be deferred if initial photo requirements are simple.

### 7.1 `users`

Purpose: Super Admin login.

Suggested fields:

- `id` — UUID primary key.
- `name`.
- `email` — unique.
- `password_hash`.
- `role`.
- `created_at`.

### 7.2 `plans`

Purpose: Define Normal and Pro plans.

Suggested fields:

- `id` — UUID primary key.
- `name` — `normal` or `pro`.
- `price`.
- `guest_limit` — nullable for Normal, with an explicit limit for Pro.
- `features` — optional JSON for configurable features.
- `is_active`.
- `created_at`, `updated_at`.

Plan rules can be enforced in backend service code. Avoid building a complicated subscription engine before it is needed.

### 7.3 `templates`

Purpose: Reusable invitation designs.

Suggested fields:

- `id` — UUID primary key.
- `name`.
- `slug` — unique.
- `preview_image`.
- `template_key` — maps to an approved frontend template component.
- `is_active`.
- `created_at`, `updated_at`.

### 7.4 `weddings`

Purpose: Main record for each couple.

Suggested fields:

- `id` — UUID primary key.
- `plan_id` — foreign key to `plans`.
- `template_id` — foreign key to `templates`.
- `created_by` — optional foreign key to `users`.
- `slug` — unique public slug for Normal invitations.
- `couple_names`.
- `wedding_date`.
- `venue_name`.
- `venue_address`.
- `map_url`.
- `language` or language settings.
- `content` — JSON for flexible invitation sections and content.
- `status` — `draft`, `published`, or `archived`.
- `plan_price_at_purchase` — optional, to preserve the agreed price if plan prices change.
- `created_at`, `updated_at`.

Keep frequently searched fields such as slug, date, and status in regular columns. Use JSON for flexible content rather than putting every field into JSON.

### 7.5 `guests`

Purpose: Pro guest list and unique links.

Suggested fields:

- `id` — UUID primary key.
- `wedding_id` — foreign key to `weddings`.
- `guest_name`.
- `token_hash` — unique. SHA-256 of the guest token.
- `name_key` — case-folded guest name. Unique together with `wedding_id`, so a wedding cannot have the same guest twice.
- `token_version` — whole number, starts at 0. Increasing it issues a new link and stops the old one.
- `created_at`, `updated_at`.

Use a long, random, hard-to-guess token for each guest link. Store a hash of the token where practical, and validate it on the server. Each guest must belong to exactly one wedding.

**Implemented design:** a guest token is an HMAC of the guest id and `token_version`, keyed with `SECRET_KEY`. The database stores only the SHA-256 hash for lookups, and the admin can always show or export the same link again. Trade-offs:

- Changing `SECRET_KEY` invalidates every guest link already shared, so keep it stable and backed up.
- To replace one leaked link, use rotate-link. It bumps `token_version`.
- A purely random token would need the plain token stored somewhere if the admin must re-show links later. The HMAC design avoids that.

### 7.6 `media_assets` (optional)

Purpose: Track uploaded images and other supported assets.

Suggested fields:

- `id` — UUID primary key.
- `wedding_id` — foreign key to `weddings`.
- `storage_key` or provider asset ID.
- `media_type`.
- `created_at`.

Store image files in image/object storage, not directly in PostgreSQL. Store only their references and metadata in the database.

### Relationship summary

```text
plans      1 ---- many weddings
templates  1 ---- many weddings
weddings   1 ---- many guests
weddings   1 ---- many media_assets
users      1 ---- many weddings (optional created_by reference)
```

### Database rules

- Each wedding has one plan and one selected template.
- Each wedding slug must be unique.
- Each guest belongs to one wedding.
- Only Pro weddings can use guest-link features.
- Do not expose guest lists through public endpoints.
- Enforce constraints and plan rules on the backend, not only in the UI.

## 8. API Design

Use a versioned API prefix such as `/api/v1`. Return JSON responses and consistent error formats. Use Pydantic schemas to validate request bodies and response data.

Suggested endpoints:

| Method | Endpoint | Purpose | Access |
|---|---|---|---|
| `POST` | `/api/v1/auth/login` | Sign in Super Admin | Public endpoint with rate limiting |
| `POST` | `/api/v1/auth/logout` | End admin session | Admin |
| `GET` | `/api/v1/auth/me` | Get current admin | Admin |
| `GET` | `/api/v1/templates` | List active templates | Admin or public as needed |
| `POST` | `/api/v1/templates` | Create a template record | Admin |
| `GET` | `/api/v1/admin/weddings` | List and filter weddings | Admin |
| `POST` | `/api/v1/admin/weddings` | Create a wedding | Admin |
| `GET` | `/api/v1/admin/weddings/{id}` | Get wedding details | Admin |
| `PATCH` | `/api/v1/admin/weddings/{id}` | Update wedding | Admin |
| `POST` | `/api/v1/admin/weddings/{id}/publish` | Publish wedding | Admin |
| `POST` | `/api/v1/admin/weddings/{id}/guests/import` | Import guest CSV | Admin, Pro only |
| `GET` | `/api/v1/admin/weddings/{id}/guests` | List guests and links | Admin, Pro only |
| `POST` | `/api/v1/admin/weddings/{id}/guests` | Add guest | Admin, Pro only |
| `GET` | `/api/v1/public/weddings/{slug}` | Get published Normal invitation | Public |
| `GET` | `/api/v1/public/guests/{token}` | Resolve personalized guest invitation | Public with token |

These are suggested endpoints, not a requirement to implement all of them on day one. Add delete/archive operations and template editing endpoints when needed. Never return `token_hash` to the frontend.

### Implemented endpoints beyond the table above

All paths start with `/api/v1`. Every route here needs the Super Admin session, and writes also need the `X-CSRF-Token` header.

| Method | Endpoint | Purpose |
|---|---|---|
| `GET` | `/health` | Health check (public) |
| `PATCH` | `/templates/{id}` | Rename, change preview image, activate or deactivate a template |
| `GET` | `/admin/plans` | List active plans |
| `GET` | `/admin/weddings/stats` | Dashboard counts by status and plan |
| `POST` | `/admin/weddings/{id}/unpublish` | Move a published wedding back to draft |
| `POST` | `/admin/weddings/{id}/archive` | Archive a draft or published wedding |
| `POST` | `/admin/weddings/{id}/restore` | Move an archived wedding back to draft |
| `GET` | `/admin/weddings/{id}/guests/export` | Download guest names and links as CSV |
| `PATCH` | `/admin/weddings/{id}/guests/{guest_id}` | Rename a guest |
| `DELETE` | `/admin/weddings/{id}/guests/{guest_id}` | Remove a guest |
| `POST` | `/admin/weddings/{id}/guests/{guest_id}/rotate-link` | Replace a guest's link |
| `POST` | `/admin/uploads/sign` | Sign a direct browser upload to Cloudinary |

Notes:

- `GET /templates` is Admin-only for now. The public pages only need the `template_key` that comes with the invitation.
- Allowed status changes: publish from draft or archived; unpublish from published; archive from draft or published; restore from archived.
- Publishing requires the wedding date and venue name. The link name (slug) is locked after the first publish so shared links keep working.
- Moving a wedding from Pro to Normal is refused while it still has guests.

## 9. URL Structure

Use one domain for the platform. The frontend pages call the backend API for their data.

| Frontend URL | Purpose |
|---|---|
| `/admin` | Super Admin login/dashboard |
| `/admin/templates` | Manage templates |
| `/admin/weddings` | Manage wedding invitations |
| `/admin/weddings/new` | Create a wedding |
| `/admin/weddings/[id]/guests` | Manage Pro guest links |
| `/w/[slug]` | Public Normal invitation |
| `/g/[token]` | Public personalized Pro invitation |

Backend API routes use the `/api/v1` prefix. The exact route structure can be adjusted during implementation. Keep public invitation URLs stable after sharing them.

## 10. Security and Privacy Requirements

- Protect every admin page and admin API with authentication and authorization.
- Hash passwords with a suitable password-hashing algorithm; never store plain-text passwords.
- Prefer secure, HTTP-only cookies for browser sessions, with `Secure` and appropriate `SameSite` settings in production. Protect cookie-based state-changing requests against CSRF.
- Configure CORS to allow only the intended frontend origin(s).
- Rate-limit login attempts and validate all request data on the backend.
- Generate long, random guest tokens. Store token hashes in the database where practical.
- Validate each token on the server and resolve the guest only within the correct wedding.
- Never expose the full guest list through public pages or APIs.
- Validate uploaded files and CSV files, restrict file types, and limit file sizes.
- Use HTTPS and environment variables for secrets. Do not commit `.env` files.
- Back up the database and test that backups can be restored.
- Do not allow public visitors to access drafts or archived invitations.
- A guest link is a shareable bearer link, not proof of identity. Anyone who receives a forwarded link may be able to open it.
- Keep uploaded photos and guest information limited to what is needed for the invitation.

## 11. Project Folder Structure

Keep the frontend and backend in separate top-level folders so each can be installed, tested, and deployed independently.

```text
wedding-platform/
├── frontend/                         # Next.js + TypeScript + Tailwind CSS
│   ├── public/
│   ├── src/
│   │   ├── app/
│   │   │   ├── admin/
│   │   │   │   ├── templates/
│   │   │   │   └── weddings/
│   │   │   ├── w/[slug]/
│   │   │   └── g/[token]/
│   │   ├── components/
│   │   │   ├── admin/
│   │   │   ├── templates/
│   │   │   └── ui/
│   │   ├── lib/
│   │   │   └── api-client.ts
│   │   └── types/
│   ├── .env.example
│   └── package.json
│
├── backend/                          # Python + FastAPI
│   ├── app/
│   │   ├── main.py
│   │   ├── core/
│   │   │   ├── config.py
│   │   │   └── security.py
│   │   ├── api/
│   │   │   ├── deps.py
│   │   │   └── routes/
│   │   │       ├── auth.py
│   │   │       ├── templates.py
│   │   │       ├── weddings.py
│   │   │       ├── guests.py
│   │   │       └── public.py
│   │   ├── models/
│   │   ├── schemas/
│   │   ├── services/
│   │   └── db/
│   │       ├── session.py
│   │       └── base.py
│   ├── alembic/
│   ├── tests/
│   ├── requirements.txt
│   └── .env.example
│
├── docs/
│   └── project-plan.md
├── .gitignore
└── README.md
```

This is a suggested structure. Create folders when they are needed; do not build every module before the first working feature.

*Current repository: the project root is `System Wedding/`, and this plan file sits in the root rather than in `docs/`. The backend also has `services/`, `schemas/`, `core/errors.py` and `core/ratelimit.py`, which the tree above does not show.*

## 12. Development Roadmap

*Updated 2026-10-19. `[x]` means done. An unticked item with an italic note is partly done, usually backend finished and screen not built.*

### Phase 1 — Foundation

- [x] Create the repository and `frontend/` and `backend/` folders. *(Folders and `.gitignore` exist. Git history not checked.)*
- [ ] Set up Next.js, TypeScript, and Tailwind CSS in `frontend/`. *(Files written by hand: config, layout, design tokens, UI components. Tick it after `npm install` and `npm run dev` work.)*
- [x] Set up Python virtual environment and FastAPI in `backend/`.
- [x] Configure PostgreSQL connection and environment variables.
- [x] Set up SQLAlchemy models and Alembic migrations.
- [x] Add a health-check endpoint, such as `/api/v1/health`.
- [ ] Connect the frontend to the backend API. *(API client, same-origin proxy and an admin sign-in and stats screen are written. Tick it after signing in works.)*
- [x] Build secure Super Admin authentication and protect admin APIs. *(Backend done. A basic sign-in screen is written in the frontend but not yet run.)*

### Phase 2 — Templates and Wedding Data

- [x] Create database models and migrations for users, plans, templates, and weddings. *(Guests are included too.)*
- [ ] Build the first three reusable invitation templates.
- [ ] Build template preview pages.
- [ ] Build wedding creation and editing forms. *(Backend create and update APIs done; forms not built.)*
- [ ] Add photo upload and validation. *(Backend signing endpoint done; upload screen not built.)*
- [ ] Support Khmer and English content. *(Backend stores `km`, `en` and `bilingual`; display rules are open, see Section 17.4.)*

### Phase 3 — Normal Plan

- [ ] Create a wedding record and select a template. *(Backend done; admin screen not built.)*
- [ ] Render a public invitation at `/w/[slug]` using the public API.
- [x] Support draft, published, and archived states. *(Backend done, including unpublish and restore.)*
- [x] Confirm public API endpoints only return published invitations. *(Covered by automated tests in `backend/tests`.)*
- [ ] Test the invitation on phones and desktop.

### Phase 4 — Pro Plan

- [x] Build guest management. *(Backend done. The admin screen is not built.)*
- [x] Add CSV import and validation. *(Backend done: UTF-8 only, 1 MB, 2,000 rows, duplicates skipped, all-or-nothing.)*
- [x] Generate unique guest tokens securely.
- [ ] Render personalized pages at `/g/[token]`.
- [ ] Add copy-link and export functionality. *(Backend CSV export done; copy-link button not built.)*
- [x] Enforce guest limits and Pro-only access in the backend.

### Phase 5 — Launch

- [ ] Test authentication and authorization.
- [ ] Verify guests cannot access other guests' private data.
- [ ] Verify unpublished invitations are not public.
- [ ] Configure production hosting, environment variables, CORS, and HTTPS.
- [ ] Set up database backups and a restore procedure.
- [ ] Test with real phones and sample wedding records.
- [ ] Document prices, guest limits, hosting duration, and revision terms.

## 13. MVP Features to Leave for Later

Do not build these unless customers specifically need them:

- Customer accounts and customer dashboards.
- RSVP and attendance tracking.
- Online payment integration.
- Analytics and guest tracking.
- Drag-and-drop template editor.
- Separate application deployment for each wedding.
- Complex subscriptions and automated billing.
- Advanced staff roles and permissions.

These features increase development and support work. Validate the basic product first.

## 14. Launch Checklist

Before accepting a real order:

- [ ] Super Admin can sign in securely.
- [ ] Admin can create, edit, preview, publish, unpublish, and archive a wedding.
- [ ] Admin can select an active template.
- [ ] Normal invitations use one shared link.
- [ ] Pro invitations generate a different link per guest.
- [ ] Each guest link displays the correct guest name.
- [ ] Invalid tokens do not reveal guest or wedding data.
- [ ] Wedding records and guest links are isolated correctly.
- [ ] Khmer and English text render correctly.
- [ ] Photos load reliably on mobile.
- [ ] Draft and archived invitations are not publicly accessible.
- [ ] Guest import rejects invalid files and handles duplicate rows safely.
- [ ] Backend API validates and authorizes all admin operations.
- [ ] Database backup and restoration have been tested.
- [ ] Pricing, guest limits, hosting duration, and revision terms are documented.

## 15. Final Recommendation

Build **Normal first**, then add Pro. Start with three reusable templates, one Super Admin account, and one shared platform. Once the Normal invitation workflow is reliable, add CSV import and unique guest links for Pro.

The agreed architecture is:

> One Next.js frontend, one Python FastAPI backend, and one PostgreSQL database shared by all weddings, with separate records for each couple and reusable invitation templates.

This approach keeps the system organized for a solo developer while allowing the frontend and backend to be developed, tested, and deployed separately.

## 16. Current Progress

Updated 2026-10-19.

| Area | Status | Notes |
|---|---|---|
| Backend foundation (config, database, models, Alembic) | Done | |
| Backend APIs | Done | Automated tests are in `backend/tests`. The last recorded run had one failing test, caused by SQLite dropping time zones inside the test itself. The test was fixed on 2026-10-19; run `pytest` again to confirm. |
| README | Done | Covers backend and frontend setup. |
| Frontend scaffold and design system | Written, not yet run | Next.js, Tailwind, admin design tokens, base components, API client, and an admin sign-in and stats screen. Run `npm install` then `npm run dev` to confirm. Design notes are in `frontend/DESIGN.md`. Template styles still need Section 17.5. |
| Admin screens | Not started | Login, dashboard, weddings, guests, templates. |
| Public invitation pages and first templates | Not started | `/w/[slug]` and `/g/[token]`. |
| Launch work (Phase 5) | Not started | |

## 17. Open Decisions and Gaps

These items were missing or undecided in the original plan. Each one says what is known, and whether it is a proposal or still needs a decision from the owner. Nothing marked "Proposed" is final until it is accepted.

### 17.1 Preview a draft before publishing

- **Gap:** workflow step 6 says to preview before publishing, but the public API hides drafts. Nothing lets the admin see a draft rendered.
- **Proposed:** an admin-only page at `/admin/weddings/[id]/preview`. It loads the wedding from the admin API and renders it with the same template components as the public page. A small mapper turns the admin response into the same props the public page receives, so the preview matches what guests will see. For Pro weddings, the preview can show a sample guest name.
- **Status:** not built.

### 17.2 How the browser reaches the API (login cookie)

- **Gap:** the admin session is a `SameSite=lax` cookie. That works on `localhost`. In production it is not sent if the frontend and API are on unrelated domains, for example one host for Next.js and another for FastAPI.
- **Option A:** put both under one parent domain, such as `app.example.com` and `api.example.com`, and set the cookie accordingly.
- **Option B:** let Next.js forward `/api/v1/*` to the backend, so the browser only talks to one origin. Cookies are then first-party and CORS is no longer needed.
- **Default chosen:** Option B, because it has the fewest moving parts. It is set up in `frontend/next.config.mjs`. Change it if you prefer Option A.

### 17.3 Settings page

- **Gap:** Section 4 lists plan limits, default language and publishing defaults, but no endpoint or screen exists.
- **Default chosen:** leave the settings page out of the first release. Change prices and guest limits directly in the `plans` table, and revisit when it becomes a real chore.

### 17.4 Invitation content and language rules

The backend already accepts these sections in a wedding's `content`:

| Section | Details |
|---|---|
| `couple_names_km` | Couple names in Khmer. The regular `couple_names` field holds the main names. |
| `greeting`, `families`, `closing_note` | Text in `en` and `km`. |
| `hero_photo` | One https image link. |
| `gallery` | Up to 12 https image links. |
| `events` | Up to 8 events. Each has a title (`en`, `km`), start time, venue name, address and map link. |

The wedding `language` is `km`, `en` or `bilingual`.

- **Decision needed:** what a template shows when text exists in only one language, and how `bilingual` is laid out (both languages together, or a toggle for the guest).
- **Decision needed:** which sections each of the three templates shows, and which are required before publishing. Today only the wedding date and venue name are required.

### 17.5 Frontend design brief

- **Gap:** `Frontend Design.md` is a general design guide, not a design for this product. The plan has no palette, fonts or template layouts.
- **Needed before building the templates:** a short brief with a name and mood for each template (Traditional, Floral, Minimal), a colour palette per template, fonts that render Khmer well, and the look of the admin dashboard.
- **Font candidates to test:** Google Fonts such as Kantumruy Pro, Battambang, Moul and Noto Serif Khmer. Check Khmer rendering on real phones before choosing.
- **Decision needed:** style preferences for each template.
- **Done for the admin only:** colours, type and component rules are in `frontend/DESIGN.md` (teal primary, Kantumruy Pro for Khmer and Latin). These were chosen as defaults to unblock the scaffold and can be changed. Template palettes and layouts are still open.

### 17.6 Business terms to define before launch

The original list in Section 2 is still unanswered. The code already assumes some values:

| Item | Current value in the code | Status |
|---|---|---|
| Plan prices | Normal $25, Pro $45 (seeded starting values) | Decision needed |
| Pro guest limit | 200 | Decision needed |
| Photo size | 5 MB, checked in the browser only. Also set a maximum on the Cloudinary account. | Decision needed |
| Photos per invitation | 1 hero photo plus up to 12 gallery photos | Decision needed |
| Music or video | Not supported | Decision needed |
| How long an invitation stays online | Not defined. The backend has no expiry. | Decision needed |
| Revisions included | Not defined | Decision needed |
| Who pays domain and hosting | Not defined | Decision needed |
| Price for extra changes or guests | Not defined | Decision needed |

### 17.7 Cambodia-specific features to consider

None of these are in scope until confirmed:

- Multi-day weddings. The `events` list already supports up to 8 events.
- Khmer lunar date display.
- Gift or QR payment details (for example a Bakong KHQR code).
- Background music.
- Link previews when an invitation is shared on Telegram or Facebook (title and image).
- A share button for Telegram and Facebook.

**Decision needed:** which of these, if any, belong in the MVP.
