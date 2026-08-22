# Nitesh Digital Studio — Backend API

FastAPI + MongoDB + Razorpay + Gemini + Telegram + Google Apps Script

Production domains:
- Frontend: `https://tech-by-niteshh.xo.je`
- Backend:  `https://api.tech-by-niteshh.xo.je`

---

## Stack

| Layer | Technology |
|---|---|
| API | FastAPI (Python) |
| Database | MongoDB (Motor async) — the single source of truth |
| Auth | JWT via HttpOnly cookies |
| Payments | Razorpay (order creation server-side, webhook-verified) |
| AI Assistant | Gemini 3.1 Flash |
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
- `FRONTEND_URL` — `https://tech-by-niteshh.xo.je`
- `ALLOWED_ORIGINS` — `https://tech-by-niteshh.xo.je` (add a comma-separated second origin only if a `www.` variant is actually served)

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

## Deployment order (do this in sequence)

1. Provision a MongoDB Atlas (or equivalent) cluster; put its URI in `MONGODB_URI`.
2. Deploy this backend to your host of choice (Render, Railway, a VPS, Docker — anything that runs `uvicorn app.main:app`). You'll get a temporary URL, e.g. `https://nitesh-backend.onrender.com`.
3. Confirm `https://nitesh-backend.onrender.com/health` returns `{"status":"ok", "db":"ok"}`.
4. Point a custom subdomain `api.tech-by-niteshh.xo.je` at that host (CNAME/ALIAS per your provider's instructions) and wait for HTTPS to provision.
5. Confirm `https://api.tech-by-niteshh.xo.je/health` works.
6. Set `FRONTEND_URL` / `ALLOWED_ORIGINS` to `https://tech-by-niteshh.xo.je` (already the default in `.env.example`).
7. Deploy the frontend (any static host) at `https://tech-by-niteshh.xo.je`. Its `js/config.js` already points at `https://api.tech-by-niteshh.xo.je/api/v1` by default; override locally with `window.__API_BASE_URL__` if needed.
8. End-to-end test: signup, login, submit a project request, admin console, AI chat.
9. Configure the Razorpay webhook (see below) — only after step 4/5 are live, since Razorpay needs a real public HTTPS URL.
10. Run a Razorpay **test-mode** payment and confirm: webhook → MongoDB `SUCCESS` → Telegram alert → client notification.
11. Only after full test-mode validation, switch Razorpay (and this backend's `PAYMENT_*` env vars) to live keys.

---

## Razorpay webhook setup

**Do not configure this until the backend is publicly reachable over HTTPS** (step 4/5 above).

Razorpay Dashboard → **Account & Settings → Webhooks → Add New Webhook**:
- URL: `https://api.tech-by-niteshh.xo.je/api/v1/webhooks/payment/razorpay`
  (never the frontend host — `tech-by-niteshh.xo.je` is the frontend, not FastAPI)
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
pytest tests/ -v
```

Uses `mongomock-motor` to fake MongoDB — no real database needed to run the suite. Covers: auth, role isolation, project requests, Razorpay order creation, webhook signature validation, webhook idempotency (both at the payment-status level and the Telegram-notification level), Telegram-failure decoupling, Apps Script failure isolation, and AI data scoping.

---

## Architecture

```
tech-by-niteshh.xo.je (frontend, static)
        │  HTTPS / JSON, credentials: include
        ▼
api.tech-by-niteshh.xo.je — FastAPI  /api/v1/*
        │
   ┌────┼──────────────┐
   ▼    ▼              ▼
MongoDB Gemini 3.1     Google Apps Script → Google Sheets
(source  Flash (chat)   (Users, Certifications, Contacts)
 of truth)

Razorpay ──webhook──▶ /api/v1/webhooks/payment/razorpay
                             │
                    ┌────────┴────────┐
                    ▼                 ▼
                MongoDB           Telegram (admin alert)
```
