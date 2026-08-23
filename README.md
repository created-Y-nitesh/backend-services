# Nitesh Digital Studio — Backend API

FastAPI + MongoDB + Razorpay + Gemini + Telegram + Google Apps Script

---

## Stack

| Layer | Technology |
|---|---|
| API | FastAPI (Python) |
| Database | MongoDB (Motor async) |
| Auth | JWT via HttpOnly cookies |
| Payments | Razorpay |
| AI Assistant | Gemini 2.0 Flash |
| Sheets Sync | Google Apps Script Web App |
| Notifications | Telegram Bot API |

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
- `PAYMENT_PUBLIC_KEY` + `PAYMENT_SECRET_KEY` + `PAYMENT_WEBHOOK_SECRET` — From Razorpay dashboard
- `GOOGLE_APPS_SCRIPT_URL` + `GOOGLE_APPS_SCRIPT_SECRET` — See step 4
- `FRONTEND_URL` — Your frontend domain (e.g. `https://nitesh.dev`)
- `ALLOWED_ORIGINS` — Comma-separated CORS origins

### 3. Create admin account

```bash
python -m app.scripts.create_admin
```

### 4. Deploy Google Apps Script

1. Go to [script.google.com](https://script.google.com)
2. Create a new project
3. Paste contents of `Code.gs`
4. Go to **Project Settings → Script Properties** → Add:
   - Key: `APPS_SCRIPT_SECRET`, Value: (a strong random string, same as `GOOGLE_APPS_SCRIPT_SECRET` in .env)
5. Deploy → **New Deployment** → Type: **Web app**
   - Execute as: **Me**
   - Who has access: **Anyone**
6. Copy the Web App URL → paste into `GOOGLE_APPS_SCRIPT_URL` in .env

### 5. Configure Razorpay Webhook

In Razorpay Dashboard → Webhooks:
- URL: `https://api.yourdomain.com/api/v1/webhooks/payment/razorpay`
- Events: `payment.captured`, `payment.authorized`, `payment.failed`, `refund.created`
- Copy webhook secret → `PAYMENT_WEBHOOK_SECRET` in .env

### 6. Run

```bash
# Development
uvicorn app.main:app --reload --port 8000

# Production
uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 4
```

API docs (dev only): http://localhost:8000/api/docs

---

## API Routes

### Auth
| Method | Route | Auth | Description |
|---|---|---|---|
| POST | `/api/v1/auth/signup` | — | Register client |
| POST | `/api/v1/auth/login` | — | Login |
| POST | `/api/v1/auth/logout` | Cookie | Logout |
| POST | `/api/v1/auth/refresh` | Cookie | Refresh token |
| GET | `/api/v1/auth/me` | Cookie | Current user |

### Project Requests (auth required)
| Method | Route | Description |
|---|---|---|
| POST | `/api/v1/requests` | Submit project request |
| GET | `/api/v1/requests` | List your requests |
| GET | `/api/v1/requests/{id}` | Get single request |

### Payments
| Method | Route | Description |
|---|---|---|
| POST | `/api/v1/payments/create-order` | Create Razorpay order |
| GET | `/api/v1/payments` | Your payment history |
| POST | `/api/v1/webhooks/payment/razorpay` | Razorpay webhook |

### Admin
| Method | Route | Description |
|---|---|---|
| GET | `/api/v1/admin/payments` | All payments with client info |
| GET | `/api/v1/admin/projects/client` | All client projects enriched |
| GET | `/api/v1/admin/requests` | All project requests |
| POST | `/api/v1/admin/certifications` | Add certification |
| PUT | `/api/v1/admin/certifications/{id}` | Update certification |
| DELETE | `/api/v1/admin/certifications/{id}` | Delete certification |

### AI
| Method | Route | Description |
|---|---|---|
| POST | `/api/v1/ai/chat` | Gemini-powered chat assistant |

### Public
| Method | Route | Description |
|---|---|---|
| GET | `/api/v1/public/projects` | Published portfolio projects |
| GET | `/api/v1/public/certifications` | Active certifications |
| GET | `/api/v1/public/services` | Services list |
| GET | `/api/v1/public/stats` | Public stats |

---

## Payment Flow

```
Client → Pay Now
  → POST /payments/create-order (server calculates amount)
  → Razorpay Checkout opens in browser
  → Razorpay sends webhook to /webhooks/payment/razorpay
  → Signature verified
  → MongoDB payment updated to SUCCESS
  → Client in-app notification created
  → Telegram admin alert sent (non-blocking)
  → Idempotency: duplicate webhooks silently skipped
```

## Telegram Notifications

Two automatic alerts:
1. **New Project Request** — fires when client submits request (includes name, email, telegram, service, budget, timeline)
2. **Payment Received** — fires after verified Razorpay webhook (includes all payment + client details)

Telegram failure **never** invalidates a payment. Decoupled via `asyncio.create_task`.

---

## Tests

```bash
pytest tests/ -v
```

19 tests covering: auth, requests, payments, webhook idempotency, Telegram decoupling, role isolation, AI data scoping.

---

## Architecture

```
HTML/CSS/JS Frontend
        │
        ▼
   FastAPI API
   /api/v1/*
        │
   ┌────┴────┐
   │         │
MongoDB   Gemini AI
(primary)  (chat)
   │
   ├── Google Apps Script → Google Sheets
   │   (Users, Certifications, Contacts)
   │
   └── Razorpay
       (Payments + Webhooks)
            │
            └── Telegram Bot
                (Admin alerts)
```
