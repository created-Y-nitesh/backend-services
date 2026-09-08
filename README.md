# Nitesh Digital Studio — Backend API

FastAPI + MongoDB + Razorpay + Gemini + Telegram + Google Apps Script

Production — three separately deployed pieces, one backend serving both browser origins:

| Piece | Folder | Host | URL |
|---|---|---|---|
| Public site | `frontend/` | InfinityFree | `https://techbyniteshh.wuaze.com` |
| Admin console | `admin/` | InfinityFree (subdomain) | `https://admin.tech-by-niteshh.xo.je` |
| API | `backend/` | Vercel (serverless) | `https://backend-services-eosin.vercel.app` |

The admin console is deployed to its own origin so that a vulnerability in
(or defacement of) the public site cannot reach the admin UI, and so the
admin host can be blanket-`noindex`ed and firewalled independently. It is
*not* a second security boundary on its own: every `/api/v1/admin/*` route
is guarded server-side by `Depends(require_admin)`, which is what actually
enforces the ADMIN role.

---

## Stack

| Layer | Technology |
|---|---|
| API | FastAPI (Python) |
| Database | MongoDB (Motor async) — the single source of truth |
| Auth | JWT — HttpOnly cookie, with a Bearer-token fallback for cross-domain |
| Payments | Razorpay (order creation server-side, webhook-verified) |
| AI Assistant | Gemini 2.5 Flash |
| Sheets Sync | Google Apps Script Web App (FastAPI never touches Sheets directly) |
| Notifications | Telegram Bot API |
| Rate limiting | slowapi |

---

## Setup

### 1. Clone and install

```bash
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

### 2. Configure environment

```bash
cp .env.example .env
# Fill in all values in .env
```

Required values:
- `MONGODB_URI` — MongoDB Atlas connection string
- `JWT_SECRET` — Generate with: `openssl rand -hex 64`
- `TELEGRAM_BOT_TOKEN` + `TELEGRAM_ADMIN_CHAT_ID` — From @BotFather
- `GEMINI_API_KEY` — From Google AI Studio (aistudio.google.com)
- `PAYMENT_PUBLIC_KEY` + `PAYMENT_SECRET_KEY` + `PAYMENT_WEBHOOK_SECRET` — From Razorpay dashboard (webhook secret is a *separate* value from the API secret — see below)
- `GOOGLE_APPS_SCRIPT_URL` + `GOOGLE_APPS_SCRIPT_SECRET` — See step 4
- `FRONTEND_URL` — `https://techbyniteshh.wuaze.com` (public site origin)
- `ADMIN_URL` — `https://admin.tech-by-niteshh.xo.je` (admin console origin; also used to build the "Open Admin Console" links in Telegram alerts)
- `ALLOWED_ORIGINS` — both of the above, comma-separated. `FRONTEND_URL` and `ADMIN_URL` are added to the CORS list automatically, so listing them here is belt-and-braces; add any further origin (a `www.` variant, a staging host) explicitly.

### 3. Create admin account

There is no public admin registration endpoint. Bootstrap the one admin account directly against the database:

```bash
python -m app.scripts.create_admin
```

### 4. Deploy Google Apps Script

1. Go to [script.google.com](https://script.google.com)
2. Create a new project bound to (or create) the Google Sheet that will hold `Users`, `Certifications`, `Contacts` tabs
3. Paste the contents of `Code.gs`
4. **Project Settings → Script Properties** → add:
   - Key: `APPS_SCRIPT_SECRET`, Value: a strong random string — this must exactly match `GOOGLE_APPS_SCRIPT_SECRET` in `.env`
5. **Deploy → New Deployment** → Type: **Web app**
   - Execute as: **Me**
   - Who has access: **Anyone**
6. Copy the Web App URL → paste into `GOOGLE_APPS_SCRIPT_URL` in `.env`

The frontend never sees this secret and never calls Apps Script directly — only FastAPI does, via `app/services/apps_script.py`.

### 5. Run

```bash
# Development
uvicorn app.main:app --reload --port 8000

# Production
uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 4
```

API docs (non-production only): `http://localhost:8000/api/docs`

---

## Deploying to Vercel

The repo ships with `vercel.json` and `api/index.py`; `@vercel/python` picks
up `api/index.py`, finds the module-level `app`, and serves it as one
serverless function that every route is rewritten to.

### 1. Allow Vercel to reach MongoDB Atlas

**Do this first — without it every request fails.** Vercel functions run
from rotating IPs, so a fixed allow-list entry cannot work:

> Atlas → **Network Access** → **Add IP Address** → **Allow access from
> anywhere** (`0.0.0.0/0`) → Confirm.

The database is still protected by the SRV connection string's username and
password. Until this is set, Atlas rejects the TLS handshake and `/health`
reports `"db": "error"`.

### 2. Set the environment variables

`.env` is **not** uploaded to the function (it is gitignored, and
`.vercelignore` excludes it). Add every key from `.env.example` under
**Project Settings → Environment Variables**, for the Production environment:

| Variable | Value |
|---|---|
| `APP_ENV` | `production` |
| `MONGODB_URI` | the Atlas SRV string |
| `MONGODB_DATABASE` | `nitesh_studio` |
| `JWT_SECRET` | 64 random bytes (`openssl rand -hex 64`) |
| `FRONTEND_URL` | `https://techbyniteshh.wuaze.com` |
| `ADMIN_URL` | `https://admin.tech-by-niteshh.xo.je` |
| `ALLOWED_ORIGINS` | `https://techbyniteshh.wuaze.com,https://admin.tech-by-niteshh.xo.je` |
| `COOKIE_SAMESITE` | `none` |
| `COOKIE_SECURE` | `true` |
| `AUTO_CREATE_INDEXES` | `false` |
| `GOOGLE_APPS_SCRIPT_URL` / `GOOGLE_APPS_SCRIPT_SECRET` | see step 4 of Setup |
| `TELEGRAM_BOT_TOKEN` / `TELEGRAM_ADMIN_CHAT_ID` | from @BotFather |
| `GEMINI_API_KEY` | from aistudio.google.com |
| `GEMINI_MODEL` | `gemini-2.5-flash` |
| `PAYMENT_*` | from the Razorpay dashboard |

`ALLOWED_ORIGINS` must list **both** frontend origins exactly (scheme +
host, no trailing slash). CORS with credentials cannot use a wildcard, so an
origin that is missing here is simply blocked by the browser. Forgetting the
admin origin is the classic symptom: the public site works and the admin
console fails every request with a CORS error.

### 3. Deploy and verify

```bash
vercel --prod
curl https://<your-deployment>.vercel.app/health
# {"status":"ok","env":"production","version":"1.0.0","db":"ok"}
```

`"db":"error"` means the app booted but cannot reach Atlas — revisit step 1
and the `MONGODB_URI` value. The app deliberately still starts in that state
so `/health` can report the fault instead of the whole function crashing.

### 4. Create the indexes (once)

The FastAPI lifespan is not a reliable place to build indexes on a
serverless platform — it would re-run on every cold start — so
`AUTO_CREATE_INDEXES` is off in production. Run this once from your machine,
with the production `MONGODB_URI` in `.env`:

```bash
python -m app.scripts.init_db
```

### 5. Create the admin account (once)

```bash
python -m app.scripts.create_admin
```

### 6. Point the two frontends at the deployment

There are exactly **two** files holding the API URL, one per frontend:

- `frontend/js/config.js` → `API_BASE_URL`
- `admin/js/config.js` → `API_BASE_URL`

Both already target `https://backend-services-eosin.vercel.app/api/v1`. If
the deployment URL changes, those two lines are the only things to update.

---

## Frontend on InfinityFree

Upload the **contents** of `frontend/` into the public site's `htdocs/` —
`index.html` must sit at the domain root, because every page links its
assets root-absolutely (`/css/base.css`, `/js/main.js`). The included
`.htaccess` forces HTTPS, sets the JavaScript MIME type that
`<script type="module">` requires, and maps `/about` to `/about.html`.

`frontend/` contains **no admin files** — the console was moved out to the
top-level `admin/` folder when it got its own host.

---

## Admin console on its own subdomain

Create `admin.tech-by-niteshh.xo.je` in the InfinityFree control panel
(Subdomains → add), wait for the SSL certificate to be issued, then upload
the **contents** of `admin/` into *that* subdomain's `htdocs/`. As with the
public site, the files go at the host root: `index.html`, `login.html`,
`admin.js`, `admin.css`, `css/`, `js/`.

### Why the console carries its own copy of `js/` and `css/`

A different origin cannot import the public site's modules, and
`/js/api/client.js` would simply 404 on the admin host. So `admin/js/`
holds copies of the five modules the console actually uses (`api/client.js`,
`api/token-store.js`, `api/auth.js`, `components/toast.js`,
`components/confirm.js`, `components/modal.js`, `core/utils.js`) plus its own
`js/config.js`. **These are copies, not links** — a change to
`frontend/js/api/client.js` has to be mirrored into `admin/js/api/client.js`
by hand.

### Why the console needs its own `login.html`

`localStorage` is partitioned per origin. A token written by
`techbyniteshh.wuaze.com` is unreadable from `admin.tech-by-niteshh.xo.je`,
so the Bearer fallback (see below) can only be populated by a sign-in that
happens *on the admin host*. `admin/login.html` does exactly that, and
refuses — and immediately logs out — any account whose role is not `ADMIN`.

### Why the frontends and backend being on different domains matters

The public site, the admin console and `*.vercel.app` are all different
registrable domains, so the auth cookie is a **third-party cookie** for both
frontends. Two things follow, and both are already handled:

1. The cookie is issued `SameSite=None; Secure` (`COOKIE_SAMESITE=none`).
   With the default `Lax` the browser would never send it back at all.
2. Safari blocks third-party cookies outright and Chrome does whenever the
   user has them disabled, so `/auth/login` and `/auth/refresh` also return
   the tokens in the response body. Each frontend mirrors them into its own
   origin's `localStorage` (`js/api/token-store.js`) and sends
   `Authorization: Bearer …`, which the backend accepts as an equal
   alternative. The cookie is used when the browser allows it; the header is
   the fallback when it does not.

Putting the API on a subdomain of a frontend's domain (e.g.
`api.tech-by-niteshh.xo.je`) would make that pair same-site and remove the
need for the fallback — but InfinityFree cannot proxy to Vercel, so the
multi-domain setup stands.

### CORS

`ALLOWED_ORIGINS` must list each frontend origin exactly (scheme + host, no
trailing slash); `FRONTEND_URL` and `ADMIN_URL` are folded in automatically.
CORS with credentials cannot use a wildcard, so an origin that is missing is
simply blocked by the browser — the symptom is a console CORS error on the
admin host while the public site works fine.

---

## Razorpay webhook setup

**Do not configure this until `/health` reports `"db":"ok"`** (see *Deploying to Vercel*).

Razorpay Dashboard → **Account & Settings → Webhooks → Add New Webhook**:
- URL: `https://backend-services-eosin.vercel.app/api/v1/webhooks/payment/razorpay`
  (never the frontend host — `techbyniteshh.wuaze.com` is InfinityFree, not FastAPI)
- Secret: generate a new dedicated secret here — this is **not** the same as `PAYMENT_SECRET_KEY`. Copy it into `PAYMENT_WEBHOOK_SECRET`.
- Events to select: `payment.captured`, `payment.failed`, `refund.created`
  - Deliberately **not** `payment.authorized` — an authorized payment can still fail to capture, so only `payment.captured` drives the success flow.
- Save, then use **Test Mode** first and verify a test event arrives with a `200` response before ever pointing Razorpay at Live Mode.

### Webhook processing behavior

1. Raw request body is read and `X-Razorpay-Signature` verified via HMAC-SHA256 against `PAYMENT_WEBHOOK_SECRET` — **before** any JSON parsing.
2. Invalid/missing signature → `400`. Malformed JSON → `400`. Anything else → the event is recorded (deduplicated by Razorpay event id, or a payload hash if none is present) and `200` is returned immediately.
3. Actual business logic (MongoDB update, project/milestone update, client notification, Telegram alert) runs in a FastAPI `BackgroundTask` *after* the response is sent — Razorpay is never kept waiting on Mongo or Telegram latency.
4. The SUCCESS transition is an atomic `find_one_and_update` filtered on `status != SUCCESS`, so two near-simultaneous deliveries of the same webhook can't both "win" and double-process.
5. The Telegram duplicate guard is likewise atomic (`telegram_notified_at: null → "pending"` in one update) — only the delivery that wins that flip ever calls Telegram.
6. If Telegram is down, the payment stays `SUCCESS` regardless — notification delivery is decoupled from the business transaction, and the claim is released for a later delivery to retry.

---

## API Routes

### Auth
| Method | Route | Auth | Description |
|---|---|---|---|
| POST | `/api/v1/auth/signup` | — | Register client (rate-limited) |
| POST | `/api/v1/auth/login` | — | Login (rate-limited) |
| POST | `/api/v1/auth/logout` | Cookie | Logout |
| POST | `/api/v1/auth/refresh` | Cookie | Refresh token |
| GET | `/api/v1/auth/me` | Cookie | Current user |
| PUT | `/api/v1/auth/profile` | Cookie | Update own name/telegram/company/country/phone (syncs to Sheets) |
| POST | `/api/v1/auth/change-password` | Cookie | Change own password |
| POST | `/api/v1/auth/forgot-password` | — | Issues a reset token (no email transport configured) |
| POST | `/api/v1/auth/reset-password` | — | Consume a reset token |

### Project Requests / Client Projects (auth required)
| Method | Route | Description |
|---|---|---|
| POST | `/api/v1/requests` | Submit project request (triggers Telegram alert) |
| GET | `/api/v1/requests` | List your requests |
| GET | `/api/v1/requests/{id}` | Get single request |
| GET | `/api/v1/projects/mine` | List your client projects |
| GET | `/api/v1/projects/mine/{id}` | Get one of your client projects |

### Payments
| Method | Route | Description |
|---|---|---|
| POST | `/api/v1/payments/create-order` | Create Razorpay order — amount computed server-side from the project/milestone doc |
| GET | `/api/v1/payments` | Your payment history |
| POST | `/api/v1/webhooks/payment/razorpay` | Razorpay webhook (see above) |

### Admin (ADMIN role only)
| Method | Route | Description |
|---|---|---|
| GET | `/api/v1/admin/dashboard` | Stats + recent activity |
| GET | `/api/v1/admin/users` / `PATCH .../{id}/status` | Manage users |
| GET | `/api/v1/admin/requests` / `PATCH .../{id}/status` | Manage project requests |
| GET | `/api/v1/admin/projects/portfolio` (+POST/PUT/DELETE) | Manage portfolio showcase |
| GET | `/api/v1/admin/projects/client` / `PATCH .../{id}/status` | Manage client projects |
| GET | `/api/v1/admin/certifications` (+POST/PUT/DELETE) | Manage certifications (MongoDB is authoritative; mirrored to Sheets) |
| GET | `/api/v1/admin/payments` | All payments with client info |
| GET/PUT | `/api/v1/admin/settings` | Site settings |

### AI
| Method | Route | Description |
|---|---|---|
| POST | `/api/v1/ai/chat` | Gemini-powered assistant (rate-limited). Public visitors get public data only; authenticated users additionally get their own requests/projects/notifications — Gemini never touches MongoDB directly, only backend-controlled context. |

### Public
| Method | Route | Description |
|---|---|---|
| GET | `/api/v1/public/projects`, `/projects/featured`, `/projects/{slug}` | Portfolio |
| GET | `/api/v1/public/certifications` | Active certifications |
| GET | `/api/v1/public/services`, `/testimonials`, `/faqs`, `/site-config`, `/stats` | Marketing content |
| POST | `/api/v1/contact` | Contact form (synced to Sheets, no email transport) |

---

## Google Sheets sync

MongoDB is always written first and is authoritative. Every write that should be mirrored to Sheets goes through `queue_sync()` (`app/services/sync_jobs.py`): it attempts the Apps Script call immediately, and if that fails (Apps Script down, bad secret, etc.) it records a `sync_jobs` document instead of losing the update, so a periodic worker can retry it later. The `Users` sheet only ever receives name/email/telegram/phone/company/country/status — never a password hash, token, or payment/admin data.

## Tests

```bash
pip install -r requirements-dev.txt
pytest tests/ -v
```

Uses `mongomock-motor` to fake MongoDB — no real database needed to run the suite. Covers: auth, role isolation, project requests, Razorpay order creation, webhook signature validation, webhook idempotency (both at the payment-status level and the Telegram-notification level), Telegram-failure decoupling, Apps Script failure isolation, and AI data scoping.

---

## Architecture

```
techbyniteshh.wuaze.com              admin.tech-by-niteshh.xo.je
(public site, static —               (admin console, static —
 InfinityFree, frontend/)             InfinityFree subdomain, admin/)
        │                                        │
        │      HTTPS / JSON, credentials: include │
        └──────────────────┬─────────────────────┘
                           ▼
backend-services-eosin.vercel.app — FastAPI  /api/v1/*
   (public + client routes)   (/admin/* — Depends(require_admin))
        │
   ┌────┼──────────────┐
   ▼    ▼              ▼
MongoDB Gemini 2.5     Google Apps Script → Google Sheets
(source  Flash (chat)   (Users, Certifications, Contacts)
 of truth)

Razorpay ──webhook──▶ /api/v1/webhooks/payment/razorpay
                             │
                    ┌────────┴────────┐
                    ▼                 ▼
                MongoDB           Telegram (admin alert)
```
